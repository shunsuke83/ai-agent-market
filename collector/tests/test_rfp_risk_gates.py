"""RFP risk gates + verdict cap (false GO regression)."""

from __future__ import annotations

from datetime import datetime, timezone

from g2b.gonogo_policy import GO, NO_GO, REVIEW, UNKNOWN, judge_gates
from g2b.rfp_risk_gates import cap_verdict, evaluate_rfp_risk_gates


def test_incomplete_caps_go_to_review() -> None:
    scored = {"verdict": GO, "score": 100, "reasons": ["솔루션 GenOS(S)"], "stops": []}
    analysis = {
        "checks": {"incomplete_extraction": True, "req_id_missing": ["SFR-1"]},
        "_track": {"status": "unknown"},
    }
    out = cap_verdict(scored, analysis, risk={"stops": [], "reviews": []}, status="incomplete")
    assert out["verdict"] == REVIEW
    assert out.get("verdict_capped") is True
    assert any("추출 미완" in r for r in out["reasons"])


def test_designated_spend_stop() -> None:
    notice = {"budget_eok": 8.0, "title": "콜봇"}
    analysis = {
        "defects": [
            {
                "summary": "물품공급·기술지원 협약 금액(총 151,250,000원) 사전 산정",
                "cite": {"quote": "제조사와 물품공급·기술지원 협약"},
            },
            {
                "summary": "직접구매 제외 SW 약 373,550,000원",
                "cite": {"quote": "직접구매 제외 지정 SW"},
            },
        ]
    }
    risk = evaluate_rfp_risk_gates(notice, analysis, body="")
    # 1.51 + 3.74 ≈ 5.25 / 8 ≈ 66% → stop
    assert risk["stops"] or risk["reviews"]
    assert risk.get("designated_eok", 0) >= 1.0


def test_pass_wall_without_sim_does_not_block() -> None:
    notice = {"budget_eok": 8.0}
    analysis = {
        "evaluation": {"pass_score": 85, "total_points": 100, "items": []},
        "score_simulation": {"scenarios": []},
        "defects": [],
    }
    risk = evaluate_rfp_risk_gates(notice, analysis, body="선금 지급 조건 명시")
    assert not any("적격선" in r for r in risk["reviews"])
    assert not any(f.get("id") == "pass_wall" for f in risk.get("flags") or [])


def test_pass_wall_sim_below_is_stop() -> None:
    notice = {"budget_eok": 8.0}
    analysis = {
        "evaluation": {"pass_score": 85, "total_points": 100, "items": []},
        "score_simulation": {"scenarios": [{"id": "all_양호", "score": 70}]},
        "defects": [],
    }
    risk = evaluate_rfp_risk_gates(notice, analysis, body="선금 지급 조건 명시")
    assert any("적격선" in s for s in risk["stops"])


def test_risk_stops_force_no_go() -> None:
    scored = {"verdict": GO, "score": 100, "reasons": [], "stops": []}
    out = cap_verdict(
        scored,
        {"checks": {}},
        risk={"stops": ["지정·협약 대금 약 65% — 주관 원가 위험"], "reviews": []},
    )
    assert out["verdict"] == NO_GO


def test_body_table_amounts_and_pass_pct() -> None:
    notice = {"budget_eok": 8.01, "title": "AI 콜봇"}
    body = """
체결 내역(붙임7 참고)
(단위: 원 / 부가가치세 포함)
| 제조사 | 협약내용 | 금액 |
| ㈜A | 연동 | 44,000,000 |
| ㈜B | 기술지원 | 63,250,000 |
| ㈜C | TTS | 44,000,000 |
제안서 평가 결과 기술능력평가 분야 배점한도의 85% 이상인 자를 협상적격자로 선정
"""
    risk = evaluate_rfp_risk_gates(notice, {"defects": [], "evaluation": {}, "score_simulation": {}}, body=body)
    assert risk["designated_eok"] >= 1.4  # ~1.51억
    # Pass % text without a failing sim → no pass_wall review/stop
    assert not any(f.get("id") == "pass_wall" for f in risk.get("flags") or [])


def test_payment_blank_requires_body() -> None:
    notice = {"budget_eok": 5.0, "title": "AI 플랫폼"}
    # No body → do not invent payment-blank REVIEW (list fit must keep GO)
    risk_empty = evaluate_rfp_risk_gates(notice, None, body="")
    assert not any(f.get("id") == "payment_blank" for f in risk_empty.get("flags") or [])
    # Body without payment terms → review
    risk_body = evaluate_rfp_risk_gates(notice, None, body="사업 개요 및 과업 범위만 기술")
    assert any(f.get("id") == "payment_blank" for f in risk_body.get("flags") or [])
    # Body with payment terms → clear
    risk_ok = evaluate_rfp_risk_gates(notice, None, body="선금 지급 조건 및 계약보증금")
    assert not any(f.get("id") == "payment_blank" for f in risk_ok.get("flags") or [])


def test_info_comm_codes_only_unknown() -> None:
    profile = {
        "company": {
            "g2b_industry_codes": ["0036", "1468"],
            "todo_qualifications": {},
        },
        "hard_gates": [{"id": "eligibility"}],
    }
    summary = {
        "summary": {
            "requirements": ["나라장터 정보통신공사업(업종코드 0036) 및 소프트웨어사업자 등록"],
        }
    }
    now = datetime(2026, 12, 8, tzinfo=timezone.utc)
    gates = judge_gates({"bid_no": "X", "close_at": "2027-01-13 11:00"}, profile, now, summary)
    qual = [g for g in gates if g[0] == "자격"]
    assert qual
    assert qual[0][1] == UNKNOWN
    assert "0036" in qual[0][2] or "정보통신" in qual[0][2]
