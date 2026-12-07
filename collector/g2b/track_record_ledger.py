"""Formal track-record ledger (Stage 4): local JSON overlays profile capacity."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

LEDGER_LOCAL = Path(__file__).resolve().parents[1] / "config" / "track_record_ledger.local.json"
LEDGER_EXAMPLE = Path(__file__).resolve().parents[1] / "config" / "track_record_ledger.example.json"


def load_ledger(repo_root: Path | None = None) -> dict[str, Any] | None:
    """Load ledger from TRACK_RECORD_LEDGER env (JSON text) or local file."""
    raw = os.environ.get("TRACK_RECORD_LEDGER")
    if raw:
        try:
            data = json.loads(raw)
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            return None
    path = LEDGER_LOCAL
    if repo_root is not None:
        cand = repo_root / "collector" / "config" / "track_record_ledger.local.json"
        if cand.is_file():
            path = cand
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return None


def ledger_capacity(ledger: dict[str, Any] | None) -> tuple[float, list[dict[str, Any]]]:
    """Max credited amount_eok and source rows from ledger entries."""
    if not ledger:
        return 0.0, []
    best = 0.0
    sources: list[dict[str, Any]] = []
    for e in ledger.get("entries") or []:
        if not isinstance(e, dict):
            continue
        amt = float(e.get("amount_eok") or 0)
        share = e.get("share_pct")
        share_f = float(share) / 100.0 if share is not None else 1.0
        credited = amt * share_f
        if credited <= 0:
            continue
        sources.append(
            {
                "kind": "ledger",
                "amount_eok": round(credited, 2),
                "title": e.get("title"),
                "customer": e.get("customer"),
                "id": e.get("id"),
                "channel": e.get("channel"),
            }
        )
        if credited > best:
            best = credited
    sources.sort(key=lambda r: -float(r.get("amount_eok") or 0))
    return best, sources[:8]


def ledger_customers(ledger: dict[str, Any] | None) -> list[str]:
    if not ledger:
        return []
    out: list[str] = []
    for e in ledger.get("entries") or []:
        c = (e.get("customer") or "").strip()
        if c and c not in out:
            out.append(c)
    return out
