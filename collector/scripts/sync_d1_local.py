"""Load data/notices.json into the local wrangler D1 sqlite (pages dev).

Usage (repo root):
  PYTHONPATH=collector python collector/scripts/sync_d1_local.py
  PYTHONPATH=collector python collector/scripts/sync_d1_local.py --open-only --limit 400
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "collector"))

from g2b.gonogo import load_profile  # noqa: E402
from g2b.classify import load_keywords  # noqa: E402
from g2b.normalize import read_notices, sort_notices  # noqa: E402
from g2b.render import KST  # noqa: E402
from g2b.rfp import load_summaries  # noqa: E402
from g2b.sync_d1 import _row, _utc_now  # noqa: E402


def _find_db(web: Path) -> Path:
    base = web / ".wrangler" / "state" / "v3" / "d1" / "miniflare-D1DatabaseObject"
    if not base.is_dir():
        raise SystemExit(f"no local D1 state at {base}; run: cd web && npm run db:migrate:local")
    candidates: list[Path] = []
    for p in base.glob("*.sqlite"):
        if p.name.startswith("metadata"):
            continue
        con = sqlite3.connect(str(p))
        try:
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "notices" in tables and "meta" in tables:
                candidates.append(p)
        finally:
            con.close()
    if not candidates:
        raise SystemExit(f"no migrated D1 sqlite under {base}")
    # Prefer the one that already has rows / matches wrangler pages binding.
    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--open-only", action="store_true", help="only notices with future close_at")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--web", type=Path, default=ROOT / "web")
    args = ap.parse_args()

    db = _find_db(args.web)
    rules = load_keywords()
    profile = load_profile()
    summaries = load_summaries(ROOT)
    now = datetime.now(KST)
    updated_at = _utc_now()
    notices = sort_notices(read_notices(ROOT / "data" / "notices.json", collapse=True))
    if args.open_only:
        cutoff = now.strftime("%Y-%m-%d %H:%M")
        notices = [n for n in notices if (n.get("close_at") or "") >= cutoff]
    if args.limit:
        notices = notices[: args.limit]

    rows = [
        _row(n, rules=rules, profile=profile, now=now, summaries=summaries, updated_at=updated_at)
        for n in notices
        if n.get("bid_no")
    ]

    con = sqlite3.connect(str(db))
    try:
        con.execute("DELETE FROM notices")
        for sql, params in rows:
            # _row SQL uses ? placeholders — sqlite3 accepts the same.
            con.execute(sql, params)
        meta = [
            ("synced_at", updated_at),
            ("notice_count", str(len(rows))),
            ("fit_enabled", "1" if profile else "0"),
            ("generated_at", updated_at),
        ]
        for key, value in meta:
            con.execute(
                "INSERT INTO meta(key, value, updated_at) VALUES(?,?,?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
                (key, value, updated_at),
            )
        con.commit()
    finally:
        con.close()

    print(
        json.dumps(
            {
                "db": str(db),
                "upserted": len(rows),
                "fit_enabled": bool(profile),
                "synced_at": updated_at,
                "open_only": args.open_only,
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
