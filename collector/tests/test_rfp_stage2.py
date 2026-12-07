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
