"""Code checks for RFP analysis (gold metrics + structured output + cite / API cross).

Gold pass requires table structure + req/prefix/eval/points — no sum/collapse fudges.
Status badges compare structured analysis to gold/body, not body alone.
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

# Letter prefix 2–4 + digits; require hyphen/underscore (or optional) then digits to cut ISO17025 noise.
REQ_ID_RE = re.compile(
    r"\b([A-Za-z]{2,4}\s*[-_]\s*\d{1,3}|[A-Za-z]{2,4}\s+\d{1,3})\b",
    re.I,
)
GRADE_ROW_RE = re.compile(
    r"(?:우수\s*양호\s*보통\s*)?미흡\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)",
)
PAREN_POINTS_RE = re.compile(r"\(\s*(\d{1,2})\s*\)")

LLM_BODY_BUDGET = 180_000


def norm_req_id(raw: str) -> str:
    m = re.match(r"([A-Za-z]{2,4})\s*[-_]?\s*(\d+)", raw.strip())
    if not m:
        return raw.upper().replace(" ", "")
    return f"{m.group(1).upper()}-{int(m.group(2))}"


def _req_content_blank(r: dict[str, Any]) -> bool:
    """True when name/text is empty or only repeats the requirement id."""
    rid = norm_req_id(str(r.get("id") or ""))
    if not rid:
        return True
    name = str(r.get("name") or "").strip()
    text = str(r.get("text") or "").strip()
    if not name or not text:
        return True
    if norm_req_id(name) == rid and len(name) <= len(rid) + 2:
        return True
    if norm_req_id(text) == rid and len(text) <= len(rid) + 2:
        return True
    # Exact equality ignoring case/spaces
    if name.replace(" ", "").upper() == rid.replace("-", "").replace("_", ""):
        return True
    if text.replace(" ", "").upper() == rid.replace("-", "").replace("_", ""):
        return True
    if name.upper() == rid or text.upper() == rid:
        return True
    return False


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
    table_pts = []
    for line in eval_section.splitlines():
        if "가격" in line and "평가" in line:
            continue
        if "정성평가" not in line and "정량평가" not in line:
            continue
        x = re.search(r"\|\s*(\d{1,2})\s*\|\s*$", line)
        if x:
            table_pts.append(int(x.group(1)))

    # Two-line tech/price bars (e.g. 기술능력평가 90 / 입찰가격평가 10 → 100).
    tech_price_pts: list[int] = []
    tech_m = re.search(r"기술(?:능력)?평가[^\n]{0,40}?(\d{2,3})", eval_section)
    price_m = re.search(r"(?:입찰)?가격(?:평가)?[^\n]{0,40}?(\d{1,3})", eval_section)
    if tech_m and price_m:
        tech_price_pts = [int(tech_m.group(1)), int(price_m.group(1))]
        if sum(tech_price_pts) not in (100, 90, 80):
            tech_price_pts = []

    points_source = "none"
    if grade_max:
        eval_points: list[float | int] = [int(x) if float(x) == int(x) else x for x in grade_max]
        points_source = "grade_row"
    elif table_pts:
        eval_points = table_pts
        points_source = "eval_table"
    elif tech_price_pts:
        eval_points = tech_price_pts
        points_source = "tech_price_lines"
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


def _merge_intervals(intervals: list[tuple[int, int]]) -> list[tuple[int, int]]:
    if not intervals:
        return []
    intervals = sorted(intervals)
    merged = [intervals[0]]
    for start, end in intervals[1:]:
        ps, pe = merged[-1]
        if start <= pe:
            merged[-1] = (ps, max(pe, end))
        else:
            merged.append((start, end))
    return merged


def pack_body_for_llm(body: str, budget: int = LLM_BODY_BUDGET) -> dict[str, Any]:
    """RFP head first, then merged 요구/평가 intervals. Never silent about truncation."""
    body = body or ""
    if len(body) <= budget:
        return {
            "text": body,
            "body_chars": len(body),
            "sent_chars": len(body),
            "truncated": False,
        }

    marker = "\n\n…[truncated]…\n\n"
    eval_intervals: list[tuple[int, int]] = []
    req_intervals: list[tuple[int, int]] = []
    for m in re.finditer(
        r"평가항목\s*및\s*배점|제안서\s*평가항목|배점한도|기술\s*능력\s*평가",
        body,
    ):
        eval_intervals.append((max(0, m.start() - 500), min(len(body), m.start() + 40_000)))
    for m in re.finditer(r"요구사항|총괄표|기능\s*요구", body):
        req_intervals.append((max(0, m.start() - 500), min(len(body), m.start() + 40_000)))
    eval_merged = _merge_intervals(eval_intervals)
    req_merged = _merge_intervals(req_intervals)

    primary_budget = min(max(int(budget * 0.55), budget - 70_000), budget - len(marker) - 8000)
    primary_budget = max(primary_budget, min(30_000, budget // 2))
    primary_end = min(primary_budget, len(body))
    primary = body[:primary_end]

    parts: list[str] = [primary]
    used = len(primary)

    def _append_intervals(intervals: list[tuple[int, int]]) -> None:
        nonlocal used
        for start, end in intervals:
            if end <= primary_end:
                continue
            chunk_start = max(start, primary_end)
            chunk = body[chunk_start:end]
            if len(chunk) < 200:
                continue
            room = budget - used - len(marker)
            if room < 2000:
                return
            take = chunk[:room]
            parts.append(take)
            used += len(take) + len(marker)

    def _uncovered(start: int, end: int, covered: list[tuple[int, int]]) -> list[tuple[int, int]]:
        pieces = [(start, end)]
        for cs, ce in covered:
            nxt: list[tuple[int, int]] = []
            for ps, pe in pieces:
                if ce <= ps or cs >= pe:
                    nxt.append((ps, pe))
                    continue
                if ps < cs:
                    nxt.append((ps, cs))
                if ce < pe:
                    nxt.append((ce, pe))
            pieces = [(a, b) for a, b in nxt if b - a >= 200]
        return pieces

    _append_intervals(eval_merged)
    req_only: list[tuple[int, int]] = []
    for start, end in req_merged:
        req_only.extend(_uncovered(max(start, primary_end), end, eval_merged))
    _append_intervals(_merge_intervals(req_only))

    leftover = budget - used
    if leftover > 4000 and primary_end < len(body):
        tail_start = max(primary_end, len(body) - leftover + len(marker))
        for start, end in _uncovered(tail_start, len(body), eval_merged):
            chunk = body[start:end]
            if len(chunk) > 500:
                parts.append(chunk[: leftover - len(marker)])
                break

    text = marker.join(parts)
    if len(text) > budget:
        text = text[:budget]

    return {
        "text": text,
        "body_chars": len(body),
        "sent_chars": len(text),
        "truncated": True,
    }


def notice_award_method(notice: dict[str, Any]) -> str | None:
    payload = notice.get("payload") or {}
    return notice.get("award_method") or payload.get("award_method") or None


def notice_joint_method(notice: dict[str, Any]) -> str | None:
    payload = notice.get("payload") or {}
    return notice.get("joint_method") or payload.get("joint_method") or None


def notice_tech_price(notice: dict[str, Any]) -> tuple[Any, Any]:
    payload = notice.get("payload") or {}
    tech = notice.get("tech_rate")
    if tech is None:
        tech = payload.get("tech_rate")
    price = notice.get("price_rate")
    if price is None:
        price = payload.get("price_rate")
    return tech, price


def run_checks(
    analysis: dict[str, Any],
    body: str,
    notice: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Populate analysis['checks']; badges reflect structured output, not body alone."""
    notice = notice or {}
    bid = analysis.get("bid_no") or ""
    ord_ = analysis.get("bid_ord") or "000"
    nid = f"{bid}-{ord_}"

    metrics = gold_metrics(body)
    reqs = list(analysis.get("requirements") or [])
    eval_items = list((analysis.get("evaluation") or {}).get("items") or [])
    struct_points = [float(i.get("points") or 0) for i in eval_items]
    struct_points_sum = int(sum(struct_points)) if struct_points else 0
    struct_req_n = len(reqs)
    struct_eval_n = len(eval_items)

    gold = GOLD.get(nid)
    table_ok = bool(metrics["has_table_structure"])
    body_gate = gold_gate(nid, metrics) if gold else None
    ev_total = (analysis.get("evaluation") or {}).get("total_points")
    try:
        declared_f = float(ev_total) if ev_total is not None else None
    except (TypeError, ValueError):
        declared_f = None

    # Structured output vs gold (or vs body metrics when no gold).
    if gold:
        struct_req_ok = struct_req_n == gold["requirements"]
        struct_points_ok = struct_points_sum == gold["points_sum"] and struct_eval_n == gold["eval_items"]
        if gold.get("point_hits") and struct_eval_n == len(gold["point_hits"]):
            struct_points_ok = struct_points_ok and [
                float(x) for x in struct_points
            ] == [float(x) for x in gold["point_hits"]]
        requirement_count_ok = struct_req_ok
        points_sum_ok = struct_points_ok
        if body_gate:
            table_ok = body_gate["table_ok"]
    else:
        # Non-gold: compare structured items to model total_points / tech ratio — not body paren regex.
        if metrics["req_count"] > 0:
            requirement_count_ok = struct_req_n == metrics["req_count"]
        else:
            requirement_count_ok = struct_req_n > 0
        if declared_f is not None and declared_f > 0 and struct_eval_n > 0:
            points_sum_ok = abs(struct_points_sum - declared_f) < 0.51
        else:
            points_sum_ok = struct_eval_n > 0 and struct_points_sum > 0
        tech, price = notice_tech_price(notice)
        if points_sum_ok and tech is not None and struct_points_sum > 0:
            try:
                # Soft check: tech share of bar should be near notice tech_rate when both look like percents/points.
                t = float(tech)
                if t > 0 and t <= 100 and struct_points_sum <= 100:
                    ratio_ok = abs(struct_points_sum - t) < 0.51 or abs(struct_points_sum - (t + float(price or 0))) < 0.51
                    if not ratio_ok and price is not None:
                        # Keep points_sum_ok on item↔total; record cross separately below.
                        pass
            except (TypeError, ValueError):
                pass
        struct_req_ok = requirement_count_ok
        struct_points_ok = points_sum_ok

    # Requirement ID set vs body (gold + when body has IDs).
    struct_ids = {norm_req_id(str(r.get("id"))) for r in reqs if r.get("id")}
    body_ids = set(metrics.get("req_ids") or set())
    id_overlap = sorted(struct_ids & body_ids)
    id_missing = sorted(body_ids - struct_ids)[:40]
    id_extra = sorted(struct_ids - body_ids)[:40]
    if gold:
        req_id_ok = struct_req_n == gold["requirements"]
    elif body_ids and struct_ids:
        # Majority of body IDs must appear in structured output.
        req_id_ok = len(id_overlap) >= max(1, int(0.7 * len(body_ids)))
        if not req_id_ok:
            requirement_count_ok = False
            struct_req_ok = False
    else:
        req_id_ok = requirement_count_ok

    # Content quality: name/text must not be empty or only the id.
    content_missing = [
        norm_req_id(str(r.get("id") or "")) or f"idx{i}"
        for i, r in enumerate(reqs)
        if _req_content_blank(r)
    ]
    requirement_content_ok = len(content_missing) == 0 if reqs else False
    if not requirement_content_ok:
        requirement_count_ok = False
        struct_req_ok = False

    cite_found = []
    for i, r in enumerate(reqs[:200]):
        cite = r.get("cite") or {}
        ok = quote_in_body(cite.get("quote") or r.get("id"), body)
        cite_found.append({"path": f"requirements[{i}].cite", "ok": ok, "id": r.get("id")})
    for i, e in enumerate(eval_items[:50]):
        cite = e.get("cite") or {}
        q = cite.get("quote") or e.get("criteria_quote") or e.get("name")
        cite_found.append({"path": f"evaluation.items[{i}].cite", "ok": quote_in_body(q, body)})

    cite_fail = sum(1 for c in cite_found if not c["ok"])
    cite_fail_paths = [c["path"] for c in cite_found if not c["ok"]][:30]
    # Stricter than half-ok: allow at most 25% missing cites.
    cite_ok = True if not cite_found else (cite_fail / max(len(cite_found), 1)) <= 0.25

    api_cross = []

    def _norm_cross(s: str) -> str:
        t = re.sub(r"[\s\-_/·.,]+", "", str(s).strip().lower())
        # Collapse common contract-method phrasing noise
        t = t.replace("낙찰자결정", "").replace("낙찰자선정", "")
        return t

    def cross(field: str, extracted: Any, api: Any) -> None:
        if extracted in (None, "") and api in (None, ""):
            return
        ok = True
        if extracted not in (None, "") and api not in (None, ""):
            a = str(extracted).strip()
            b = str(api).strip()
            ok = a[:40] in b or b[:40] in a or _norm_cross(a) in _norm_cross(b) or _norm_cross(b) in _norm_cross(a)
        api_cross.append(
            {"field": field, "extracted": str(extracted or ""), "api": str(api or ""), "ok": ok}
        )

    cross("close_at", analysis.get("close_at"), notice.get("close_at"))
    cross("award_method", analysis.get("award_method"), notice_award_method(notice))
    budget = (analysis.get("business_card") or {}).get("budget_eok")
    cross("budget_eok", budget, notice.get("budget_eok"))
    joint = (analysis.get("business_card") or {}).get("consortium") or analysis.get("consortium_rule")
    cross("joint_method", joint, notice_joint_method(notice))
    card_cm = (analysis.get("business_card") or {}).get("contract_method")
    cross("contract_method", card_cm, notice.get("contract_method"))

    trunc = (analysis.get("model") or {}).get("truncation") or {}
    truncated = bool(trunc.get("truncated"))

    incomplete = (
        struct_req_n == 0
        or struct_eval_n == 0
        or requirement_count_ok is False
        or points_sum_ok is False
        or not table_ok
        or not cite_ok
        or not requirement_content_ok
    )
    if gold and body_gate and not body_gate["pass"]:
        incomplete = True

    checks = {
        "api_cross": api_cross,
        "points_sum_ok": points_sum_ok,
        "requirement_count_ok": requirement_count_ok,
        "requirement_content_ok": requirement_content_ok,
        "requirement_content_missing": content_missing[:40],
        "req_id_ok": req_id_ok,
        "req_id_missing": id_missing,
        "req_id_extra": id_extra,
        "table_structure_ok": table_ok,
        "cite_found": cite_found,
        "cite_fail_paths": cite_fail_paths,
        "cite_ok": cite_ok,
        "incomplete_extraction": incomplete,
        "truncated": truncated,
        "struct": {
            "req_count": struct_req_n,
            "eval_count": struct_eval_n,
            "points_sum": struct_points_sum,
            "req_ok": struct_req_ok,
            "points_ok": struct_points_ok,
            "declared_total_points": declared_f if not gold else gold.get("points_sum"),
        },
        "body_metrics": {
            "req_count": metrics["req_count"],
            "points_sum_est": metrics["points_sum_est"],
            "eval_item_est": metrics["eval_item_est"],
            "has_table_structure": metrics["has_table_structure"],
            "points_source": metrics.get("points_source"),
        },
        "body_gate_pass": body_gate["pass"] if body_gate else None,
    }
    if trunc:
        checks["llm_pack"] = {
            "body_chars": trunc.get("body_chars"),
            "sent_chars": trunc.get("sent_chars"),
            "truncated": truncated,
        }
    analysis["checks"] = checks

    status = "incomplete" if incomplete else "ok"
    return {"status": status, "checks": checks, "metrics": metrics}
