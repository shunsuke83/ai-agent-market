"""Stage 1: strict gold gates, adversarial fails, PDF structure, analyze checks."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

GOLD_IDS = ("R26BK01864570-000", "R26BK01849452-000")
GOLD_EXPECT = {
    "R26BK01864570-000": {"requirements": 17, "points_sum": 100},
    "R26BK01849452-000": {"requirements": 88, "points_sum": 90},
}
PDF_GOLD_FIXTURES = {
    "R26BK01839998-000": "_kordoc_제안요청서_최종_1118.md",
    "R26BK01817766-000": "_kordoc_4.제안요청서.md",
}


def _hwp(nid: str) -> Path | None:
    d = ROOT / "fixtures" / "rfp" / nid
    if not d.is_dir():
        return None
    for p in d.iterdir():
        if p.suffix.lower() in {".hwp", ".hwpx"} and "제안" in p.name:
            return p
    for p in d.iterdir():
        if p.suffix.lower() in {".hwp", ".hwpx"} and not p.name.startswith("_"):
            return p
    return None


def _pdf_rfp(nid: str) -> Path | None:
    d = ROOT / "fixtures" / "rfp" / nid
    if not d.is_dir():
        return None
    for p in d.iterdir():
        if p.suffix.lower() == ".pdf" and "제안" in p.name and not p.name.startswith("_"):
            return p
    for p in d.iterdir():
        if p.suffix.lower() == ".pdf" and not p.name.startswith("_"):
            return p
    return None


def _syhwp_available() -> bool:
    try:
        import syhwp  # noqa: F401

        return True
    except ImportError:
        return False


@pytest.mark.skipif(not _syhwp_available(), reason="syhwp not installed")
@pytest.mark.parametrize("nid", GOLD_IDS)
def test_extract_gold_metrics(nid: str) -> None:
    from g2b.rfp_checks import gold_gate, gold_metrics
    from g2b.rfp_extract import SYHWP_PIN, extract_file

    path = _hwp(nid)
    assert path is not None, f"missing fixture HWP for {nid}"
    doc = extract_file(path)
    assert doc["chars"] > 1000, doc.get("error")
    assert doc["extractor"] == "syhwp"
    assert doc.get("extractor_version") == SYHWP_PIN or doc.get("extractor_version")
    gate = gold_gate(nid, gold_metrics(doc["body_md"] or ""))
    assert gate["pass"], gate
    assert gate["table_ok"] is True


@pytest.mark.skipif(not _syhwp_available(), reason="syhwp not installed")
def test_rfp_py_fails_table_gate_komeri() -> None:
    """Plain rfp.py extract can match ID/points but has no tables — must fail."""
    from g2b.rfp import extract_text
    from g2b.rfp_checks import gold_gate, gold_metrics

    path = _hwp("R26BK01864570-000")
    assert path is not None
    text = extract_text(path.read_bytes())
    m = gold_metrics(text)
    assert m["req_count"] == 17
    assert m["points_sum_est"] == 100
    assert m["has_table_structure"] is False
    gate = gold_gate("R26BK01864570-000", m)
    assert gate["pass"] is False
    assert gate["table_ok"] is False


def test_adversarial_extractions_fail_gold() -> None:
    """Five wrong extracts that used to pass loose gates must fail."""
    from g2b.rfp_checks import gold_gate, gold_metrics

    cases = [
        # 1) ID soup, no table
        "ASR-1 ASR-2 ASR-3 ASR-4 ASR-5 ASR-6 ASR-7 RCR-1 RCR-2 "
        "QCR-1 QCR-2 QCR-3 PMR-1 PMR-2 PMR-3 PMR-4 PSR-1 배점 100점",
        # 2) Sum phrase only
        "기술능력평가 배점은 총 100점입니다. 요구사항 ASR-1.",
        # 3) Grade rows as prose, no markdown/html table
        (
            "ASR-1 ASR-2 ASR-3 ASR-4 ASR-5 ASR-6 ASR-7 RCR-1 RCR-2 "
            "QCR-1 QCR-2 QCR-3 PMR-1 PMR-2 PMR-3 PMR-4 PSR-1 "
            "평가항목 및 배점 "
            + ("우수 양호 보통 미흡 10 7 5 2 " * 8)
            + ("우수 양호 보통 미흡 5 4 3 2 " * 4)
        ),
        # 4) Wrong req count but fake 100점
        "| a | b |\n|---|---|\n| 1 | 2 |\n평가 100점 ASR-1",
        # 5) Duplicate HTML grades that old collapse fudge would fix to 100
        (
            "ASR-1 ASR-2 ASR-3 ASR-4 ASR-5 ASR-6 ASR-7 RCR-1 RCR-2 "
            "QCR-1 QCR-2 QCR-3 PMR-1 PMR-2 PMR-3 PMR-4 PSR-1 "
            "평가항목 및 배점 <table>"
            + ("<tr><td>미흡 10 7 5 2</td></tr>" * 16)
            + ("<tr><td>미흡 5 4 3 2</td></tr>" * 8)
            + "</table>"
        ),
    ]
    for i, body in enumerate(cases):
        gate = gold_gate("R26BK01864570-000", gold_metrics(body))
        assert gate["pass"] is False, f"case {i + 1} unexpectedly passed: {gate}"


@pytest.mark.parametrize("nid,md_name", list(PDF_GOLD_FIXTURES.items()))
def test_pdf_kordoc_fixture_structure_gate(nid: str, md_name: str) -> None:
    from g2b.rfp_checks import gold_metrics, pdf_structure_gate

    path = ROOT / "fixtures" / "rfp" / nid / md_name
    assert path.is_file(), path
    text = path.read_text(encoding="utf-8", errors="ignore")
    m = gold_metrics(text)
    gate = pdf_structure_gate(nid, m, extractor="kordoc@4.25.52")
    assert gate["pass"], gate


def test_pdf_live_extract_when_available() -> None:
    """Live PDF→kordoc path (skip if npx/kordoc unavailable)."""
    from g2b.rfp_checks import gold_metrics, pdf_structure_gate
    from g2b.rfp_extract import extract_file

    nid = "R26BK01839998-000"
    path = _pdf_rfp(nid)
    if path is None:
        pytest.skip("no PDF fixture")
    doc = extract_file(path)
    if doc["extractor"] == "rfp.py" or (doc.get("chars") or 0) < 1000:
        pytest.skip(f"kordoc unavailable: {doc.get('error')}")
    m = gold_metrics(doc["body_md"] or "")
    gate = pdf_structure_gate(nid, m, extractor=doc.get("extractor"))
    assert gate["pass"], (gate, doc.get("extractor"), doc.get("chars"))


@pytest.mark.skipif(not _syhwp_available(), reason="syhwp not installed")
@pytest.mark.parametrize("nid", GOLD_IDS)
def test_analyze_gold_no_llm(nid: str) -> None:
    from g2b.normalize import read_notices
    from g2b.rfp_analyze import analyze_notice

    notices = read_notices(ROOT / "data" / "notices.json", collapse=True)
    bid_no, bid_ord = nid.rsplit("-", 1)
    n = next(
        (x for x in notices if x.get("bid_no") == bid_no and (x.get("bid_ord") or "000") == bid_ord),
        None,
    )
    if n is None:
        n = {
            "bid_no": bid_no,
            "bid_ord": bid_ord,
            "title": nid,
            "org": "fixture",
            "payload": {"notice_files": []},
        }
    rec = analyze_notice(ROOT, n, no_llm=True, refresh_extract=True)
    expect = GOLD_EXPECT[nid]
    checks = rec.get("checks") or {}
    metrics = checks.get("body_metrics") or {}
    assert metrics.get("req_count") == expect["requirements"], metrics
    assert metrics.get("points_sum_est") == expect["points_sum"], metrics
    assert metrics.get("has_table_structure") is True
    assert rec["status"] == "ok"
    assert checks.get("requirement_count_ok") is True
    assert checks.get("points_sum_ok") is True
    assert checks.get("table_structure_ok") is True
    out = ROOT / "data" / "rfp_analysis" / f"{nid}.json"
    assert out.is_file()
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert saved["status"] == "ok"


def test_sync_rfp_dry_run() -> None:
    from g2b.sync_d1 import sync_rfp_to_d1

    summary = sync_rfp_to_d1(ROOT, dry_run=True)
    assert summary.get("dry_run") is True
    assert "statements" in summary


def test_checks_quote_and_incomplete() -> None:
    from g2b.rfp_checks import run_checks

    body = "ASR-1 요구사항 본문 우수 양호 보통 미흡 10 7 5 2 " * 2
    analysis = {
        "bid_no": "X",
        "bid_ord": "000",
        "requirements": [{"id": "ASR-1", "text": "t", "cite": {"quote": "ASR-1", "source_file": "a.hwp"}}],
        "evaluation": {
            "items": [{"id": "E1", "name": "n", "points": 10, "cite": {"quote": "10", "source_file": "a.hwp"}}]
        },
        "business_card": {},
    }
    out = run_checks(analysis, body, {})
    assert out["checks"]["cite_found"][0]["ok"] is True
