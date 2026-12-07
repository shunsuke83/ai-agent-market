"""Stage 2: score sim (KOMERI 86/84/83), page allocation, market enrich."""

from __future__ import annotations

from pathlib import Path

from g2b.rfp_enrich import (
    allocate_pages,
    build_score_bar,
    enrich_analysis,
    extract_grade_scales,
    extract_outline_constraints,
    komeri_sim_ok,
    simulate_scores,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "rfp"


def test_komeri_grade_sim_86_84_83() -> None:
    body = (FIXTURES / "R26BK01864570-000" / "gold_body.md").read_text(encoding="utf-8")
    scales = extract_grade_scales(body)
    assert any(s["max_points"] == 10 for s in scales)
    items = [{"id": f"E{i}", "name": f"i{i}", "points": 10} for i in range(8)] + [
        {"id": f"F{i}", "name": f"f{i}", "points": 5} for i in range(4)
    ]
    analysis = {
        "bid_no": "R26BK01864570",
        "bid_ord": "000",
        "evaluation": {"items": items, "grade_scale": scales, "total_points": 100},
    }
    sim = simulate_scores(analysis, body=body)
    by_id = {s["id"]: s for s in sim["scenarios"]}
    assert by_id["komeri_86"]["score"] == 86.0
    assert by_id["komeri_84"]["score"] == 84.0
    assert by_id["komeri_83"]["score"] == 83.0
    assert komeri_sim_ok({**analysis, "score_simulation": sim}) is True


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
    items = [{"id": f"E{i}", "name": f"i{i}", "points": 10} for i in range(8)] + [
        {"id": f"F{i}", "name": f"f{i}", "points": 5} for i in range(4)
    ]
    analysis = {
        "bid_no": "R26BK01864570",
        "bid_ord": "000",
        "evaluation": {"items": items, "total_points": 100},
        "source_files": [{"name": "rfp.hwp"}],
    }
    enrich_analysis(analysis, body, {"bid_no": "R26BK01864570", "bid_ord": "000", "org": "테스트"}, ROOT)
    assert analysis["score_bar"]["total_points"] == 100
    assert analysis["score_simulation"]["scenarios"]
    assert analysis["outline_constraints"]["page_limit"] == 40
    assert analysis["outline_constraints"]["page_allocation"]
    assert komeri_sim_ok(analysis) is True
