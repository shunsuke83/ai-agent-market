"""Formal track-record ledger (Stage 4): local JSON overlays profile capacity."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

LEDGER_LOCAL = Path(__file__).resolve().parents[1] / "config" / "track_record_ledger.local.json"
LEDGER_EXAMPLE = Path(__file__).resolve().parents[1] / "config" / "track_record_ledger.example.json"

_ENTRY_REQUIRED = ("id", "title", "customer", "amount_eok")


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


def ledger_source(repo_root: Path | None = None) -> str:
    """Where load_ledger would read from (for ops checks; never prints values)."""
    if os.environ.get("TRACK_RECORD_LEDGER"):
        return "env:TRACK_RECORD_LEDGER"
    if repo_root is not None:
        cand = repo_root / "collector" / "config" / "track_record_ledger.local.json"
        if cand.is_file():
            return "file:track_record_ledger.local.json"
    if LEDGER_LOCAL.is_file():
        return "file:track_record_ledger.local.json"
    return "none"


def validate_ledger(ledger: dict[str, Any] | None) -> list[str]:
    """Return human-readable errors; empty list means ok."""
    if not ledger:
        return ["ledger missing"]
    errs: list[str] = []
    if ledger.get("schema_version") != 1:
        errs.append("schema_version must be 1")
    if not str(ledger.get("owner") or "").strip():
        errs.append("owner required")
    entries = ledger.get("entries")
    if not isinstance(entries, list) or not entries:
        errs.append("entries must be a non-empty array")
        return errs
    seen: set[str] = set()
    for i, e in enumerate(entries):
        if not isinstance(e, dict):
            errs.append(f"entries[{i}] must be object")
            continue
        for k in _ENTRY_REQUIRED:
            if e.get(k) in (None, ""):
                errs.append(f"entries[{i}].{k} required")
        eid = str(e.get("id") or "")
        if eid:
            if eid in seen:
                errs.append(f"duplicate entry id: {eid}")
            seen.add(eid)
        try:
            float(e.get("amount_eok"))
        except (TypeError, ValueError):
            errs.append(f"entries[{i}].amount_eok must be number")
    return errs


def check_ledger_status(repo_root: Path | None = None) -> dict[str, Any]:
    src = ledger_source(repo_root)
    ledger = load_ledger(repo_root)
    errors = validate_ledger(ledger) if src != "none" else ["ledger missing"]
    return {
        "source": src,
        "ok": src != "none" and not errors,
        "errors": errors if src != "none" else ["TRACK_RECORD_LEDGER unset and no local file"],
        "entry_count": len((ledger or {}).get("entries") or []) if ledger else 0,
        "owner": (ledger or {}).get("owner") if ledger else None,
    }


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
