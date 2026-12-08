"""RFP analysis on/off: GO all, REVIEW >= 80, NO-GO excluded."""

from __future__ import annotations

from pathlib import Path

import g2b.rfp_analyze as ra
from g2b.gonogo_policy import GO, NO_GO, REVIEW
from g2b.rfp_analyze import ANALYZE_REVIEW_MIN_SCORE


ROOT = Path(__file__).resolve().parents[2]


def _n(bid: str, *, close: str = "2099-01-01 00:00") -> dict:
    return {
        "bid_no": bid,
        "bid_ord": "000",
        "close_at": close,
        "notice_files": [{"name": "a.hwp", "url": "http://x"}],
        "title": bid,
    }


def test_review_min_score_constant() -> None:
    assert ANALYZE_REVIEW_MIN_SCORE == 80


def test_select_go_all_review_threshold_no_go(monkeypatch) -> None:
    notices = [
        _n("GO_HI"),
        _n("GO_LO"),
        _n("REV80"),
        _n("REV79"),
        _n("NOGO1"),
    ]
    scores = {
        "GO_HI": (GO, 100.0),
        "GO_LO": (GO, 72.0),
        "REV80": (REVIEW, 80.0),
        "REV79": (REVIEW, 79.0),
        "NOGO1": (NO_GO, 20.0),
    }

    def fake_score(n, profile, now, summary=None, rules=None):
        v, s = scores[n["bid_no"]]
        return {"verdict": v, "score": s}

    monkeypatch.setattr("g2b.gonogo.load_profile", lambda: {"company": {"name": "x"}})
    monkeypatch.setattr("g2b.rfp_analyze.GOLD", ())
    monkeypatch.setattr("g2b.classify.load_keywords", lambda: {})
    monkeypatch.setattr("g2b.rfp.load_summaries", lambda _root: {})
    monkeypatch.setattr("g2b.gonogo_policy.score_policy", fake_score)

    targets = ra._select_analyze_targets(notices, limit=10, repo_root=ROOT)
    ids = [ra._notice_id(n) for n in targets]
    assert "GO_HI-000" in ids
    assert "GO_LO-000" in ids
    assert "REV80-000" in ids
    assert "REV79-000" not in ids
    assert "NOGO1-000" not in ids
    # GO before REVIEW
    assert ids.index("GO_HI-000") < ids.index("REV80-000")
    assert ids.index("GO_LO-000") < ids.index("REV80-000")


def test_select_limit_prefers_go(monkeypatch) -> None:
    notices = [_n("GO1"), _n("GO2"), _n("REV90")]
    scores = {"GO1": (GO, 90.0), "GO2": (GO, 85.0), "REV90": (REVIEW, 90.0)}

    def fake_score(n, profile, now, summary=None, rules=None):
        v, s = scores[n["bid_no"]]
        return {"verdict": v, "score": s}

    monkeypatch.setattr("g2b.gonogo.load_profile", lambda: {"company": {"name": "x"}})
    monkeypatch.setattr("g2b.rfp_analyze.GOLD", ())
    monkeypatch.setattr("g2b.classify.load_keywords", lambda: {})
    monkeypatch.setattr("g2b.rfp.load_summaries", lambda _root: {})
    monkeypatch.setattr("g2b.gonogo_policy.score_policy", fake_score)

    targets = ra._select_analyze_targets(notices, limit=2, repo_root=ROOT)
    ids = {ra._notice_id(n) for n in targets}
    assert ids == {"GO1-000", "GO2-000"}
    assert "REV90-000" not in ids
