"""RFP-grounded risk gates: structural red flags from notice + analysis + body.

Does not invent company facts or cost assumptions. Emits stops (hard) and
reviews (soft → blocks GO via verdict cap).
"""

from __future__ import annotations

import re
from typing import Any

from .gonogo_policy import GO, NO_GO, REVIEW

_INFO_COMM_RE = re.compile(r"정보통신\s*공사업|업종\s*(?:코드\s*)?0036|(?<!\d)0036(?!\d)")
_PAYMENT_RE = re.compile(r"선금|중도금|잔금|계약보증|지체상금|대금\s*지급|지급\s*조건")
_WON_RE = re.compile(
    r"(\d{1,3}(?:,\d{3})+)\s*원?|\b(\d+)\s*원|\b(\d+(?:\.\d+)?)\s*백만\s*원|\b(\d+(?:\.\d+)?)\s*억\s*원?"
)
_DESIGNATED_CTX = re.compile(
    r"협약|물품공급|기술지원|직접구매\s*제외|제조사|파트너사|붙임\s*[67]|협약내용|협약금액"
)
_PASS_PCT_RE = re.compile(
    r"배점\s*한도(?:의)?\s*(\d{2,3})\s*%\s*이상|기술(?:능력)?평가[^.\n]{0,40}?(\d{2,3})\s*%\s*이상[^.\n]{0,20}?협상\s*적격"
)

DESIGNATED_REVIEW_RATIO = 0.40
DESIGNATED_STOP_RATIO = 0.60
PAYMENT_BUDGET_EOK_MIN = 3.0


def _blob(notice: dict[str, Any], analysis: dict[str, Any], body: str) -> str:
    parts: list[str] = [body or ""]
    card = analysis.get("business_card") or {}
    for key in ("eligibility", "consortium", "impact_notes"):
        v = card.get(key)
        if isinstance(v, list):
            parts.extend(str(x) for x in v)
        elif v:
            parts.append(str(v))
    for d in analysis.get("defects") or []:
        if isinstance(d, dict):
            parts.append(str(d.get("summary") or ""))
            cite = d.get("cite") or {}
            if isinstance(cite, dict):
                parts.append(str(cite.get("quote") or ""))
    for r in analysis.get("requirements") or []:
        if isinstance(r, dict):
            parts.append(str(r.get("text") or ""))
    for k in ("title", "joint_method", "industry_limit", "participation_limit"):
        if notice.get(k):
            parts.append(str(notice[k]))
    return "\n".join(parts)


def _parse_money_to_eok(text: str) -> list[float]:
    """Extract amounts near designated-context windows; return 억 원."""
    out: list[float] = []
    for m in _WON_RE.finditer(text):
        start = max(0, m.start() - 280)
        window = text[start : m.end() + 80]
        if not _DESIGNATED_CTX.search(window):
            continue
        if m.group(1):
            raw = m.group(1).replace(",", "")
            try:
                won = float(raw)
            except ValueError:
                continue
            # Skip tiny or whole-budget-scale noise later; keep won→eok
            if won >= 1_000_000:  # ≥100만
                out.append(won / 100_000_000.0)
        elif m.group(2):
            try:
                won = float(m.group(2))
            except ValueError:
                continue
            if won >= 1_000_000:
                out.append(won / 100_000_000.0)
        elif m.group(3):
            try:
                out.append(float(m.group(3)) / 100.0)  # 백만 → 억
            except ValueError:
                continue
        elif m.group(4):
            try:
                out.append(float(m.group(4)))
            except ValueError:
                continue
    return out


def _pass_score_from_text(text: str, total_points: float | None) -> float | None:
    """Infer numeric pass bar from '배점한도의 N% 이상' wording."""
    m = _PASS_PCT_RE.search(text or "")
    if not m:
        return None
    pct = float(m.group(1) or m.group(2) or 0)
    if pct <= 0 or pct > 100:
        return None
    base = float(total_points) if total_points else 100.0
    return round(base * pct / 100.0, 2)


