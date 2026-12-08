"""Stage 3 B-layer strategy (profile never required for empty case)."""

from __future__ import annotations

from pathlib import Path

from g2b.rfp_strategy import attach_company_strategy, build_company_strategy

ROOT = Path(__file__).resolve().parents[2]


def test_no_profile_marks_absent() -> None:
    analysis: dict = {"evaluation": {"items": [{"id": "E1", "name": "A", "points": 10}]}}
    attach_company_strategy(analysis, {"bid_no": "X", "bid_ord": "000"}, ROOT, profile=None)
    assert analysis["company_strategy"]["profile_present"] is False
    draft = analysis["company_strategy"].get("draft") or {}
    assert set(draft) >= {
        "intent",
        "win_themes",
        "risks",
        "questions",
        "decisions",
        "participation",
        "needs_confirm",
    }


def test_profile_attaches_verdict_and_focus() -> None:
    profile = {
        "company": {"name": "테스트", "products": [{"name": "GenOS"}], "aliases": []},
        "capabilities": {
            "core_fields": ["생성형·LLM"],
            "title_keywords": {"strong": ["LLM", "RAG"], "medium": ["AX"]},
        },
        "track_record": {"own_customers": [], "largest_g2b_contract_eok": 20},
        "policy": {"budget": {"min_eok": 1, "tiers": [{"range": [1, 50], "label": "주력", "default": "GO 후보"}]}},
        "hard_gates": [],
        "scoring": {
            "weights": {
                "solution_fit": 35,
                "engagement_type": 15,
                "similar_track_record": 15,
                "qualification": 15,
                "budget_fit": 10,
                "staffing_schedule": 10,
            },
            "thresholds": {"go": {"min_score": 70, "min_evidence_ratio": 0.5}, "no_go": {"max_score": 20}},
        },
    }
    notice = {
        "bid_no": "R99TEST",
        "bid_ord": "000",
        "title": "생성형 LLM RAG 플랫폼 구축",
        "org": "테스트기관",
        "budget_eok": 10,
        "nature": "시스템 구축·고도화",
        "scope": "생성형·Agent",
        "close_at": "2099-12-01 18:00",
    }
    analysis = {
        "evaluation": {
            "items": [
                {"id": "E1", "name": "기술", "points": 40},
                {"id": "E2", "name": "수행", "points": 20},
            ]
        },
        "requirements": [{"id": "ASR-1", "category": "ASR"}, {"id": "SFR-1", "category": "SFR"}],
        "outline_constraints": {"page_limit": 50},
    }
    strat = build_company_strategy(ROOT, notice, analysis, profile=profile)
    assert strat is not None
    assert strat["profile_present"] is True
    assert strat["verdict"] in ("GO", "REVIEW", "NO-GO")
    assert strat["focus"]
    assert any("배점 상위" in f for f in strat["focus"])
    assert strat.get("track_record")
    draft = strat.get("draft") or {}
    assert draft.get("win_themes")
    assert draft.get("participation")
    # Must not embed raw profile keys
    assert "todo_qualifications" not in str(strat)
    assert "scoring" not in str(strat)
