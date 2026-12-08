"""Gold RFP cost baseline helpers."""

from __future__ import annotations

from pathlib import Path

from g2b.rfp_cost import build_report, compare_to_baseline, render_markdown, write_baseline

ROOT = Path(__file__).resolve().parents[2]


def test_build_report_has_gold_rows() -> None:
    report = build_report(ROOT)
    assert report["gold"]
    assert report["totals"]["bids"] + report["totals"]["missing"] == len(report["gold"])
    md = render_markdown(report)
    assert "RFP 분석 비용 기준선" in md
    assert "R26BK01864570-000" in md


def test_write_and_compare_baseline(tmp_path: Path) -> None:
    # Use real repo analysis if present; otherwise skip compare path still ok.
    report = build_report(ROOT)
    wrote = write_baseline(ROOT, report)
    assert (ROOT / wrote["markdown"]).is_file()
    assert (ROOT / wrote["json"]).is_file()
    cmp = compare_to_baseline(ROOT, report, max_token_ratio=1.25)
    assert cmp.get("ok") is True