def _defect_designated_eok(analysis: dict[str, Any]) -> float:
    total = 0.0
    for d in analysis.get("defects") or []:
        if not isinstance(d, dict):
            continue
        summary = str(d.get("summary") or "")
        quote = str(((d.get("cite") or {}) if isinstance(d.get("cite"), dict) else {}).get("quote") or "")
        blob = summary + " " + quote
        if not _DESIGNATED_CTX.search(blob):
            continue
        amounts = _parse_money_to_eok(blob)
        if amounts:
            total += max(amounts)
        else:
            # bare integers like 151,250,000원 already handled; try loose
            m = re.search(r"(\d{1,3}(?:,\d{3}){2,})\s*원", blob)
            if m:
                total += float(m.group(1).replace(",", "")) / 100_000_000.0
    return total


def evaluate_rfp_risk_gates(
    notice: dict[str, Any],
    analysis: dict[str, Any] | None,
    *,
    body: str = "",
) -> dict[str, Any]:
    analysis = analysis or {}
    text = _blob(notice, analysis, body)
    stops: list[str] = []
    reviews: list[str] = []
    flags: list[dict[str, Any]] = []

    # 1) 정보통신공사업 / 0036 required
    if _INFO_COMM_RE.search(text):
        msg = "정보통신공사업(0036) 등록 요구 — 미확인 시 입찰 불가"
        reviews.append(msg)
        flags.append({"id": "info_comm_0036", "severity": "review", "detail": msg})

    # 2) Designated / partnership spend share of budget
    budget = notice.get("budget_eok")
    try:
        budget_f = float(budget) if budget is not None else None
    except (TypeError, ValueError):
        budget_f = None
    designated = _defect_designated_eok(analysis)
    if designated <= 0 and text:
        # Sum unique-ish amounts from designated windows in body (cap to avoid double count noise)
        raw_amounts = sorted(_parse_money_to_eok(text), reverse=True)
        designated = sum(raw_amounts[:8]) if raw_amounts else 0.0
    if budget_f and budget_f > 0 and designated > 0:
        ratio = designated / budget_f
        if ratio >= DESIGNATED_STOP_RATIO:
            msg = f"지정·협약 대금 약 {ratio:.0%}(≥{DESIGNATED_STOP_RATIO:.0%}) — 주관 원가 위험"
            stops.append(msg)
            flags.append({"id": "designated_spend", "severity": "stop", "detail": msg, "ratio": round(ratio, 3)})
        elif ratio >= DESIGNATED_REVIEW_RATIO:
            msg = f"지정·협약 대금 약 {ratio:.0%}(≥{DESIGNATED_REVIEW_RATIO:.0%}) — 주관 마진·현금 검토"
            reviews.append(msg)
            flags.append({"id": "designated_spend", "severity": "review", "detail": msg, "ratio": round(ratio, 3)})

    # 3) Pass-score wall
    ev = analysis.get("evaluation") or {}
    score_bar = analysis.get("score_bar") or {}
    pass_score = ev.get("pass_score")
    if pass_score is None:
        pass_score = score_bar.get("pass_score")
    total_points = ev.get("total_points")
    if total_points is None:
        total_points = score_bar.get("total_points")
    try:
        total_f = float(total_points) if total_points is not None else None
    except (TypeError, ValueError):
        total_f = None
    if pass_score is None:
        # Prefer tech points as base when ratio says tech is the scored bar
        tech_pts = score_bar.get("tech_points")
        try:
            tech_f = float(tech_pts) if tech_pts is not None else None
        except (TypeError, ValueError):
            tech_f = None
        pass_score = _pass_score_from_text(text, tech_f or total_f or 100.0)
    sim = (analysis.get("score_simulation") or {}).get("scenarios") or []
    best_sim = None
    for s in sim:
        if isinstance(s, dict) and s.get("score") is not None:
            try:
                v = float(s["score"])
            except (TypeError, ValueError):
                continue
            best_sim = v if best_sim is None else max(best_sim, v)
    if pass_score is not None:
        try:
            pass_f = float(pass_score)
        except (TypeError, ValueError):
            pass_f = None
        if pass_f is not None:
            # Only act on confirmed sim failure — missing grade table alone must not block GO.
            if best_sim is not None and best_sim + 1e-9 < pass_f:
                msg = f"점수 시뮬 최고 {best_sim:g} < 적격선 {pass_f:g} — 협상 적격 위험"
                stops.append(msg)
                flags.append({"id": "pass_wall", "severity": "stop", "detail": msg})

    # 4) Payment / advance terms missing — only when RFP body was actually read
    if (
        (body or "").strip()
        and budget_f is not None
        and budget_f >= PAYMENT_BUDGET_EOK_MIN
        and not _PAYMENT_RE.search(text)
    ):
        msg = "대금·선금·계약보증 조건 미기재 — 운전자금 위험"
        reviews.append(msg)
        flags.append({"id": "payment_blank", "severity": "review", "detail": msg})

    return {
        "stops": stops[:8],
        "reviews": reviews[:12],
        "flags": flags[:16],
        "designated_eok": round(designated, 3) if designated else 0.0,
        "budget_eok": budget_f,
    }


