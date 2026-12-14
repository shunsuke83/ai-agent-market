from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from g2b.sync_d1 import (
    D1_BATCH,
    _d1_batch,
    _exec_batches,
    _stable_hash,
    sync_notices_to_d1,
    sync_rfp_to_d1,
)

ROOT = Path(__file__).resolve().parents[2]


def test_sync_d1_dry_run_builds_rows():
    summary = sync_notices_to_d1(ROOT, dry_run=True, limit=3, force=True)
    assert summary["dry_run"] is True
    assert summary["notices"] >= 1
    assert summary["would_upsert"] >= 1
    assert "skipped_unchanged" in summary
    assert summary["batch_size"] == D1_BATCH
    assert summary["sample"] is not None


def test_sync_d1_dry_run_skips_unchanged(tmp_path: Path, monkeypatch):
    """Second dry-run after seeding state fingerprints should skip all rows."""
    data = tmp_path / "data"
    data.mkdir()
    (data / "notices.json").write_text(
        json.dumps(
            {
                "notices": [
                    {
                        "bid_no": "R99TEST001",
                        "bid_ord": "000",
                        "title": "테스트",
                        "org": "기관",
                        "budget_eok": 1.0,
                        "notice_date": "2026-01-01",
                        "close_at": "2026-02-01 10:00",
                    }
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (data / "run_status.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr("g2b.sync_d1.load_profile", lambda: None)
    monkeypatch.setattr("g2b.sync_d1.load_summaries", lambda _r: {})
    monkeypatch.setattr("g2b.sync_d1.load_keywords", lambda: {})

    first = sync_notices_to_d1(tmp_path, dry_run=True, force=True)
    assert first["would_upsert"] == 1
    assert first["skipped_unchanged"] == 0

    # Simulate a successful sync writing fingerprints without HTTP.
    from g2b.sync_d1 import _content_fingerprint, _load_state, _profile_fp, _save_state, _stable_hash

    state = _load_state(tmp_path)
    n = json.loads((data / "notices.json").read_text(encoding="utf-8"))["notices"][0]
    cfp = _content_fingerprint(n, soft=0, reason=None, rfp=None)
    pfp = _profile_fp(None)
    state["notices"]["R99TEST001-000"] = _stable_hash({"c": cfp, "p": pfp})
    state["profile_fp"] = pfp
    _save_state(tmp_path, state)

    second = sync_notices_to_d1(tmp_path, dry_run=True, force=False)
    assert second["would_upsert"] == 0
    assert second["skipped_unchanged"] == 1


def test_d1_batch_posts_array():
    captured: dict = {}

    class _Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b'{"success":true,"result":[]}'

    def fake_urlopen(req, timeout=0):
        captured["url"] = req.full_url
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _Resp()

    with patch("g2b.sync_d1.urllib.request.urlopen", fake_urlopen):
        _d1_batch("acct", "db", "tok", [("SELECT 1", []), ("SELECT 2", [1])])
    assert captured["url"].endswith("/batch")
    assert isinstance(captured["body"], list)
    assert len(captured["body"]) == 2
    assert captured["body"][0]["sql"] == "SELECT 1"


def test_exec_batches_chunks():
    calls: list[int] = []

    def fake_batch(account_id, database_id, token, statements):
        calls.append(len(statements))
        return {"success": True}

    stmts = [(f"S{i}", []) for i in range(85)]
    with patch("g2b.sync_d1._d1_batch", fake_batch):
        n = _exec_batches("a", "d", "t", stmts, batch_size=40)
    assert n == 85
    assert calls == [40, 40, 5]


def test_stable_hash_deterministic():
    assert _stable_hash({"a": 1, "b": 2}) == _stable_hash({"b": 2, "a": 1})


def test_sync_rfp_dry_run_shape():
    summary = sync_rfp_to_d1(ROOT, dry_run=True, force=True)
    assert summary["dry_run"] is True
    assert "would_upsert" in summary
    assert "skipped_unchanged" in summary
