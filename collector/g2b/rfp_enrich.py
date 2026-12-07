"""Stage 2 A-layer enrichment: score_bar / grade sim, outline pages, market context."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .rfp_checks import GRADE_ROW_RE, GOLD

GRADE_LABELS = ("우수", "양호", "보통", "미흡")

# KOMERI (8×10 + 4×5): documented strategy scenarios → 86 / 84 / 83.
# Grades indexed 0=우수 … 3=미흡 on the 10-pt items; 5-pt items all 우수.
KOMERI_SCENARIOS = {
    "86": {"ten": [0, 0, 0, 0, 1, 1, 1, 2], "five": [0, 0, 0, 0]},  # 4우수+3양호+1보통
    "84": {"ten": [0, 0, 0, 0, 1, 1, 2, 2], "five": [0, 0, 0, 0]},
    "83": {"ten": [0, 0, 0, 1, 1, 1, 1, 2], "five": [0, 0, 0, 0]},
}

PAGE_LIMIT_RE = re.compile(
    r"(?:제안서|제출\s*서류).{0,40}?(?:총\s*)?(\d{1,3})\s*쪽|"
    r"(?:쪽수|페이지).{0,20}?(\d{1,3})\s*쪽|"
    r"(\d{1,3})\s*쪽\s*(?:이내|이하|이내\s*작성)",
    re.I,
)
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


def _scale_for(points: float, scales: list[dict[str, Any]]) -> list[float] | None:
    for s in scales:
        if abs(float(s["max_points"]) - float(points)) < 0.01:
            return list(s["grades"])
    # Fallback proportional 10/7/5/2 style
    if points <= 0:
        return None
    base = [10.0, 7.0, 5.0, 2.0]
    return [round(points * b / 10.0, 2) for b in base]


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


def simulate_scores(
    analysis: dict[str, Any],
    *,
    body: str = "",
) -> dict[str, Any]:
    """Uniform grade sims + KOMERI named scenarios when shape matches."""
    ev = analysis.get("evaluation") or {}
    items = list(ev.get("items") or [])
    scales = list(ev.get("grade_scale") or []) or extract_grade_scales(body)
    if not items:
        return {"scenarios": [], "grade_scale": scales}

    def total_for(grade_idx: int) -> float:
        s = 0.0
        for it in items:
            pts = float(it.get("points") or 0)
            sc = _scale_for(pts, scales)
            if not sc:
                s += pts
                continue
            s += float(sc[min(grade_idx, len(sc) - 1)])
        return round(s, 2)

    scenarios = [
        {"id": "all_우수", "label": "전 항목 우수", "score": total_for(0)},
        {"id": "all_양호", "label": "전 항목 양호", "score": total_for(1)},
        {"id": "all_보통", "label": "전 항목 보통", "score": total_for(2)},
        {"id": "all_미흡", "label": "전 항목 미흡", "score": total_for(3)},
    ]

    # Split 10-pt vs 5-pt for KOMERI-shaped tables
    tens = [i for i in items if abs(float(i.get("points") or 0) - 10) < 0.01]
    fives = [i for i in items if abs(float(i.get("points") or 0) - 5) < 0.01]
    bid = f"{analysis.get('bid_no')}-{analysis.get('bid_ord') or '000'}"
    if bid in GOLD and len(tens) == 8 and len(fives) == 4:
        for sid, pattern in KOMERI_SCENARIOS.items():
            score = 0.0
            for it, gi in zip(tens, pattern["ten"]):
                sc = _scale_for(10, scales) or [10, 7, 5, 2]
                score += float(sc[gi])
            for it, gi in zip(fives, pattern["five"]):
                sc = _scale_for(5, scales) or [5, 4, 3, 2]
                score += float(sc[gi])
            scenarios.append(
                {
                    "id": f"komeri_{sid}",
                    "label": f"KOMERI 시나리오 {sid}점",
                    "score": round(score, 2),
                    "target": int(sid),
                }
            )

    return {"scenarios": scenarios, "grade_scale": scales}


def extract_outline_constraints(body: str, src: str = "combined.md") -> dict[str, Any]:
    page_limit = None
    m = PAGE_LIMIT_RE.search(body or "")
    if m:
        for g in m.groups():
            if g:
                page_limit = int(g)
                break

    required_toc: list[str] = []
    sec = TOC_SECTION_RE.search(body or "")
    if sec:
        chunk = (body or "")[sec.start() : sec.start() + 2500]
        for line in TOC_LINE_RE.finditer(chunk):
            title = line.group(1).strip().rstrip(".")
            if 2 <= len(title) <= 40 and title not in required_toc:
                required_toc.append(title)
            if len(required_toc) >= 20:
                break

    # Proportional allocation hint from eval points when we have a limit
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
    # Round to 0.5 pages, fix drift on last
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
    # Similar ids: same-org pool sample from index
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
    # Check sum ≤ limit
    if outline.get("page_limit") and outline["page_allocation"]:
        s = sum(float(r["pages"]) for r in outline["page_allocation"])
        outline["allocation_sum"] = s
        outline["allocation_ok"] = s <= float(outline["page_limit"]) + 0.01
    analysis["outline_constraints"] = outline

    market = build_market_context(repo_root, notice)
    if market:
        analysis["market_context"] = market

    # Attach komeri gate into checks later via enrich_checks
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
