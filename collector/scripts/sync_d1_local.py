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
        _row(
            n,
            repo_root=ROOT,
            rules=rules,
            profile=profile,
            now=now,
            summaries=summaries,
            updated_at=updated_at,
        )
        for n in notices
        if n.get("bid_no")
    ]

    con = sqlite3.connect(str(db))
    rfp_docs = rfp_analysis = 0
    try:
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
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

        if "rfp_docs" in tables:
            import re
            from pathlib import Path as P

            docs_root = ROOT / "data" / "rfp_docs"
            con.execute("DELETE FROM rfp_docs")
            if docs_root.is_dir():
                for index_path in docs_root.glob("*/index.json"):
                    index = json.loads(index_path.read_text(encoding="utf-8"))
                    bid = index.get("bid_no") or ""
                    ord_ = index.get("bid_ord") or "000"
                    cache = index_path.parent
                    seen: set[str] = set()
                    for fmeta in index.get("files") or []:
                        src = fmeta.get("source_file") or "x"
                        if src in seen:
                            continue
                        seen.add(src)
                        base = re.sub(r"[^\w.\uac00-\ud7a3\-]+", "_", src)[:120]
                        jp = cache / f"{base}.json"
                        if not jp.exists():
                            jp = cache / f"{re.sub(r'[^\w.\uac00-\ud7a3\-]+', '_', P(src).stem)[:120]}.json"
                        if not jp.exists():
                            continue
                        doc = json.loads(jp.read_text(encoding="utf-8"))
                        con.execute(
                            "INSERT INTO rfp_docs ("
                            "bid_no, bid_ord, source_file, sha256, extractor, extractor_version, "
                            "body_md, chars, updated_at"
                            ") VALUES (?,?,?,?,?,?,?,?,?)",
                            (
                                bid,
                                ord_,
                                src,
                                doc.get("sha256"),
                                doc.get("extractor"),
                                doc.get("extractor_version"),
                                doc.get("body_md") or "",
                                int(doc.get("chars") or 0),
                                doc.get("updated_at") or updated_at,
                            ),
                        )
                        rfp_docs += 1

        if "rfp_analysis" in tables:
            analysis_root = ROOT / "data" / "rfp_analysis"
            con.execute("DELETE FROM rfp_analysis")
            if analysis_root.is_dir():
                for path in analysis_root.glob("*.json"):
                    rec = json.loads(path.read_text(encoding="utf-8"))
                    bid = rec.get("bid_no") or ""
                    ord_ = rec.get("bid_ord") or "000"
                    if not bid:
                        continue
                    con.execute(
                        "INSERT INTO rfp_analysis ("
                        "bid_no, bid_ord, schema_version, analysis_json, checks_json, "
                        "model_id, status, updated_at"
                        ") VALUES (?,?,?,?,?,?,?,?)",
                        (
                            bid,
                            ord_,
                            int(rec.get("schema_version") or 1),
                            json.dumps(rec.get("analysis") or {}, ensure_ascii=False),
                            json.dumps(rec.get("checks") or {}, ensure_ascii=False),
                            rec.get("model_id"),
                            rec.get("status") or "pending",
                            rec.get("updated_at") or updated_at,
                        ),
                    )
                    rfp_analysis += 1

        con.commit()
    finally:
        con.close()

    print(
        json.dumps(
            {
                "db": str(db),
                "upserted": len(rows),
                "rfp_docs": rfp_docs,
                "rfp_analysis": rfp_analysis,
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
