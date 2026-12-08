"""Stage 3 B-layer: company strategy from COMPANY_PROFILE (never sent to Gemini)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from .gonogo import load_profile
from .gonogo_policy import score_policy
from .render import KST
from .rfp import load_summaries


def _gate_rows(gates: list[Any] | None) -> list[dict[str, str]]:
    out = []
    for g in gates or []:
        if not isinstance(g, (list, tuple)) or len(g) < 3:
            continue
        label, status, detail = g[0], g[1], g[2]
        out.append({"label": str(label), "status": str(status), "detail": str(detail)[:160]})
    return out


def _focus_from_analysis(analysis: dict[str, Any], scored: dict[str, Any]) -> list[str]:
    """Human-facing focus bullets from eval weights + fit signals (no secrets)."""
    focus: list[str] = []
    items = list((analysis.get("evaluation") or {}).get("items") or [])
    if items:
        ranked = sorted(items, key=lambda i: float(i.get("points") or 0), reverse=True)
        top = ranked[:3]
        if top:
            focus.append(
                "배점 상위: "
                + ", ".join(f"{t.get('name') or t.get('id')}({t.get('points')})" for t in top)
            )
    reqs = list(analysis.get("requirements") or [])
    if reqs:
        cats: dict[str, int] = {}
        for r in reqs:
            c = (r.get("category") or r.get("id") or "?").split("-")[0]
            cats[c] = cats.get(c, 0) + 1
        top_c = sorted(cats.items(), key=lambda x: -x[1])[:4]
        focus.append("요구 분류: " + ", ".join(f"{c}×{n}" for c, n in top_c))

    if scored.get("solution"):
        focus.append(
            f"솔루션 매칭: {scored['solution']}"
            + (f" ({scored.get('solution_priority')})" if scored.get("solution_priority") else "")
        )
    eng = scored.get("engagement")
    if eng:
        focus.append(f"사업유형: {eng}")

    outline = analysis.get("outline_constraints") or {}
    if outline.get("page_limit"):
        focus.append(f"제안서 {outline['page_limit']}쪽 이내 — 배점 비중으로 쪽 배분 초안 사용")

    sim = (analysis.get("score_simulation") or {}).get("scenarios") or []
    for s in sim:
        if s.get("id") in ("komeri_86", "all_양호") and s.get("score") is not None:
            focus.append(f"점수 시뮬 참고: {s.get('label')} → {s.get('score')}")
            break

    return focus[:8]


_PROFILE_DEFAULT = object()


def build_company_strategy(
    repo_root,
    notice: dict[str, Any],
    analysis: dict[str, Any],
    *,
    profile: Any = _PROFILE_DEFAULT,
    now: datetime | None = None,
) -> dict[str, Any] | None:
    """Attach B-layer strategy. Returns None when no COMPANY_PROFILE.

    Pass ``profile=None`` to force absent (tests). Omit to load from env/file.
    """
    if profile is _PROFILE_DEFAULT:
        profile = load_profile()
    if not profile:
        return None

    summaries = load_summaries(repo_root)
    entry = summaries.get(notice.get("bid_no") or "")
    scored = score_policy(
        notice,
        profile,
        now or datetime.now(KST),
        summary=entry,
    )
    from .rfp_track_record import build_track_record_check
    from .rfp_risk_gates import cap_verdict, evaluate_rfp_risk_gates

    body = ""
    try:
        from pathlib import Path

        nid = f"{notice.get('bid_no')}-{notice.get('bid_ord') or '000'}"
        combined = Path(repo_root) / "data" / "rfp_docs" / nid / "combined.md"
        if combined.is_file():
            body = combined.read_text(encoding="utf-8", errors="replace")[:200_000]
    except OSError:
        body = ""
    track = build_track_record_check(notice, analysis, profile, repo_root, body=body)
    risk = evaluate_rfp_risk_gates(notice, analysis, body=body)
    analysis_for_cap = dict(analysis)
    analysis_for_cap["_track"] = track
    status = "incomplete" if (analysis.get("checks") or {}).get("incomplete_extraction") else None
    scored = cap_verdict(scored, analysis_for_cap, risk=risk, status=status)

    focus = _focus_from_analysis(analysis, scored)
    if track.get("summary"):
        focus = [f"실적 대조: {track['summary']}", *focus][:8]
    for flag in (risk.get("flags") or [])[:3]:
        detail = flag.get("detail")
        if detail and detail not in focus:
            focus.append(str(detail))
    focus = focus[:8]

    from .rfp_strategy_draft import build_strategy_draft

    draft = build_strategy_draft(notice, analysis, scored=scored, track=track)
    # Merge RFP risk reviews into draft risks (dedupe).
    risk_lines = list(risk.get("stops") or []) + list(risk.get("reviews") or [])
    if risk_lines:
        merged = list(draft.get("risks") or [])
        for line in risk_lines:
            if line not in merged:
                merged.append(line)
        draft["risks"] = merged[:12]

    from .bid_cost_engine import build_review_report

    review_report = build_review_report(
        notice, analysis, body=body, scored=scored, risk=risk, track=track
    )
    prime = (review_report.get("participation") or {}).get("prime") or {}
    # List/detail verdict follows prime (주관) path from dual participation.
    prime_verdict = prime.get("verdict") or scored.get("verdict")
    if prime_verdict != scored.get("verdict"):
        scored = dict(scored)
        scored["verdict"] = prime_verdict
        scored["verdict_capped"] = True
        reasons = list(scored.get("reasons") or [])
        for r in prime.get("reasons") or []:
            if r not in reasons:
                reasons.insert(0, r)
        scored["reasons"] = reasons[:12]

    # Public-safe fields only — no raw profile YAML, no credit numbers beyond gate text.
    return {
        "layer": "B",
        "verdict": scored.get("verdict"),
        "score": scored.get("score"),
        "evidence": scored.get("evidence"),
        "gates": _gate_rows(scored.get("gates")),
        "stops": list(scored.get("stops") or [])[:8],
        "reasons": list(scored.get("reasons") or [])[:10],
        "notes": list(scored.get("notes") or [])[:8],
        "solution": scored.get("solution"),
        "solution_priority": scored.get("solution_priority"),
        "engagement": scored.get("engagement"),
        "focus": focus,
        "track_record": track,
        "draft": draft,
        "profile_present": True,
        "verdict_capped": bool(scored.get("verdict_capped")),
        "rfp_risk_gates": scored.get("rfp_risk_gates") or {
            "stops": risk.get("stops") or [],
            "reviews": risk.get("reviews") or [],
            "flags": risk.get("flags") or [],
        },
        "review_report": review_report,
        "participation": review_report.get("participation"),
    }


def attach_company_strategy(
    analysis: dict[str, Any],
    notice: dict[str, Any],
    repo_root,
    *,
    profile: Any = _PROFILE_DEFAULT,
) -> dict[str, Any]:
    strat = build_company_strategy(repo_root, notice, analysis, profile=profile)
    if strat:
        analysis["company_strategy"] = strat
        checks = dict(analysis.get("checks") or {})
        checks["company_verdict"] = strat.get("verdict")
        analysis["checks"] = checks
    else:
        from .rfp_strategy_draft import build_strategy_draft
        from .bid_cost_engine import build_review_report
        from .rfp_risk_gates import evaluate_rfp_risk_gates
        from pathlib import Path

        body = ""
        try:
            nid = f"{notice.get('bid_no')}-{notice.get('bid_ord') or '000'}"
            combined = Path(repo_root) / "data" / "rfp_docs" / nid / "combined.md"
            if combined.is_file():
                body = combined.read_text(encoding="utf-8", errors="replace")[:200_000]
        except OSError:
            body = ""
        risk = evaluate_rfp_risk_gates(notice, analysis, body=body)
        review_report = build_review_report(notice, analysis, body=body, scored=None, risk=risk)
        analysis["company_strategy"] = {
            "layer": "B",
            "profile_present": False,
            "focus": [],
            "draft": build_strategy_draft(notice, analysis),
            "verdict": (review_report.get("participation") or {}).get("prime", {}).get("verdict"),
            "review_report": review_report,
            "participation": review_report.get("participation"),
            "rfp_risk_gates": {
                "stops": risk.get("stops") or [],
                "reviews": risk.get("reviews") or [],
                "flags": risk.get("flags") or [],
            },
        }
    return analysis
