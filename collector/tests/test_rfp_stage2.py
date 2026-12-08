"""Stage 2: score sim (KOMERI 86/84/83), page allocation, market enrich."""

from __future__ import annotations

from pathlib import Path

from g2b.rfp_enrich import (
    allocate_pages,
    build_score_bar,
    enrich_analysis,
    extract_grade_scales,
    extract_outline_constraints,
    extract_page_limit,
    komeri_sim_ok,
    simulate_scores,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "rfp"


def _komeri_items() -> list[dict]:
    # 정량 40(4×10) + 정성 4×10 + 4×5
    items = [{"id": f"Q{i}", "name": f"정량{i}", "kind": "정량", "points": 10} for i in range(4)]
    items += [{"id": f"E{i}", "name": f"정성{i}", "kind": "정성", "points": 10} for i in range(4)]
    items += [{"id": f"F{i}", "name": f"정성5-{i}", "kind": "정성", "points": 5} for i in range(4)]
    return items


def test_komeri_grade_sim_86_84_83() -> None:
    body = (FIXTURES / "R26BK01864570-000" / "gold_body.md").read_text(encoding="utf-8")
    scales = extract_grade_scales(body)
    assert any(s["max_points"] == 10 for s in scales)
    analysis = {
        "bid_no": "R26BK01864570",
        "bid_ord": "000",
        "evaluation": {"items": _komeri_items(), "grade_scale": scales, "total_points": 100},
    }
    sim = simulate_scores(analysis, body=body)
    by_id = {s["id"]: s for s in sim["scenarios"]}
    assert by_id["komeri_86"]["score"] == 86.0
    assert by_id["komeri_84"]["score"] == 84.0
    assert by_id["komeri_83"]["score"] == 83.0
    assert komeri_sim_ok({**analysis, "score_simulation": sim}) is True


def test_komeri_sim_from_production_like_kinds() -> None:
    """Nightly Gemini labeled only 30pt 정량; name cues must still yield 86/84/83."""
    body = (FIXTURES / "R26BK01864570-000" / "gold_body.md").read_text(encoding="utf-8")
    scales = extract_grade_scales(body)
    items = [
        {"id": "EVAL-001", "name": "인력․조직 관리․기술", "kind": "정성", "points": 10},
        {"id": "EVAL-002", "name": "경영상태", "kind": "정량", "points": 10},
        {"id": "EVAL-003", "name": "업체실적", "kind": "정량", "points": 10},
        {"id": "EVAL-004", "name": "보유 기술 실적", "kind": "정량", "points": 10},
        {"id": "EVAL-005", "name": "플랫폼 아키텍처 및 확장성", "kind": "정성", "points": 10},
        {"id": "EVAL-006", "name": "AI 서비스 기능 완성도", "kind": "정성", "points": 10},
        {"id": "EVAL-007", "name": "데이터 관리 및 보안체계", "kind": "정성", "points": 10},
        {"id": "EVAL-008", "name": "시스템 안정성 및 운영성", "kind": "정성", "points": 10},
        {"id": "EVAL-009", "name": "사업 수행전략 및 추진체계", "kind": "정성", "points": 5},
        {"id": "EVAL-010", "name": "요구사항 및 기술 적합성", "kind": "정성", "points": 5},
        {"id": "EVAL-011", "name": "품질보증 및 유지관리 계획", "kind": "정성", "points": 5},
        {"id": "EVAL-012", "name": "기술지원 및 운영지원 계획", "kind": "정성", "points": 5},
    ]
    analysis = {
        "bid_no": "R26BK01864570",
        "bid_ord": "000",
        "evaluation": {"items": items, "grade_scale": scales, "total_points": 100},
    }
    sim = simulate_scores(analysis, body=body)
    by_id = {s["id"]: s for s in sim["scenarios"]}
    assert by_id["komeri_86"]["score"] == 86.0
    assert komeri_sim_ok({**analysis, "score_simulation": sim}) is True


def test_no_scenarios_without_grade_table() -> None:
    analysis = {
        "bid_no": "X",
        "bid_ord": "000",
        "evaluation": {
            "items": [{"id": "E1", "name": "a", "points": 10, "kind": "정성"}],
            "total_points": 10,
        },
    }
    sim = simulate_scores(analysis, body="배점만 있고 등급표 없음")
    assert sim["scenarios"] == []


def test_page_limit_sentences() -> None:
    assert extract_page_limit("제안서는 A4 50쪽 이내로 작성한다") == 50
    assert extract_page_limit("제안서 본문은 100페이지 이내로 작성") == 100
    assert extract_page_limit("정성제안서는 30매 이내") == 30
    assert extract_page_limit("제안서 작성요령은 별첨 15쪽을 참조한다") is None
    assert extract_page_limit("제출 서류 목록은 본 제안요청서 37쪽 참조") is None
    assert extract_page_limit("요약서 10쪽 이내, 본문 80쪽 이내") == 80
    # Limit in the following sentence after proposal context
    assert extract_page_limit("제안서는 다음을 따른다. 본문은 50쪽 이내로 작성한다.") == 50


def test_page_allocation_sums_to_limit() -> None:
    outline = extract_outline_constraints("제안서는 총 50쪽 이내로 작성한다.\n제안서 목차\n1. 개요\n2. 기술\n")
    assert outline["page_limit"] == 50
    bar = build_score_bar(
        {
            "evaluation": {
                "items": [
                    {"id": "E1", "name": "A", "points": 30},
                    {"id": "E2", "name": "B", "points": 20},
                ],
                "total_points": 50,
            }
        }
    )
    alloc = allocate_pages(outline, bar)
    assert alloc
    assert abs(sum(r["pages"] for r in alloc) - 50) < 0.01


def test_enrich_attaches_stage2_fields() -> None:
    body = (FIXTURES / "R26BK01864570-000" / "gold_body.md").read_text(encoding="utf-8")
    body += "\n제안서는 총 40쪽 이내로 작성한다.\n"
    analysis = {
        "bid_no": "R26BK01864570",
        "bid_ord": "000",
        "evaluation": {"items": _komeri_items(), "total_points": 100},
        "source_files": [{"name": "rfp.hwp"}],
    }
    enrich_analysis(analysis, body, {"bid_no": "R26BK01864570", "bid_ord": "000", "org": "테스트"}, ROOT)
    assert analysis["score_bar"]["total_points"] == 100
    assert analysis["score_simulation"]["scenarios"]
    assert analysis["outline_constraints"]["page_limit"] == 40
    assert analysis["outline_constraints"]["page_allocation"]
    assert komeri_sim_ok(analysis) is True