def cap_verdict(
    scored: dict[str, Any],
    analysis: dict[str, Any] | None,
    *,
    risk: dict[str, Any] | None = None,
    status: str | None = None,
) -> dict[str, Any]:
    """Downgrade GO when extraction incomplete, track fail, or RFP risk gates fire.

    Mutates a shallow copy of scored; sets verdict_capped when changed.
    """
    out = dict(scored)
    analysis = analysis or {}
    checks = analysis.get("checks") or {}
    track = (analysis.get("company_strategy") or {}).get("track_record") or analysis.get("track_record")
    # track may live only after strategy; callers can pass via analysis["_track"]
    if not track:
        track = analysis.get("_track") or {}

    reasons = list(out.get("reasons") or [])
    stops = list(out.get("stops") or [])
    notes = list(out.get("notes") or [])
    caps: list[str] = []

    incomplete = bool(checks.get("incomplete_extraction"))
    if status == "incomplete":
        incomplete = True
    if checks.get("requirement_count_ok") is False:
        incomplete = True
    if checks.get("req_id_missing"):
        incomplete = True

    if incomplete:
        caps.append("RFP 추출 미완 — GO 불가")

    if isinstance(track, dict) and track.get("status") == "fail":
        caps.append("실적 대조 실패 — GO 불가")

    risk = risk or {}
    for s in risk.get("stops") or []:
        if s not in stops:
            stops.append(s)
    for r in risk.get("reviews") or []:
        if r not in caps:
            caps.append(r)

    verdict = out.get("verdict")
    capped = False
    if risk.get("stops"):
        if verdict != NO_GO:
            verdict = NO_GO
            capped = True
            caps.insert(0, "RFP 치명 리스크 — NO-GO")
    elif caps and verdict == GO:
        verdict = REVIEW
        capped = True

    if capped or caps:
        for c in reversed(caps):
            if c not in reasons:
                reasons.insert(0, c)
        out["verdict"] = verdict
        out["reasons"] = reasons[:12]
        out["stops"] = stops[:10]
        out["notes"] = notes
        out["verdict_capped"] = True
        out["cap_reasons"] = caps[:8]
        out["rfp_risk_gates"] = {
            "stops": list(risk.get("stops") or [])[:8],
            "reviews": list(risk.get("reviews") or [])[:8],
            "flags": list(risk.get("flags") or [])[:12],
        }
    return out


def load_analysis_record(repo_root, notice: dict[str, Any]) -> dict[str, Any] | None:
    from pathlib import Path
    import json

    bid = notice.get("bid_no") or ""
    ord_ = notice.get("bid_ord") or "000"
    path = Path(repo_root) / "data" / "rfp_analysis" / f"{bid}-{ord_}.json"
    if path.is_file():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    # CI runners have no committed analysis cache — fall back to D1.
    try:
        from .sync_d1 import fetch_analysis_from_d1

        return fetch_analysis_from_d1(bid, ord_)
    except Exception:
        return None


def apply_fit_cap(
    scored: dict[str, Any],
    repo_root,
    notice: dict[str, Any],
    *,
    body: str = "",
) -> dict[str, Any]:
    """Cap list/detail fit using on-disk rfp_analysis when present."""
    rec = load_analysis_record(repo_root, notice)
    if not rec:
        # Still run body-only gates from notice title fields
        risk = evaluate_rfp_risk_gates(notice, None, body=body)
        if not risk.get("stops") and not risk.get("reviews"):
            return scored
        return cap_verdict(scored, None, risk=risk)
    analysis = rec.get("analysis") or {}
    risk = evaluate_rfp_risk_gates(notice, analysis, body=body)
    return cap_verdict(scored, analysis, risk=risk, status=rec.get("status"))
