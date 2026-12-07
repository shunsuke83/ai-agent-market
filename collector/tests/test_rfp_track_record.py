"""Stage 4 interim track-record check."""

from __future__ import annotations

from pathlib import Path

from g2b.rfp_track_record import build_track_record_check

ROOT = Path(__file__).resolve().parents[2]


def test_pass_when_known_covers_need() -> None:
    notice = {"bid_no": "X", "org": "한국남동발전", "record_limit": "최근 3년 유사 실적 5억 이상"}
    analysis = {"requirements": [{"text": "실적 5억 이상", "name": "실적"}]}
    profile = {
        "company": {"name": "테스트", "bizno": "123"},
        "track_record": {"largest_g2b_contract_eok": 12, "own_customers": ["한국남동발전"]},
    }
    tr = build_track_record_check(notice, analysis, profile, ROOT)
    assert tr["status"] == "pass"
    assert tr["need_eok"] == 5.0
    assert tr["known_eok"] == 12.0
    assert tr["own_customer"] is True


def test_unknown_when_no_need_parsed() -> None:
    tr = build_track_record_check(
        {"bid_no": "X", "org": "Somewhere"},
        {"requirements": [{"text": "기능 요구사항"}]},
        {"company": {}, "track_record": {"largest_g2b_contract_eok": 10}},
        ROOT,
    )
    assert tr["status"] == "unknown"
    assert tr["need_eok"] is None


def test_gap_when_need_exceeds_known() -> None:
    tr = build_track_record_check(
        {"bid_no": "X", "record_limit": "단일 실적 30억"},
        {"requirements": [{"text": "실적 30억 이상"}]},
        {"company": {}, "track_record": {"largest_g2b_contract_eok": 9.8}},
        ROOT,
    )
    assert tr["need_eok"] == 30.0
    assert tr["status"] in ("unknown", "fail")
    assert "30" in tr["summary"]
