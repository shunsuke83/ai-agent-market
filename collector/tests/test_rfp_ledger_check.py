"""Ledger presence/schema checks (no secret values in assertions)."""

from __future__ import annotations

import json
from pathlib import Path

from g2b.track_record_ledger import check_ledger_status, validate_ledger

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "collector" / "config" / "track_record_ledger.example.json"


def test_example_ledger_validates() -> None:
    data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    assert validate_ledger(data) == []


def test_missing_ledger_errors() -> None:
    assert "ledger missing" in validate_ledger(None)
    bad = {"schema_version": 2, "owner": "", "entries": []}
    errs = validate_ledger(bad)
    assert any("schema_version" in e for e in errs)
    assert any("owner" in e for e in errs)


def test_check_status_shape() -> None:
    st = check_ledger_status(ROOT)
    assert "source" in st and "ok" in st and "errors" in st
    # Must not embed entry payloads.
    blob = json.dumps(st)
    assert "amount_eok" not in blob
    assert "entries" not in blob
