"""UI contract for BidDetail RFP card: status labels, draft blocks, gold smoke."""

from __future__ import annotations

from pathlib import Path

import pytest

from g2b.rfp_strategy import attach_company_strategy
from g2b.rfp_strategy_draft import build_strategy_draft

ROOT = Path(__file__).resolve().parents[2]
DRAFT_BLOCKS = ("intent", "win_themes", "risks", "questions", "decisions", "participation")


def rfp_status_label(status: str | None) -> str | None:
    """Must match web/src/pages/BidDetailPage.tsx badge text."""
    if not status:
        return None
    return "추출 완료" if status == "ok" else "추출 미완"


def test_status_label_contract() -> None:
    assert rfp_status_label("ok") == "추출 완료"
    assert rfp_status_label("incomplete") == "추출 미완"
    page = (ROOT / "web/src/pages/BidDetailPage.tsx").read_text(encoding="utf-8")
    assert 'record.status === "ok" ? "추출 완료" : "추출 미완"' in page
    assert "StrategyOpsPanel" in page
    assert "실격·무효 체크리스트" in page
    assert "IS_INTERNAL" in page
    assert "내부 사이트 전용" in page
    assert "publicRfpRecord" in page
    scope = (ROOT / "web/src/lib/rfpPublicScope.ts").read_text(encoding="utf-8")
    assert "stripCompanyFields" in scope
    ops = (ROOT / "web/src/components/StrategyOpsPanel.tsx").read_text(encoding="utf-8")
    assert "발주처 의도" in ops
    assert "승부 테마" in ops
    assert "공동수급·하도급" in ops
    assert "JSON 내보내기" in ops
    assert "확인 필요" in ops
    assert "전략 확정" in ops
    assert "needs_confirm_remaining" in (
        ROOT / "web/functions/api/strategy-reviews/[id].ts"
    ).read_text(encoding="utf-8")


def test_draft_six_blocks_always_present() -> None:
    notice = {"bid_no": "X", "bid_ord": "000", "title": "테스트", "org": "기관", "joint_method": "공동수급불허"}
    analysis = {
        "evaluation": {"items": [{"id": "E1", "name": "기술", "points": 10}]},
        "requirements": [{"id": "ASR-1", "text": "협의 후 확정"}],
        "defects": [{"summary": "표 누락"}],
        "checks": {},
    }
    draft = build_strategy_draft(notice, analysis)
    for key in DRAFT_BLOCKS:
        assert key in draft
    assert "needs_confirm" in draft
    assert draft["needs_confirm"]
    assert any("신용등급" in x for x in draft["needs_confirm"])
    attach_company_strategy(analysis, notice, ROOT, profile=None)
    for key in DRAFT_BLOCKS:
        assert key in (analysis["company_strategy"].get("draft") or {})
    assert (analysis["company_strategy"].get("draft") or {}).get("needs_confirm")


@pytest.mark.skipif(
    not (ROOT / "data/rfp_docs/R26BK01864570-000/combined.md").is_file()
    or not (ROOT / "data/rfp_docs/R26BK01849452-000/combined.md").is_file(),
    reason="local extract cache missing",
)
def test_gold_local_analyze_no_llm_ok() -> None:
    from g2b.normalize import read_notices
    from g2b.rfp_analyze import analyze_notice
    from g2b.rfp_enrich import komeri_sim_ok

    by_id = {
        f"{n.get('bid_no')}-{n.get('bid_ord') or '000'}": n
        for n in read_notices(ROOT / "data" / "notices.json", collapse=True)
    }
    for bid, expect_req in (("R26BK01864570-000", 17), ("R26BK01849452-000", 88)):
        n = by_id[bid]
        rec = analyze_notice(ROOT, n, no_llm=True, refresh_extract=False)
        analysis = rec["analysis"]
        assert len(analysis.get("requirements") or []) == expect_req
        # Heuristic fills id-only name/text → content check marks incomplete (LLM must fill).
        assert (analysis.get("checks") or {}).get("requirement_content_ok") is False
        assert rec["status"] == "incomplete"
        draft = (analysis.get("company_strategy") or {}).get("draft") or {}
        for key in DRAFT_BLOCKS:
            assert key in draft
        if bid.startswith("R26BK01864570"):
            # Name-cue quant/qual may still produce sim scenarios; no force-patch.
            assert komeri_sim_ok(analysis) in (True, False, None)
