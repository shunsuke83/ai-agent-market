"""Stage 1: structured checks, gold gates, PDF structure, CI-safe fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "rfp"

GOLD_IDS = ("R26BK01864570-000", "R26BK01849452-000")
GOLD_EXPECT = {
    "R26BK01864570-000": {"requirements": 17, "points_sum": 100},
    "R26BK01849452-000": {"requirements": 88, "points_sum": 90},
}
PDF_GOLD_FIXTURES = {
    "R26BK01839998-000": "_kordoc_제안요청서.md",
    "R26BK01817766-000": "_kordoc_제안요청서.md",
}


def _repo_hwp(nid: str) -> Path | None:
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


def _syhwp_available() -> bool:
    try:
        import syhwp  # noqa: F401

        return True
    except ImportError:
        return False


@pytest.mark.parametrize("nid", GOLD_IDS)
def test_committed_gold_body_passes_gate(nid: str) -> None:
    from g2b.rfp_checks import gold_gate, gold_metrics

    path = FIXTURES / nid / "gold_body.md"
    assert path.is_file(), path
    gate = gold_gate(nid, gold_metrics(path.read_text(encoding="utf-8")))
    assert gate["pass"], gate


def test_structured_output_mismatch_fails_checks() -> None:
    """Body can be gold-perfect; wrong requirements/eval must not get ok / ✓."""
    from g2b.rfp_checks import run_checks

    body = (FIXTURES / "R26BK01864570-000" / "gold_body.md").read_text(encoding="utf-8")
    analysis = {
        "bid_no": "R26BK01864570",
        "bid_ord": "000",
        "requirements": [
            {"id": "ASR-1", "text": "a", "cite": {"quote": "ASR-1", "source_file": "x.hwp"}},
            {"id": "ASR-2", "text": "b", "cite": {"quote": "ASR-2", "source_file": "x.hwp"}},
            {"id": "ASR-3", "text": "c", "cite": {"quote": "ASR-3", "source_file": "x.hwp"}},
        ],
        "evaluation": {
            "items": [
                {
                    "id": "E1",
                    "name": "x",
                    "points": 55,
                    "criteria_quote": "55",
                    "cite": {"quote": "ASR-1", "source_file": "x.hwp"},
                }
            ]
        },
        "business_card": {},
    }
    out = run_checks(analysis, body, {"award_method": "규격가격동시입찰-test", "contract_method": "제한경쟁"})
    assert out["status"] != "ok"
    assert out["checks"]["requirement_count_ok"] is False
    assert out["checks"]["points_sum_ok"] is False
    assert out["checks"]["struct"]["req_count"] == 3
    assert out["checks"]["struct"]["points_sum"] == 55


def test_non_gold_still_has_badges() -> None:
    from g2b.rfp_checks import run_checks

    body = "| a | b |\n|---|---|\n| 1 | 2 |\n평가항목 및 배점 미흡 10 7 5 2 ASR-1\n"
    analysis = {
        "bid_no": "X99",
        "bid_ord": "000",
        "requirements": [{"id": "ASR-1", "text": "t", "cite": {"quote": "ASR-1", "source_file": "a.hwp"}}],
        "evaluation": {
            "items": [
                {
                    "id": "E1",
                    "name": "n",
                    "points": 10,
                    "criteria_quote": "10",
                    "cite": {"quote": "10", "source_file": "a.hwp"},
                }
            ]
        },
        "business_card": {},
    }
    out = run_checks(analysis, body, {})
    assert out["checks"]["requirement_count_ok"] is not None
    assert out["checks"]["points_sum_ok"] is not None
    assert out["checks"]["table_structure_ok"] is True


def test_adversarial_extractions_fail_gold() -> None:
    from g2b.rfp_checks import gold_gate, gold_metrics

    cases = [
        "ASR-1 ASR-2 ASR-3 ASR-4 ASR-5 ASR-6 ASR-7 RCR-1 RCR-2 "
        "QCR-1 QCR-2 QCR-3 PMR-1 PMR-2 PMR-3 PMR-4 PSR-1 배점 100점",
        "기술능력평가 배점은 총 100점입니다. 요구사항 ASR-1.",
        (
            "ASR-1 ASR-2 ASR-3 ASR-4 ASR-5 ASR-6 ASR-7 RCR-1 RCR-2 "
            "QCR-1 QCR-2 QCR-3 PMR-1 PMR-2 PMR-3 PMR-4 PSR-1 "
            "평가항목 및 배점 "
            + ("우수 양호 보통 미흡 10 7 5 2 " * 8)
            + ("우수 양호 보통 미흡 5 4 3 2 " * 4)
        ),
        "| a | b |\n|---|---|\n| 1 | 2 |\n평가 100점 ASR-1",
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
def test_pdf_structure_gate_committed(nid: str, md_name: str) -> None:
    from g2b.rfp_checks import gold_metrics, pdf_structure_gate

    path = FIXTURES / nid / md_name
    assert path.is_file(), path
    text = path.read_text(encoding="utf-8", errors="ignore")
    gate = pdf_structure_gate(nid, gold_metrics(text), extractor="kordoc@4.25.52")
    assert gate["pass"], gate


def test_pack_body_for_llm_marks_truncation() -> None:
    from g2b.rfp_checks import pack_body_for_llm

    body = ("앞부분 " * 20000) + "평가항목 및 배점 핵심구간 " + ("중간 " * 20000) + ("뒷부분 " * 20000)
    packed = pack_body_for_llm(body, budget=50_000)
    assert packed["truncated"] is True
    assert packed["sent_chars"] <= 50_000
    assert packed["body_chars"] == len(body)
    assert "평가항목" in packed["text"]


def test_pack_body_merges_overlap_and_keeps_eval() -> None:
    from g2b.rfp_checks import pack_body_for_llm

    # Many "요구사항" hits would previously duplicate the same window and drop the eval table.
    head = "제안요청서 본문 " + ("요건설명 " * 5000)
    req_spam = "".join(f"\n요구사항 {i} " + ("상세 " * 200) for i in range(40))
    eval_table = "\n\n평가항목 및 배점\n| 항목 | 배점 |\n|---|---|\n| A | 30 |\n| B | 60 |\n"
    body = head + req_spam + eval_table + ("부록 " * 8000)
    packed = pack_body_for_llm(body, budget=40_000)
    assert packed["truncated"] is True
    assert "평가항목 및 배점" in packed["text"]
    assert packed["text"].count("평가항목 및 배점") == 1
    # Head / 제안요청서 retained
    assert "제안요청서 본문" in packed["text"]


def test_pack_body_long_doc_keeps_single_eval() -> None:
    from g2b.rfp_checks import pack_body_for_llm

    head = "제안요청서 " + ("본문내용 " * 20000)
    spam = "".join(f"\n요구사항 {i} " + ("상세 " * 100) for i in range(80))
    evalt = "\n\n평가항목 및 배점\n|항목|배점|\n|---|---|\n|A|20|\n|B|30|\n"
    tail = "부록 " * 30000
    packed = pack_body_for_llm(head + spam + evalt + tail)
    assert packed["truncated"] is True
    assert "평가항목 및 배점" in packed["text"]
    assert packed["text"].count("평가항목 및 배점") == 1


def test_notice_meta_helpers_prefer_top_level() -> None:
    from g2b.rfp_checks import notice_award_method, notice_joint_method, notice_tech_price

    n = {
        "award_method": "규격가격동시입찰-제안적격자",
        "contract_method": "제한경쟁",
        "joint_method": "(없음)공동수급불허",
        "tech_rate": 90.0,
        "price_rate": 10.0,
        "payload": None,
    }
    assert "규격가격" in (notice_award_method(n) or "")
    assert notice_award_method(n) != n["contract_method"]
    assert "공동" in (notice_joint_method(n) or "")
    assert notice_tech_price(n) == (90.0, 10.0)


def test_select_targets_uses_score_or_open(monkeypatch: pytest.MonkeyPatch) -> None:
    from g2b import rfp_analyze as ra

    notices = [
        {
            "bid_no": "R26BK01864570",
            "bid_ord": "000",
            "close_at": "2099-01-01 00:00",
            "notice_files": [{"name": "a.hwp", "url": "http://x"}],
        },
        {
            "bid_no": "R26BK01849452",
            "bid_ord": "000",
            "close_at": "2099-01-01 00:00",
            "notice_files": [{"name": "b.hwp", "url": "http://x"}],
        },
        {
            "bid_no": "OPEN1",
            "bid_ord": "000",
            "close_at": "2099-01-01 00:00",
            "notice_files": [{"name": "c.hwp", "url": "http://x"}],
            "title": "AI 플랫폼",
        },
        {
            "bid_no": "OPEN2",
            "bid_ord": "000",
            "close_at": "2099-01-01 00:00",
            "notice_files": [{"name": "d.hwp", "url": "http://x"}],
            "title": "AX 구축",
        },
    ]
    monkeypatch.setattr("g2b.gonogo.load_profile", lambda: None)
    targets = ra._select_analyze_targets(notices, limit=4, repo_root=ROOT)
    assert len(targets) == 4
    ids = {ra._notice_id(n) for n in targets}
    assert "R26BK01864570-000" in ids
    assert "OPEN1-000" in ids or "OPEN2-000" in ids


@pytest.mark.skipif(not _syhwp_available(), reason="syhwp not installed")
@pytest.mark.parametrize("nid", GOLD_IDS)
def test_extract_gold_metrics_live_hwp(nid: str) -> None:
    from g2b.rfp_checks import gold_gate, gold_metrics
    from g2b.rfp_extract import extract_file

    path = _repo_hwp(nid)
    if path is None:
        pytest.skip(f"no local fixtures/rfp HWP for {nid}")
    doc = extract_file(path)
    assert doc["chars"] > 1000, doc.get("error")
    assert doc["extractor"] == "syhwp"
    gate = gold_gate(nid, gold_metrics(doc["body_md"] or ""))
    assert gate["pass"], gate


@pytest.mark.skipif(not _syhwp_available(), reason="syhwp not installed")
def test_rfp_py_fails_table_gate_komeri() -> None:
    from g2b.rfp import extract_text
    from g2b.rfp_checks import gold_gate, gold_metrics

    path = _repo_hwp("R26BK01864570-000")
    if path is None:
        pytest.skip("no local fixtures/rfp HWP")
    text = extract_text(path.read_bytes())
    m = gold_metrics(text)
    assert m["has_table_structure"] is False
    assert gold_gate("R26BK01864570-000", m)["pass"] is False


def test_sync_rfp_dry_run() -> None:
    from g2b.sync_d1 import sync_rfp_to_d1

    summary = sync_rfp_to_d1(ROOT, dry_run=True)
    assert summary.get("dry_run") is True
    assert "statements" in summary


def test_checks_quote_and_incomplete() -> None:
    from g2b.rfp_checks import run_checks

    body = "| a | b |\n|---|---|\n| 1 | 2 |\nASR-1 요구사항 본문 우수 양호 보통 미흡 10 7 5 2 "
    analysis = {
        "bid_no": "X",
        "bid_ord": "000",
        "requirements": [
            {
                "id": "ASR-1",
                "name": "접근통제",
                "text": "인가된 사용자만 접근한다",
                "cite": {"quote": "ASR-1", "source_file": "a.hwp"},
            }
        ],
        "evaluation": {
            "items": [{"id": "E1", "name": "n", "points": 10, "cite": {"quote": "10", "source_file": "a.hwp"}}],
            "total_points": 10,
        },
        "business_card": {},
    }
    out = run_checks(analysis, body, {})
    assert out["checks"]["cite_found"][0]["ok"] is True
    assert out["checks"]["points_sum_ok"] is True
    assert out["checks"]["requirement_content_ok"] is True


def test_merge_llm_recovers_sparse_requirements() -> None:
    from g2b.rfp_analyze import _merge_llm

    base_reqs = [{"id": f"SFR-{i:03d}", "text": f"SFR-{i:03d}", "name": f"SFR-{i:03d}"} for i in range(1, 89)]
    base = {
        "bid_no": "R26BK01849452",
        "bid_ord": "000",
        "requirements": base_reqs,
        "evaluation": {
            "items": [{"id": f"E{i}", "name": f"n{i}", "points": p} for i, p in enumerate([5, 5, 30, 15, 5, 10, 10, 5, 5], 1)],
            "total_points": 90,
            "tech_price_ratio": {"tech": 90, "price": 10},
        },
        "business_card": {},
    }
    llm = {
        "requirements": base_reqs[:5],
        "evaluation": {
            "items": [
                *[{"id": f"E{i}", "name": f"n{i}", "points": p} for i, p in enumerate([5, 5, 30, 15, 5, 10, 10, 5, 5], 1)],
                {"id": "E10", "name": "가격제안", "points": 10},
            ],
            "total_points": 100,
            "tech_price_ratio": {"tech": 90, "price": 10},
        },
    }
    out = _merge_llm(base, llm, "gemini-3.6-flash")
    assert len(out["requirements"]) == 88
    items = (out.get("evaluation") or {}).get("items") or []
    assert len(items) == 9
    assert sum(float(i.get("points") or 0) for i in items) == 90


def test_overlay_norm_req_id_dedupes_padding() -> None:
    from g2b.rfp_analyze import _overlay_requirements

    base = [{"id": "SFR-1", "name": "SFR-1", "text": "SFR-1", "cite": {"quote": "SFR-1"}}]
    llm = [{"id": "SFR-01", "name": "로그인 기능", "text": "사용자는 로그인할 수 있어야 한다"}]
    out = _overlay_requirements(base, llm, keep_extra=True)
    assert len(out) == 1
    assert out[0]["id"] == "SFR-1"
    assert out[0]["name"] == "로그인 기능"
    assert "로그인" in out[0]["text"]


def test_requirement_content_check_fails_id_only() -> None:
    from g2b.rfp_checks import run_checks

    body = "| a | b |\n|---|---|\n| 1 | 2 |\nASR-1 요구사항 본문 "
    analysis = {
        "bid_no": "X",
        "bid_ord": "000",
        "requirements": [
            {"id": "ASR-1", "name": "ASR-1", "text": "ASR-1", "cite": {"quote": "ASR-1", "source_file": "a"}}
        ],
        "evaluation": {
            "items": [{"id": "E1", "name": "n", "points": 10, "cite": {"quote": "10", "source_file": "a"}}],
            "total_points": 10,
        },
        "business_card": {},
    }
    out = run_checks(analysis, body, {})
    assert out["checks"]["requirement_content_ok"] is False
    assert out["checks"]["incomplete_extraction"] is True

    analysis["requirements"] = [
        {
            "id": "ASR-1",
            "name": "시스템 접근",
            "text": "사용자는 인증 후 접근한다",
            "cite": {"quote": "ASR-1", "source_file": "a"},
        }
    ]
    out2 = run_checks(analysis, body, {})
    assert out2["checks"]["requirement_content_ok"] is True


def test_non_gold_points_use_declared_total_not_paren() -> None:
    from g2b.rfp_checks import run_checks

    # Paren numbers (1)(2)(3) would sum to 6 under the old body regex path.
    body = (
        "| a | b |\n|---|---|\n| 1 | 2 |\n"
        "평가항목 및 배점 (1) (2) (3)\n"
        "요구사항 기능 20건 설명 " + ("항목 " * 50)
    )
    items = [
        {"id": f"E{i}", "name": f"n{i}", "points": 4.5, "cite": {"quote": "평가항목", "source_file": "a"}}
        for i in range(20)
    ]
    analysis = {
        "bid_no": "Y",
        "bid_ord": "000",
        "requirements": [
            {
                "id": f"RQ-{i}",
                "name": f"기능 {i}",
                "text": f"요구사항 기능 {i} 설명",
                "cite": {"quote": "요구사항", "source_file": "a"},
            }
            for i in range(20)
        ],
        "evaluation": {"items": items, "total_points": 90},
        "business_card": {},
    }
    out = run_checks(analysis, body, {"tech_rate": 90, "price_rate": 10})
    assert out["checks"]["points_sum_ok"] is True
    assert out["checks"]["struct"]["points_sum"] == 90


def test_reqs_sparse_triggers_retry_helper() -> None:
    from g2b.rfp_analyze import _reqs_sparse_vs_body

    body = " ".join(f"ASR-{i} " for i in range(1, 21)) + "| a | b |\n|---|---|\n| 1 | 2 |\n"
    sparse = [{"id": f"ASR-{i}", "name": f"ASR-{i}", "text": f"ASR-{i}"} for i in range(1, 4)]
    assert _reqs_sparse_vs_body(sparse, body) is True
    filled = [
        {"id": f"ASR-{i}", "name": f"기능 {i}", "text": f"설명 {i}"} for i in range(1, 16)
    ]
    assert _reqs_sparse_vs_body(filled, body) is False
