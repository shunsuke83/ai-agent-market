"""Claude-parity cost engine + dual participation (no human inputs)."""

from __future__ import annotations

from pathlib import Path

from g2b.bid_cost_assumptions import DEFAULT_V1, load_assumptions
from g2b.bid_cost_engine import (
    CONDITIONAL_GO,
    build_cost_table,
    build_dual_participation,
    build_review_report,
)
from g2b.gonogo_policy import GO, NO_GO, REVIEW
from g2b.rfp_strategy import build_company_strategy


def test_default_v1_id() -> None:
    a = load_assumptions()
    assert a["assumption_set_id"] == "default_v1"
    assert DEFAULT_V1["mm_bands"]["base"] == 28.0


def test_cost_table_three_scenarios() -> None:
    notice = {"budget_eok": 8.01, "title": "콜봇", "org": "장학재단"}
    analysis = {
        "defects": [
            {
                "summary": "물품공급·기술지원 협약 151,250,000원",
                "cite": {"quote": "제조사 협약"},
            }
        ],
        "evaluation": {"pass_score": 85},
        "score_simulation": {"scenarios": []},
    }
    body = "정보통신공사업 0036 등록 필수. 배점한도의 85% 이상 협상적격자."
    cost = build_cost_table(notice, analysis, body=body)
    assert cost["quotes_received"] == 0
    assert cost["assumption_source"] == "default_v1"
    assert len(cost["scenarios"]) == 3
    assert cost["designated_million_ex_vat"] > 0
    ids = {s["id"] for s in cost["scenarios"]}
    assert ids == {"optimistic", "base", "pessimistic"}


def test_dual_supplier_conditional_unmet() -> None:
    scored = {
        "verdict": GO,
        "reasons": ["솔루션"],
        "gates": [("자격", "미확인", "업종 0036(정보통신공사업) — 나라장터 등록 미확인")],
    }
    risk = {
        "stops": [],
        "reviews": ["정보통신공사업(0036) 등록 요구 — 미확인 시 입찰 불가", "적격선 85점 — 등급 시뮬 불가, GO 보류"],
        "designated_eok": 1.5,
    }
    cost = {
        "budget_eok": 8.01,
        "designated_eok": 1.5,
        "min_gross_margin_pct": 0.1,
        "mm_cap_for_reopen": 18.0,
        "scenarios": [{"id": "base", "gross_million": -10.0}],
    }
    dual = build_dual_participation(scored, risk, cost)
    assert dual["prime"]["verdict"] == NO_GO
    assert dual["supplier"]["verdict"] == CONDITIONAL_GO
    assert len(dual["supplier"]["conditions"]) >= 5
    assert all(c["status"] == "unmet" for c in dual["supplier"]["conditions"])
    assert len(dual["prime"]["conditions"]) >= 5


def test_review_report_banner() -> None:
    report = build_review_report(
        {"budget_eok": 8.0, "title": "X", "org": "Y"},
        {"evaluation": {}, "score_simulation": {}},
        body="선금 지급",
        scored={"verdict": REVIEW, "reasons": [], "gates": []},
    )
    assert "견적 0" in (report.get("banner") or "")
    assert report["assumption_source"] == "default_v1"
    assert report["participation"]["supplier"]["verdict"] == CONDITIONAL_GO


def test_golden_callbot_no_human_inputs() -> None:
    """R26BK01878193: prime ≠ GO, cost scenarios + supplier conditions, default_v1."""
    root = Path(__file__).resolve().parents[2]
    analysis_path = root / "data" / "rfp_analysis" / "R26BK01878193-000.json"
    notices_path = root / "data" / "notices.json"
    if not analysis_path.is_file() or not notices_path.is_file():
        # Offline CI without data: synthesize minimal callbot-like fixture
        notice = {
            "bid_no": "R26BK01878193",
            "bid_ord": "000",
            "budget_eok": 8.01,
            "title": "AI 콜봇 고도화 사업",
            "org": "한국장학재단",
        }
        analysis = {
            "checks": {"incomplete_extraction": True},
            "evaluation": {"pass_score": 85, "tech_price_ratio": {"tech": 90, "price": 10}},
            "score_simulation": {"scenarios": []},
            "defects": [
                {
                    "summary": "협약 151,250,000원",
                    "cite": {"quote": "물품공급·기술지원 협약"},
                }
            ],
            "business_card": {"eligibility": ["정보통신공사업 0036"]},
        }
        body = (
            "나라장터 정보통신공사업(업종코드 0036). "
            "배점한도의 85% 이상인 자를 협상적격자로 선정. "
            "| 제조사 | 협약내용 | 금액 |\n| A | 연동 | 44,000,000 |\n"
            "| B | 기술지원 | 63,250,000 |\n| C | TTS | 44,000,000 |\n"
        )
        report = build_review_report(
            notice,
            analysis,
            body=body,
            scored={
                "verdict": REVIEW,
                "reasons": ["RFP 추출 미완"],
                "gates": [("자격", "미확인", "업종 0036 — 나라장터 등록 미확인")],
                "verdict_capped": True,
            },
        )
    else:
        import json

        raw = json.loads(notices_path.read_text(encoding="utf-8"))
        rows = raw.get("notices") if isinstance(raw, dict) else raw
        notice = next(n for n in rows if n.get("bid_no") == "R26BK01878193")
        rec = json.loads(analysis_path.read_text(encoding="utf-8"))
        analysis = rec.get("analysis") or {}
        profile = {
            "company": {
                "name": "예시",
                "g2b_industry_codes": ["0036", "1468"],
                "todo_qualifications": {},
                "products": [{"name": "GenOS"}],
            },
            "hard_gates": [{"id": "eligibility"}],
            "scoring": {
                "weights": {
                    "solution_fit": 35,
                    "engagement_type": 15,
                    "similar_track_record": 15,
                    "qualification": 15,
                    "budget_fit": 10,
                    "staffing_schedule": 10,
                },
                "thresholds": {"go": {"min_score": 70, "min_evidence_ratio": 0.5}, "no_go": {"max_score": 40}},
            },
            "capabilities": {
                "core_fields": ["생성형·LLM"],
                "title_keywords": {"strong": ["콜봇", "LLM", "sLLM"], "medium": ["챗봇"]},
            },
            "policy": {"budget": {"min_eok": 3, "tiers": []}, "avoid": []},
            "track_record": {"own_customers": ["한국장학재단"], "largest_g2b_contract_eok": 20},
        }
        strat = build_company_strategy(root, notice, analysis, profile=profile)
        assert strat is not None
        report = strat["review_report"]
        assert strat["verdict"] != GO
        assert strat.get("participation", {}).get("supplier", {}).get("verdict") == CONDITIONAL_GO

    assert report["assumption_source"] == "default_v1"
    assert report["quotes_received"] == 0
    assert len(report["cost"]["scenarios"]) == 3
    assert len(report["participation"]["supplier"]["conditions"]) >= 5
    assert report["participation"]["prime"]["verdict"] != GO
