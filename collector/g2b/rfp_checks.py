"""Code checks for RFP analysis (gold metrics + cite / API cross).

Gold pass requires table structure + req/prefix/eval/points — no sum/collapse fudges.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

# Gold from example strategy pages (HWP path: syhwp).
GOLD = {
    "R26BK01864570-000": {
        "label": "KOMERI",
        "requirements": 17,
        "eval_items": 12,
        "points_sum": 100,
        "prefixes": {"ASR": 7, "RCR": 2, "QCR": 3, "PMR": 4, "PSR": 1},
        "point_hits": [10, 10, 10, 10, 10, 10, 10, 10, 5, 5, 5, 5],
    },
    "R26BK01849452-000": {
        "label": "DSU-AX",
        "requirements": 88,
        "eval_items": 9,
        "points_sum": 90,
        "prefixes": {
            "SFR": 31,
            "SER": 11,
            "DAR": 10,
            "PSR": 9,
            "TER": 8,
            "PMR": 6,
            "SIR": 5,
            "QUR": 5,
            "ECR": 3,
        },
        "point_hits": [5, 5, 30, 15, 5, 10, 10, 5, 5],
    },
}

# PDF-only RFP bodies (kordoc path). No shared ID gold — structure + size gates.
PDF_STRUCTURE_GOLD = {
    "R26BK01839998-000": {
        "label": "KEPCO-KDN",
        "rfp_name_re": r"제안요청서",
        "suffix": ".pdf",
        "min_chars": 30_000,
        "min_md_tables": 5,
    },
    "R26BK01817766-000": {
        "label": "K-Health",
        "rfp_name_re": r"제안요청서",
        "suffix": ".pdf",
        "min_chars": 20_000,
        "min_md_tables": 3,
    },
}

REQ_ID_RE = re.compile(
    r"\b((?:ASR|RCR|QCR|PMR|PSR|SFR|SER|DAR|TER|SIR|QUR|ECR)\s*[-_]?\s*\d{1,3})\b",
    re.I,
)
GRADE_ROW_RE = re.compile(
    r"(?:우수\s*양호\s*보통\s*)?미흡\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)",
)
PAREN_POINTS_RE = re.compile(r"\(\s*(\d{1,2})\s*\)")


def norm_req_id(raw: str) -> str:
    m = re.match(r"([A-Za-z]+)\s*[-_]?\s*(\d+)", raw.strip())
    if not m:
        return raw.upper().replace(" ", "")
    return f"{m.group(1).upper()}-{int(m.group(2))}"


def md_table_blocks(text: str) -> int:
    """Count markdown tables that have header + separator + ≥1 data row."""
    lines = (text or "").splitlines()
    n = 0
    i = 0
    while i < len(lines) - 2:
        a, b, c = lines[i], lines[i + 1], lines[i + 2]
        if (
            re.match(r"^\s*\|.+\|\s*$", a)
            and re.match(r"^\s*\|?\s*:?-{3,}", b)
            and re.match(r"^\s*\|.+\|\s*$", c)
            and not re.match(r"^\s*\|?\s*:?-{3,}", c)
        ):
            n += 1
            i += 3
            while i < len(lines) and re.match(r"^\s*\|.+\|\s*$", lines[i]):
                i += 1
            continue
        i += 1
    return n


def table_signals(text: str) -> dict[str, Any]:
    pipes = len(re.findall(r"(?m)^\s*\|.+\|\s*$", text or ""))
    html_tr = len(re.findall(r"<tr[\s>]", text or "", flags=re.I))
    md_blocks = md_table_blocks(text or "")
    eval_hits = len(re.findall(r"평가\s*항목|배점|기술평가|정량평가", text or ""))
    req_hits = len(re.findall(r"요구사항|과업\s*내용|기능\s*요구|총괄표", text or ""))
    return {
        "chars": len(text or ""),
        "pipe_rows": pipes,
        "html_tr": html_tr,
        "md_tables": md_blocks,
        "eval_kw": eval_hits,
        "req_kw": req_hits,
        "has_table_structure": md_blocks >= 1 or html_tr >= 3,
    }


def gold_metrics(text: str) -> dict[str, Any]:
    """Extract req IDs + eval points from body. No sum/collapse fudges."""
    ids = sorted({norm_req_id(m.group(1)) for m in REQ_ID_RE.finditer(text or "")})
    prefixes: Counter[str] = Counter()
    for rid in ids:
        prefixes[rid.split("-", 1)[0]] += 1

    body = text or ""
    m = re.search(
        r"평가항목\s*및\s*배점|제안서\s*평가항목|배점한도|기술\s*능력\s*평가|"
        r"\|\s*구분\s*\|.*\|\s*배점\s*\|",
        body,
    )
    eval_section = body[m.start() : m.start() + 12000] if m else body

    grade_max = [float(x.group(1)) for x in GRADE_ROW_RE.finditer(eval_section)]
    # DSU-style pipe rows: skip 가격 평가 rows by label (not by sum==100 hack).
    table_pts = []
    for line in eval_section.splitlines():
        if "가격" in line and "평가" in line:
            continue
        if "정성평가" not in line and "정량평가" not in line:
            continue
        x = re.search(r"\|\s*(\d{1,2})\s*\|\s*$", line)
        if x:
            table_pts.append(int(x.group(1)))

    points_source = "none"
    if grade_max:
        eval_points: list[float | int] = [int(x) if float(x) == int(x) else x for x in grade_max]
        points_source = "grade_row"
    elif table_pts:
        eval_points = table_pts
        points_source = "eval_table"
    else:
        eval_points = [int(x.group(1)) for x in PAREN_POINTS_RE.finditer(eval_section)]
        if any(p <= 15 for p in eval_points):
            eval_points = [p for p in eval_points if p <= 15]
        points_source = "paren" if eval_points else "none"

    points_sum = int(sum(float(p) for p in eval_points)) if eval_points else 0
    signals = table_signals(body)

    return {
        "req_ids": ids,
        "req_count": len(ids),
        "prefixes": dict(prefixes),
        "eval_item_est": len(eval_points),
        "points_sum_est": points_sum,
        "point_hits": eval_points,
        "points_source": points_source,
        "has_table_structure": signals["has_table_structure"],
        "md_tables": signals["md_tables"],
        "html_tr": signals["html_tr"],
        "table": signals,
    }


def gold_gate(nid: str, metrics: dict[str, Any]) -> dict[str, Any]:
    gold = GOLD[nid]
    pref_ok = True
    pref_detail = []
    for p, n in gold["prefixes"].items():
        got = metrics["prefixes"].get(p, 0)
        pref_detail.append(f"{p}:{got}/{n}")
        if got != n:
            pref_ok = False
    req_ok = metrics["req_count"] == gold["requirements"]
    sum_ok = metrics["points_sum_est"] == gold["points_sum"]
    eval_ok = metrics["eval_item_est"] == gold["eval_items"]
    hits = list(metrics.get("point_hits") or [])
    expected_hits = list(gold.get("point_hits") or [])
    hits_ok = [float(x) for x in hits] == [float(x) for x in expected_hits] if expected_hits else True
    table_ok = bool(metrics.get("has_table_structure"))
    # All structural gates — ID count alone is not enough.
    passed = req_ok and sum_ok and pref_ok and eval_ok and hits_ok and table_ok
    return {
        "nid": nid,
        "label": gold["label"],
        "req_ok": req_ok,
        "points_ok": sum_ok,
        "prefix_ok": pref_ok,
        "eval_ok": eval_ok,
        "hits_ok": hits_ok,
        "table_ok": table_ok,
        "prefix_detail": pref_detail,
        "pass": passed,
        "expected": gold,
        "got": {
            "requirements": metrics["req_count"],
            "points_sum": metrics["points_sum_est"],
            "eval_items": metrics["eval_item_est"],
            "point_hits": hits,
            "has_table_structure": table_ok,
            "points_source": metrics.get("points_source"),
        },
    }


def pdf_structure_gate(nid: str, metrics: dict[str, Any], *, extractor: str | None = None) -> dict[str, Any]:
    gold = PDF_STRUCTURE_GOLD[nid]
    chars = int(metrics.get("table", {}).get("chars") or metrics.get("chars") or 0)
    md_tables = int(metrics.get("md_tables") or 0)
    table_ok = bool(metrics.get("has_table_structure"))
    chars_ok = chars >= gold["min_chars"]
    tables_ok = md_tables >= gold["min_md_tables"] or int(metrics.get("html_tr") or 0) >= 10
    ext = (extractor or "").lower()
    extractor_ok = "kordoc" in ext if extractor else True
    passed = table_ok and chars_ok and tables_ok and extractor_ok
    return {
        "nid": nid,
        "label": gold["label"],
        "table_ok": table_ok,
        "chars_ok": chars_ok,
        "tables_ok": tables_ok,
        "extractor_ok": extractor_ok,
        "pass": passed,
        "got": {
            "chars": chars,
            "md_tables": md_tables,
            "html_tr": metrics.get("html_tr"),
            "extractor": extractor,
        },
        "expected": gold,
    }


def quote_in_body(quote: str | None, body: str) -> bool:
    if not quote:
        return False
    q = re.sub(r"\s+", "", quote.strip())
    b = re.sub(r"\s+", "", body or "")
    if len(q) < 2:
        return False
    return q in b


def run_checks(
    analysis: dict[str, Any],
    body: str,
    notice: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Populate analysis['checks'] and return status hint."""
    notice = notice or {}
    bid = analysis.get("bid_no") or ""
    ord_ = analysis.get("bid_ord") or "000"
    nid = f"{bid}-{ord_}"

    metrics = gold_metrics(body)
    reqs = list(analysis.get("requirements") or [])
    eval_items = list((analysis.get("evaluation") or {}).get("items") or [])
    points = [float(i.get("points") or 0) for i in eval_items]
    points_sum = int(sum(points)) if points else 0

    gold = GOLD.get(nid)
    points_sum_ok = None
    requirement_count_ok = None
    table_ok = metrics["has_table_structure"]
    if gold:
        gate = gold_gate(nid, metrics)
        points_sum_ok = gate["points_ok"] and gate["hits_ok"] and gate["eval_ok"]
        requirement_count_ok = gate["req_ok"] and gate["prefix_ok"]
        table_ok = gate["table_ok"]

    cite_found = []
    for i, r in enumerate(reqs[:200]):
        cite = r.get("cite") or {}
        ok = quote_in_body(cite.get("quote") or r.get("id"), body)
        cite_found.append({"path": f"requirements[{i}].cite", "ok": ok})
    for i, e in enumerate(eval_items[:50]):
        cite = e.get("cite") or {}
        q = cite.get("quote") or e.get("criteria_quote") or e.get("name")
        cite_found.append({"path": f"evaluation.items[{i}].cite", "ok": quote_in_body(q, body)})

    api_cross = []
    payload = notice.get("payload") or {}

    def cross(field: str, extracted: Any, api: Any) -> None:
        if extracted in (None, "") and api in (None, ""):
            return
        ok = True
        if extracted not in (None, "") and api not in (None, ""):
            ok = str(extracted).strip()[:40] in str(api) or str(api).strip()[:40] in str(extracted)
        api_cross.append(
            {"field": field, "extracted": str(extracted or ""), "api": str(api or ""), "ok": ok}
        )

    cross("close_at", analysis.get("close_at"), notice.get("close_at"))
    cross("award_method", analysis.get("award_method"), payload.get("award_method") or notice.get("contract_method"))
    budget = (analysis.get("business_card") or {}).get("budget_eok")
    cross("budget_eok", budget, notice.get("budget_eok"))

    incomplete = (not reqs and metrics["req_count"] == 0) or (not eval_items and metrics["eval_item_est"] == 0)
    if gold and (requirement_count_ok is False or points_sum_ok is False or not table_ok):
        incomplete = True

    checks = {
        "api_cross": api_cross,
        "points_sum_ok": points_sum_ok,
        "requirement_count_ok": requirement_count_ok,
        "table_structure_ok": table_ok,
        "cite_found": cite_found,
        "incomplete_extraction": incomplete,
        "body_metrics": {
            "req_count": metrics["req_count"],
            "points_sum_est": metrics["points_sum_est"],
            "eval_item_est": metrics["eval_item_est"],
            "has_table_structure": metrics["has_table_structure"],
            "points_source": metrics.get("points_source"),
        },
    }
    analysis["checks"] = checks

    if incomplete or (gold and not (points_sum_ok and requirement_count_ok and table_ok)):
        status = "incomplete"
    else:
        status = "ok"
    return {"status": status, "checks": checks, "metrics": metrics}
