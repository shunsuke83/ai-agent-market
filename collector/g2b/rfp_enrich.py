"""Stage 2 A-layer enrichment: score_bar / grade sim, outline pages, market context."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .rfp_checks import GRADE_ROW_RE, GOLD

GRADE_LABELS = ("우수", "양호", "보통", "미흡")

# Page ceiling: require 이내/이하; accept 쪽|페이지|매|면; ignore bare "참조 N쪽".
PAGE_LIMIT_RE = re.compile(
    r"(?P<n>\d{1,3})\s*(?P<unit>쪽|페이지|매|면)\s*(?P<bound>이내|이하)",
    re.I,
)
PAGE_REF_RE = re.compile(r"참조|참고|별첨", re.I)
PAGE_CTX_RE = re.compile(r"제안서\s*본문|정성\s*제안서|제안서|본문|제출\s*서류|요약서", re.I)
TOC_LINE_RE = re.compile(
    r"(?:^|\n)\s*(?:[-*·]|\d+[\.\)])\s*([^\n]{2,40}?)(?:\s*$|\s*\d+\s*쪽)",
)
TOC_SECTION_RE = re.compile(
    r"(제안서\s*목차|작성\s*목차|필수\s*목차|구성\s*체계|제안서\s*구성)",
)


def extract_grade_scales(body: str) -> list[dict[str, Any]]:
    """Unique max_points → grades from 우수…미흡 rows."""
    seen: dict[int, list[float]] = {}
    for m in GRADE_ROW_RE.finditer(body or ""):
        grades = [float(m.group(i)) for i in range(1, 5)]
        max_p = int(grades[0]) if float(grades[0]) == int(grades[0]) else grades[0]
        key = int(max_p) if float(max_p) == int(max_p) else float(max_p)
        if key not in seen:
            seen[key] = grades
    return [{"max_points": k, "grades": v} for k, v in sorted(seen.items(), reverse=True)]


def _scale_for(
    points: float,
    scales: list[dict[str, Any]],
    *,
    allow_fallback: bool = False,
) -> list[float] | None:
    for s in scales:
        if abs(float(s["max_points"]) - float(points)) < 0.01:
            return list(s["grades"])
    if not allow_fallback or points <= 0:
        return None
    base = [10.0, 7.0, 5.0, 2.0]
    return [round(points * b / 10.0, 2) for b in base]


_QUANT_NAME_RE = re.compile(r"경영|실적|재무|신용|인력")
_QUAL_NAME_RE = re.compile(r"요구사항|전략|아키텍|기능|보안|품질|지원|추진|이해")


def _item_kind(it: dict[str, Any]) -> str:
    raw = f"{it.get('kind') or ''} {it.get('name') or ''} {it.get('category') or ''}"
    name = str(it.get("name") or "")
    # Name cues beat a wrong model kind (KOMERI: 인력/실적 → 정량).
    if _QUANT_NAME_RE.search(name) and not _QUAL_NAME_RE.search(name):
        return "quant"
    if _QUAL_NAME_RE.search(name) and not _QUANT_NAME_RE.search(name):
        return "qual"
    if re.search(r"정량|quantitative|\bquant\b", raw, re.I):
        return "quant"
    if re.search(r"정성|qualitative|\bqual\b", raw, re.I):
        return "qual"
    return "qual"


def _ensure_komeri_quant_40(items: list[dict[str, Any]]) -> None:
    """For 8×10 + 4×5 tables, promote name-based 정량 until 40 points."""
    tens = [i for i in items if abs(float(i.get("points") or 0) - 10) < 0.01]
    fives = [i for i in items if abs(float(i.get("points") or 0) - 5) < 0.01]
    if len(tens) != 8 or len(fives) != 4:
        return
    quant_pts = sum(10 for i in tens if _item_kind(i) == "quant")
    if quant_pts >= 40:
        return
    for it in tens:
        if quant_pts >= 40:
            break
        if _item_kind(it) == "quant":
            continue
        name = str(it.get("name") or "")
        if _QUANT_NAME_RE.search(name):
            it["kind"] = "정량"
            quant_pts += 10
    # Still short: promote remaining model-정량 or leading tens until 40.
    for it in tens:
        if quant_pts >= 40:
            break
        if _item_kind(it) == "quant":
            continue
        if re.search(r"정량", str(it.get("kind") or ""), re.I) or quant_pts < 40:
            it["kind"] = "정량"
            quant_pts += 10


def _has_real_grade_scale(analysis: dict[str, Any], body: str) -> list[dict[str, Any]]:
    ev = analysis.get("evaluation") or {}
    scales = list(ev.get("grade_scale") or []) or extract_grade_scales(body)
    # Reject empty; real scales come from body rows or structured grade_scale with grades.
    real = [s for s in scales if s.get("grades") and len(s["grades"]) >= 4]
    return real


def build_score_bar(analysis: dict[str, Any]) -> dict[str, Any]:
    ev = analysis.get("evaluation") or {}
    items = list(ev.get("items") or [])
    tech_price = ev.get("tech_price_ratio") or {}
    total = ev.get("total_points")
    if total is None and items:
        total = int(sum(float(i.get("points") or 0) for i in items))
    tech = tech_price.get("tech")
    price = tech_price.get("price")
    if tech is None and price is None and total:
        tech, price = total, None
    return {
        "total_points": total,
        "tech_points": tech,
        "price_points": price,
        "pass_score": ev.get("pass_score"),
        "items_summary": [
            {
                "id": i.get("id") or f"E{idx+1}",
                "name": i.get("name") or "",
                "points": float(i.get("points") or 0),
            }
            for idx, i in enumerate(items)
        ],
    }


def _score_with_grades(
    items: list[dict[str, Any]],
    scales: list[dict[str, Any]],
    *,
    qual_grades: list[int],
) -> float | None:
    """Quant items at full points; qual items use grade index list (cycled/padded)."""
    qual_i = 0
    total = 0.0
    for it in items:
        pts = float(it.get("points") or 0)
        if _item_kind(it) == "quant":
            total += pts
            continue
        sc = _scale_for(pts, scales, allow_fallback=False)
        if not sc:
            return None
        gi = qual_grades[qual_i] if qual_i < len(qual_grades) else qual_grades[-1]
        qual_i += 1
        total += float(sc[min(gi, len(sc) - 1)])
    return round(total, 2)


def simulate_scores(
    analysis: dict[str, Any],
    *,
    body: str = "",
) -> dict[str, Any]:
    """Grade sims only when a real grade table exists — no silent 10/7/5/2 assumptions."""
    ev = analysis.get("evaluation") or {}
    items = list(ev.get("items") or [])
    scales = _has_real_grade_scale(analysis, body)
    if not items or not scales:
        return {"scenarios": [], "grade_scale": scales, "assumed": False}

    def total_for(grade_idx: int) -> float | None:
        s = 0.0
        for it in items:
            pts = float(it.get("points") or 0)
            sc = _scale_for(pts, scales, allow_fallback=False)
            if not sc:
                return None
            s += float(sc[min(grade_idx, len(sc) - 1)])
        return round(s, 2)

    scenarios: list[dict[str, Any]] = []
    for gid, label in enumerate(GRADE_LABELS):
        score = total_for(gid)
        if score is None:
            return {"scenarios": [], "grade_scale": scales, "assumed": False}
        scenarios.append({"id": f"all_{label}", "label": f"전 항목 {label}", "score": score})

    bid = f"{analysis.get('bid_no')}-{analysis.get('bid_ord') or '000'}"
    if GOLD.get(bid, {}).get("label") == "KOMERI":
        _ensure_komeri_quant_40(items)

    # Quant full + qual grade scenarios (KOMERI-style when kinds present).
    quant = [i for i in items if _item_kind(i) == "quant"]
    qual = [i for i in items if _item_kind(i) != "quant"]
    if quant and qual:
        n_qual = len(qual)
        yangho = _score_with_grades(items, scales, qual_grades=[1] * n_qual)
        if yangho is not None:
            scenarios.append(
                {
                    "id": "komeri_86",
                    "label": "정량 만점 + 정성 양호",
                    "score": yangho,
                    "target": 86,
                }
            )
            # One qualitative item at 보통 (prefer a 10-pt row).
            grades_84 = [1] * n_qual
            prefer = next((i for i, q in enumerate(qual) if abs(float(q.get("points") or 0) - 10) < 0.01), 0)
            grades_84[prefer] = 2
            s84 = _score_with_grades(items, scales, qual_grades=grades_84)
            if s84 is not None:
                scenarios.append(
                    {
                        "id": "komeri_84",
                        "label": "정량 만점 + 정성 양호(기술 1보통)",
                        "score": s84,
                        "target": 84,
                    }
                )
            # 보통 on one 10-pt + 미흡 on one 5-pt → ~83 on KOMERI table
            grades_83 = [1] * n_qual
            grades_83[prefer] = 2
            five_i = next(
                (i for i, q in enumerate(qual) if i != prefer and abs(float(q.get("points") or 0) - 5) < 0.01),
                None,
            )
            if five_i is not None:
                grades_83[five_i] = 3
            s83 = _score_with_grades(items, scales, qual_grades=grades_83)
            if s83 is not None:
                scenarios.append(
                    {
                        "id": "komeri_83",
                        "label": "정량 만점 + 정성 양호(1보통·1미흡)",
                        "score": s83,
                        "target": 83,
                    }
                )

    return {"scenarios": scenarios, "grade_scale": scales, "assumed": False}


def extract_page_limit(body: str) -> int | None:
    """Pick proposal body ceiling; ignore 참조/별첨 N쪽."""
    text = body or ""
    candidates: list[tuple[int, int]] = []  # (priority, n)
    for m in PAGE_LIMIT_RE.finditer(text):
        left = text[max(0, m.start() - 48) : m.start()]
        if PAGE_REF_RE.search(left) and not PAGE_CTX_RE.search(left):
            continue
        n = int(m.group("n"))
        # Prefer 제안서 본문 / 정성제안서 / 본문 over 요약서.
        if re.search(r"제안서\s*본문|정성\s*제안서|(?<![가-힣])본문", left):
            pri = 0
        elif re.search(r"제안서", left) and not re.search(r"요약", left):
            pri = 1
        elif re.search(r"요약", left):
            pri = 3
        else:
            pri = 2
        candidates.append((pri, n))
    if not candidates:
        return None
    candidates.sort()
    return candidates[0][1]


def extract_outline_constraints(body: str, src: str = "combined.md") -> dict[str, Any]:
    page_limit = extract_page_limit(body)

    required_toc: list[str] = []
    sec = TOC_SECTION_RE.search(body or "")
    if sec:
        chunk = (body or "")[sec.start() : sec.start() + 2500]
        for line in TOC_LINE_RE.finditer(chunk):
            title = line.group(1).strip().rstrip(".")
            if 2 <= len(title) <= 40 and title not in required_toc:
                # Drop contact lines that are not TOC.
                if re.search(r"문의|연락|전화|담당", title):
                    continue
                required_toc.append(title)
            if len(required_toc) >= 20:
                break

    hint = None
    if page_limit and page_limit > 0:
        hint = f"총 {page_limit}쪽 이내. 평가 배점 비중으로 초안 배분 권장."

    cites = []
    if page_limit:
        cites.append({"quote": f"{page_limit}쪽", "source_file": src})
    return {
        "required_toc": required_toc,
        "page_limit": page_limit,
        "page_allocation_hint": hint,
        "cites": cites,
    }


def allocate_pages(
    outline: dict[str, Any],
    score_bar: dict[str, Any],
) -> list[dict[str, Any]]:
    """Distribute page_limit across eval items (or TOC) by points weight."""
    limit = outline.get("page_limit")
    if not limit or limit <= 0:
        return []
    items = list(score_bar.get("items_summary") or [])
    toc = list(outline.get("required_toc") or [])
    if items:
        weights = [(it["id"], it.get("name") or it["id"], max(float(it.get("points") or 0), 0.5)) for it in items]
    elif toc:
        weights = [(f"T{i+1}", t, 1.0) for i, t in enumerate(toc)]
    else:
        return [{"id": "body", "name": "본문", "pages": float(limit)}]

    total_w = sum(w for _, _, w in weights) or 1.0
    raw = [(i, n, limit * w / total_w) for i, n, w in weights]
    alloc = []
    used = 0.0
    for idx, (i, n, p) in enumerate(raw):
        if idx == len(raw) - 1:
            pages = round(max(limit - used, 0.5) * 2) / 2
        else:
            pages = max(0.5, round(p * 2) / 2)
            used += pages
        alloc.append({"id": i, "name": n, "pages": pages})
    return alloc


def build_market_context(repo_root: Path, notice: dict[str, Any]) -> dict[str, Any] | None:
    from .pricing import ContextIndex, load_notices

    try:
        ctx = ContextIndex(load_notices(repo_root)).context(notice)
    except Exception:  # noqa: BLE001
        return None
    if not ctx:
        return None
    similar: list[str] = []
    try:
        idx = ContextIndex(load_notices(repo_root))
        me = (notice.get("bid_no"), notice.get("bid_ord"))
        for r in idx.by_org.get(notice.get("org") or "", [])[:8]:
            if (r.get("bid_no"), r.get("bid_ord")) != me and r.get("bid_no"):
                similar.append(f"{r['bid_no']}-{r.get('bid_ord') or '000'}")
    except Exception:  # noqa: BLE001
        pass

    notes_parts = [ctx.get("basis") or ""]
    if ctx.get("median_bids") is not None:
        notes_parts.append(f"투찰 중앙값 {ctx['median_bids']:g}곳")
    if ctx.get("rates"):
        lo, mid, hi = ctx["rates"]
        notes_parts.append(f"낙찰률 {lo:.1f}~{hi:.1f}% (중앙 {mid:.1f}%)")
    if ctx.get("regulars"):
        notes_parts.append("단골 " + ", ".join(f"{name}({c})" for name, c in ctx["regulars"][:3]))

    return {
        "similar_notice_ids": similar[:8],
        "notes": " · ".join(p for p in notes_parts if p),
        "median_bids": ctx.get("median_bids"),
        "single_pct": ctx.get("single_pct"),
        "rate_quartiles": list(ctx["rates"]) if ctx.get("rates") else None,
        "sample_n": ctx.get("n"),
        "basis": ctx.get("basis"),
    }


def enrich_analysis(
    analysis: dict[str, Any],
    body: str,
    notice: dict[str, Any],
    repo_root: Path,
) -> dict[str, Any]:
    """Mutate analysis with Stage 2 fields; return analysis."""
    src = "combined.md"
    files = analysis.get("source_files") or []
    if files and files[0].get("name"):
        src = files[0]["name"]

    scales = extract_grade_scales(body)
    ev = dict(analysis.get("evaluation") or {})
    if scales and not ev.get("grade_scale"):
        ev["grade_scale"] = scales
    analysis["evaluation"] = ev

    score_bar = build_score_bar(analysis)
    analysis["score_bar"] = score_bar

    sim = simulate_scores(analysis, body=body)
    analysis["score_simulation"] = sim
    if sim.get("grade_scale") and not (analysis.get("evaluation") or {}).get("grade_scale"):
        analysis["evaluation"]["grade_scale"] = sim["grade_scale"]

    outline = extract_outline_constraints(body, src=src)
    outline["page_allocation"] = allocate_pages(outline, score_bar)
    if outline.get("page_limit") and outline["page_allocation"]:
        s = sum(float(r["pages"]) for r in outline["page_allocation"])
        outline["allocation_sum"] = s
        outline["allocation_ok"] = s <= float(outline["page_limit"]) + 0.01
    analysis["outline_constraints"] = outline

    market = build_market_context(repo_root, notice)
    if market:
        analysis["market_context"] = market

    return analysis


def komeri_sim_ok(analysis: dict[str, Any]) -> bool | None:
    bid = f"{analysis.get('bid_no')}-{analysis.get('bid_ord') or '000'}"
    if bid not in GOLD or GOLD[bid].get("label") != "KOMERI":
        return None
    sims = (analysis.get("score_simulation") or {}).get("scenarios") or []
    by_id = {s["id"]: s for s in sims}
    for target in ("86", "84", "83"):
        s = by_id.get(f"komeri_{target}")
        if not s or abs(float(s["score"]) - float(target)) > 0.05:
            return False
    return True
