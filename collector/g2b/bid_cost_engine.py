"""Claude-parity bid cost + dual participation draft (no human inputs required).

Uses RFP fixed designated spend when available, otherwise residual SW assumptions.
Every figure is tagged as temporary assumption except RFP-confirmed designated lines.
Participation conditions are assembled only from signals in this notice/analysis/risk.
"""

from __future__ import annotations

import re
from typing import Any

from .bid_cost_assumptions import REF_BUDGET_EOK, load_assumptions
from .gonogo_policy import GO, NO_GO, REVIEW
from .rfp_checks import notice_tech_price
from .rfp_risk_gates import evaluate_rfp_risk_gates

SCENARIOS = ("optimistic", "base", "pessimistic")
SCENARIO_KO = {"optimistic": "낙관", "base": "기준", "pessimistic": "비관"}

# Supplier draft verdict (not a list fit value).
CONDITIONAL_GO = "CONDITIONAL-GO"

_TECH_KW = (
    ("RAG", re.compile(r"\bRAG\b|검색\s*증강|검색증강", re.I)),
    ("LLM", re.compile(r"\bLLM\b|\bsLLM\b|대형\s*언어\s*모델|생성형\s*AI", re.I)),
    ("온톨로지", re.compile(r"온톨로지|ontology", re.I)),
    ("MCP", re.compile(r"\bMCP\b|Model\s*Context\s*Protocol", re.I)),
    ("콜봇", re.compile(r"콜봇|콜\s*봇|call\s*bot", re.I)),
    ("챗봇", re.compile(r"챗봇|chat\s*bot", re.I)),
)

_UNMET = frozenset({"미확인", "미충족", "UNKNOWN", "unknown", "fail", "FAIL"})
_PASS = frozenset({"통과", "pass", "PASS", "ok", "OK", "충족"})


def _f(x: Any, default: float = 0.0) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def _round1(x: float) -> float:
    return round(x + 1e-9, 1)


def _scale(budget_eok: float | None) -> float:
    b = _f(budget_eok, REF_BUDGET_EOK) or REF_BUDGET_EOK
    return max(0.25, min(3.0, b / REF_BUDGET_EOK))


def _budget_million_ex_vat(budget_eok: float | None, vat_div: float) -> float:
    b = _f(budget_eok)
    if b <= 0:
        return 0.0
    return _round1(b * 100.0 / vat_div)


def _has_designated_signal(risk: dict[str, Any], cost: dict[str, Any] | None = None) -> bool:
    if _f((cost or {}).get("designated_eok")) > 0 or _f(risk.get("designated_eok")) > 0:
        return True
    for f in risk.get("flags") or []:
        if isinstance(f, dict) and f.get("id") == "designated_spend":
            return True
    return False


def build_cost_table(
    notice: dict[str, Any],
    analysis: dict[str, Any] | None,
    *,
    body: str = "",
    risk: dict[str, Any] | None = None,
    assumptions: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return 3-scenario cost / P&L table in 백만 원 (VAT 제외)."""
    a = assumptions or load_assumptions()
    analysis = analysis or {}
    risk = risk or evaluate_rfp_risk_gates(notice, analysis, body=body)
    vat = _f(a.get("vat_divisor"), 1.1) or 1.1
    budget_eok = notice.get("budget_eok")
    if budget_eok is None:
        card = analysis.get("business_card") or {}
        budget_eok = card.get("budget_eok")
    revenue = _budget_million_ex_vat(budget_eok, vat)
    scale = _scale(_f(budget_eok) if budget_eok is not None else None)

    designated_eok = _f(risk.get("designated_eok"))
    fixed_rfp = _round1(designated_eok * 100.0 / vat) if designated_eok > 0 else 0.0

    rates = a["labor_rate_million_per_mm"]
    # Scale M/M with budget so small RFPs are not charged full 8억 기준 인력.
    mms = {sc: _round1(_f(a["mm_bands"][sc]) * scale) for sc in SCENARIOS}
    hw = a["hw_million"]
    other = a["other_direct_million"]
    warranty = a["warranty_million"]
    residual_pct = a["assumed_sw_residual_pct"]

    line_defs: list[dict[str, Any]] = []
    # RFP-confirmed designated / partnership
    if fixed_rfp > 0:
        line_defs.append(
            {
                "id": "rfp_designated",
                "label": "RFP 지정·협약 대금(추출)",
                "nature": "rfp_fixed",
                "assumption": False,
                "basis": f"designated_eok={designated_eok:g}억 ÷ VAT {vat}",
                "optimistic": fixed_rfp,
                "base": fixed_rfp,
                "pessimistic": fixed_rfp,
            }
        )
    else:
        line_defs.append(
            {
                "id": "rfp_designated",
                "label": "RFP 지정·협약 대금(추출 없음)",
                "nature": "missing",
                "assumption": True,
                "basis": "본문에서 지정 금액 미추출",
                "optimistic": 0.0,
                "base": 0.0,
                "pessimistic": 0.0,
            }
        )

    # Assumed residual SW / partner when fixed share of revenue is low
    sw_lines = {sc: 0.0 for sc in SCENARIOS}
    for sc in SCENARIOS:
        pct = _f(residual_pct.get(sc), 0.3)
        # Only fill residual so fixed + residual ≈ pct of revenue when fixed is small
        target = _round1(revenue * pct) if revenue > 0 else 0.0
        sw_lines[sc] = _round1(max(0.0, target - fixed_rfp))
    if any(sw_lines[sc] > 0 for sc in SCENARIOS):
        residual_label = (
            "가정 SW·파트너 잔여(미분해)"
            if designated_eok > 0
            else "가정 외주·SW(미분해)"
        )
        line_defs.append(
            {
                "id": "assumed_sw_residual",
                "label": residual_label,
                "nature": "assumption",
                "assumption": True,
                "basis": "예산 대비 residual_pct − 추출 지정대금",
                **sw_lines,
            }
        )

    labor = {
        sc: _round1(_f(mms[sc]) * _f(rates[sc]))
        for sc in SCENARIOS
    }
    line_defs.append(
        {
            "id": "labor",
            "label": "인력(인월×단가)",
            "nature": "assumption",
            "assumption": True,
            "basis": f"mm_bands × labor_rate × scale={scale:.2f} (default_v1)",
            "mm": {sc: _f(mms[sc]) for sc in SCENARIOS},
            "rate": {sc: _f(rates[sc]) for sc in SCENARIOS},
            **labor,
        }
    )
    line_defs.append(
        {
            "id": "hw",
            "label": "서버·HW·설치(가정)",
            "nature": "assumption",
            "assumption": True,
            "basis": f"default_v1 × scale={scale:.2f}",
            **{sc: _round1(_f(hw[sc]) * scale) for sc in SCENARIOS},
        }
    )
    line_defs.append(
        {
            "id": "other_direct",
            "label": "기타 직접비(가정)",
            "nature": "assumption",
            "assumption": True,
            "basis": f"default_v1 × scale={scale:.2f}",
            **{sc: _round1(_f(other[sc]) * scale) for sc in SCENARIOS},
        }
    )
    line_defs.append(
        {
            "id": "warranty",
            "label": "하자보수 충당(가정)",
            "nature": "assumption",
            "assumption": True,
            "basis": f"default_v1 × scale={scale:.2f}",
            **{sc: _round1(_f(warranty[sc]) * scale) for sc in SCENARIOS},
        }
    )

    totals = {sc: 0.0 for sc in SCENARIOS}
    for line in line_defs:
        for sc in SCENARIOS:
            totals[sc] = _round1(totals[sc] + _f(line.get(sc)))

    scenarios = []
    for sc in SCENARIOS:
        cost = totals[sc]
        gross = _round1(revenue - cost) if revenue else None
        margin = None
        if revenue and gross is not None:
            margin = round(gross / revenue, 4)
        scenarios.append(
            {
                "id": sc,
                "label": SCENARIO_KO[sc],
                "cost_million": cost,
                "revenue_million_at_budget": revenue,
                "gross_million": gross,
                "gross_margin": margin,
                "mm": _f(mms[sc]),
                "labor_rate": _f(rates[sc]),
            }
        )

    base = next((s for s in scenarios if s["id"] == "base"), None)
    infeasible = bool(
        base
        and revenue > 0
        and base.get("gross_million") is not None
        and float(base["gross_million"]) < -0.5 * revenue
    )

    return {
        "unit": "백만원",
        "vat": "excluded",
        "quotes_received": 0,
        "assumption_source": a.get("assumption_set_id") or "default_v1",
        "assumption_label": a.get("label"),
        "budget_eok": _f(budget_eok) if budget_eok is not None else None,
        "revenue_million_at_budget": revenue,
        "designated_eok": designated_eok,
        "designated_million_ex_vat": fixed_rfp,
        "line_items": line_defs,
        "scenarios": scenarios,
        "min_gross_margin_pct": _f(a.get("min_gross_margin_pct"), 0.1),
        "mm_cap_for_reopen": _round1(_f(a.get("mm_cap_for_reopen"), 18.0) * scale),
        "assumption_infeasible": infeasible,
        "assumption_note": (
            "가정 원가가 예산의 150%를 넘어 음수 총이익이 큼 — 견적·MM 재산정 전제"
            if infeasible
            else None
        ),
    }


def _iter_gates(scored: dict[str, Any] | None) -> list[tuple[str, str, str]]:
    out: list[tuple[str, str, str]] = []
    for g in (scored or {}).get("gates") or []:
        if isinstance(g, (list, tuple)) and len(g) >= 3:
            out.append((str(g[0]), str(g[1]), str(g[2])))
        elif isinstance(g, dict):
            out.append(
                (
                    str(g.get("label") or g.get("id") or "게이트"),
                    str(g.get("status") or ""),
                    str(g.get("detail") or ""),
                )
            )
    return out


def _gate_unknown_info_comm(scored: dict[str, Any] | None, risk: dict[str, Any]) -> bool:
    for _label, status, detail in _iter_gates(scored):
        if "0036" in detail or "정보통신" in detail:
            if status in _UNMET or status in ("미확인", "UNKNOWN", "unknown"):
                return True
    blob = " ".join(list(risk.get("reviews") or []) + list(risk.get("stops") or []))
    if "0036" in blob or "정보통신공사업" in blob:
        # Only treat as unknown when a flag/review exists (signal present).
        for f in risk.get("flags") or []:
            if isinstance(f, dict) and f.get("id") == "info_comm_0036":
                return True
        if any("0036" in str(x) or "정보통신공사업" in str(x) for x in risk.get("reviews") or []):
            return True
    return False


def _has_0036_signal(scored: dict[str, Any] | None, risk: dict[str, Any]) -> bool:
    for _label, _status, detail in _iter_gates(scored):
        if "0036" in detail or "정보통신공사업" in detail or (
            "정보통신" in detail and "업종" in detail
        ):
            return True
    for f in risk.get("flags") or []:
        if isinstance(f, dict) and f.get("id") == "info_comm_0036":
            return True
    blob = " ".join(list(risk.get("reviews") or []) + list(risk.get("stops") or []))
    return "0036" in blob or "정보통신공사업" in blob


def _has_payment_blank(risk: dict[str, Any]) -> bool:
    for f in risk.get("flags") or []:
        if isinstance(f, dict) and f.get("id") == "payment_blank":
            return True
    return any("선금" in str(x) or "지급" in str(x) for x in (risk.get("reviews") or []) if "미기재" in str(x) or "공란" in str(x) or "blank" in str(x).lower())


def _pass_score_value(
    analysis: dict[str, Any] | None,
    risk: dict[str, Any],
    notice: dict[str, Any] | None,
) -> float | None:
    analysis = analysis or {}
    ev = analysis.get("evaluation") or {}
    ps = ev.get("pass_score")
    if ps is not None:
        try:
            return float(ps)
        except (TypeError, ValueError):
            pass
    for f in risk.get("flags") or []:
        if isinstance(f, dict) and f.get("id") == "pass_wall":
            detail = str(f.get("detail") or "")
            m = re.search(r"(\d+(?:\.\d+)?)\s*점", detail)
            if m:
                return float(m.group(1))
    for line in list(risk.get("reviews") or []) + list(risk.get("stops") or []):
        m = re.search(r"적격선\s*(\d+(?:\.\d+)?)", str(line))
        if m:
            return float(m.group(1))
    return None


def _has_pass_wall_signal(
    analysis: dict[str, Any] | None,
    risk: dict[str, Any],
) -> bool:
    if (analysis or {}).get("evaluation", {}).get("pass_score") is not None:
        return True
    for f in risk.get("flags") or []:
        if isinstance(f, dict) and f.get("id") == "pass_wall":
            return True
    return any("적격선" in str(x) or "pass_wall" in str(x) for x in list(risk.get("reviews") or []) + list(risk.get("stops") or []))


def _period_scope_label(notice: dict[str, Any] | None, analysis: dict[str, Any] | None) -> str | None:
    card = (analysis or {}).get("business_card") or {}
    period = card.get("period") or (notice or {}).get("period") or card.get("duration")
    bits: list[str] = []
    if period:
        bits.append(f"사업기간 {period}")
    blob = " ".join(
        [
            str(card.get("summary") or ""),
            str(card.get("purpose") or ""),
            str((notice or {}).get("title") or ""),
        ]
    )
    for kw in ("RDB", "마이그레이션", "전환", "클라우드", "온프레미스", "포함"):
        if kw in blob and kw not in "".join(bits):
            bits.append(kw)
            if len(bits) >= 3:
                break
    if not bits:
        return None
    return "기간·예산 범위 내 수행 가능 확인: " + " · ".join(bits[:4])


def _tech_perf_label(scored: dict[str, Any] | None, analysis: dict[str, Any] | None, body: str) -> str:
    blob_parts = [body or ""]
    card = (analysis or {}).get("business_card") or {}
    blob_parts.append(str(card.get("summary") or ""))
    blob_parts.append(str(card.get("purpose") or ""))
    for r in ((analysis or {}).get("requirements") or [])[:40]:
        blob_parts.append(str(r.get("text") or ""))
    blob = "\n".join(blob_parts)
    hits = [name for name, rx in _TECH_KW if rx.search(blob)]
    if hits:
        return f"요구 환경에서 {', '.join(hits[:3])} 성능·연동 실측치 확보"
    sol = (scored or {}).get("solution")
    if sol:
        return f"요구 환경에서 {sol} 핵심 기능 1건 PoC 실측치 확보"
    return "핵심 요구 1건 PoC 실측치 확보"


def _eligibility_conditions(scored: dict[str, Any] | None) -> list[dict[str, str]]:
    conds: list[dict[str, str]] = []
    seen: set[str] = set()
    for i, (label, status, detail) in enumerate(_iter_gates(scored)):
        if status in _PASS or not detail:
            continue
        if status not in _UNMET and status not in ("미확인", "미충족"):
            # Only unmet / unknown eligibility-like gates
            continue
        # Prefer 자격 / 업종 / 직접생산 / 등록 / 인증 labels; skip pure schedule/credit if separate
        lab = label or ""
        if lab in ("일정",) and "자격" not in detail and "업종" not in detail:
            continue
        cid = f"eligibility_{i}"
        key = detail[:120]
        if key in seen:
            continue
        seen.add(key)
        conds.append(
            {
                "id": cid,
                "label": f"{lab}: {detail}" if lab else detail,
                "status": "unmet",
            }
        )
    return conds


def _gate_summary_reasons(scored: dict[str, Any] | None) -> list[str]:
    lines: list[str] = []
    for label, status, detail in _iter_gates(scored):
        if detail:
            lines.append(f"{label} {status}: {detail}"[:160])
        if len(lines) >= 4:
            break
    return lines


def build_dual_participation(
    scored: dict[str, Any] | None,
    risk: dict[str, Any],
    cost: dict[str, Any],
    *,
    notice: dict[str, Any] | None = None,
    analysis: dict[str, Any] | None = None,
    track: dict[str, Any] | None = None,
    body: str = "",
) -> dict[str, Any]:
    """Prime vs supplier verdicts. Conditions only from RFP signals; start unmet."""
    scored = scored or {}
    notice = notice or {}
    analysis = analysis or {}
    track = track or {}
    risk = risk or {}

    prime_verdict = scored.get("verdict") or REVIEW
    if prime_verdict == GO:
        # Dual layer never leaves prime as GO when risk reviews/stops or info-comm unknown
        if risk.get("stops") or risk.get("reviews") or _gate_unknown_info_comm(scored, risk):
            prime_verdict = NO_GO if risk.get("stops") else REVIEW

    # Escalate prime to NO-GO only on confirmed facts (risk stops / high designated share).
    if risk.get("stops"):
        prime_verdict = NO_GO
    elif _gate_unknown_info_comm(scored, risk) and (
        _f(cost.get("designated_eok")) / max(_f(cost.get("budget_eok")), 1e-9) >= 0.15
        or any(f.get("id") == "pass_wall" and f.get("severity") == "stop" for f in (risk.get("flags") or []))
    ):
        # 0036 unknown + extracted designated share or confirmed sim fail → NO-GO
        prime_verdict = NO_GO

    base = next((s for s in cost.get("scenarios") or [] if s.get("id") == "base"), None)
    gross_note = ""
    if base and base.get("gross_million") is not None:
        gross_note = f"기준 시나리오 매출총이익 {base['gross_million']}백만(가정)"

    prime_reasons = list(scored.get("reasons") or [])[:6]
    for s in risk.get("stops") or []:
        if s not in prime_reasons:
            prime_reasons.insert(0, s)
    for r in risk.get("reviews") or []:
        if r not in prime_reasons:
            prime_reasons.append(r)
    if _gate_unknown_info_comm(scored, risk) and not any("0036" in x for x in prime_reasons):
        prime_reasons.insert(0, "정보통신공사업(0036) 등록 미확인")

    mm_cap = cost.get("mm_cap_for_reopen") or 18.0
    margin_pct = int(round(_f(cost.get("min_gross_margin_pct"), 0.1) * 100))
    min_margin = _f(cost.get("min_gross_margin_pct"), 0.1)
    revenue = _f(cost.get("revenue_million_at_budget") or (base or {}).get("revenue_million_at_budget"))
    base_gross = base.get("gross_million") if base else None
    margin_short = False
    if base_gross is not None and revenue > 0:
        margin_short = float(base_gross) / revenue < min_margin
    elif base_gross is not None and float(base_gross) < 0:
        margin_short = True
    if cost.get("assumption_infeasible"):
        margin_short = True

    prime_conditions: list[dict[str, str]] = []
    prime_conditions.extend(_eligibility_conditions(scored))

    if _has_0036_signal(scored, risk):
        # Avoid duplicate if eligibility_* already quotes 0036
        if not any("0036" in c["label"] or "정보통신공사업" in c["label"] for c in prime_conditions):
            prime_conditions.append(
                {
                    "id": "info_comm_0036",
                    "label": "정보통신공사업(0036) 나라장터 등록 확인 또는 마감 전일 등록 확실",
                    "status": "unmet",
                }
            )

    track_status = str(track.get("status") or "")
    if track_status and track_status not in _PASS and track_status != "pass":
        summary = str(track.get("summary") or "실적 요건 미확인")
        prime_conditions.append(
            {"id": "track_record", "label": f"실적: {summary}"[:200], "status": "unmet"}
        )
    elif not track and any(
        label.startswith("실적") and status in _UNMET for label, status, _d in _iter_gates(scored)
    ):
        for label, status, detail in _iter_gates(scored):
            if label.startswith("실적") and status in _UNMET:
                prime_conditions.append(
                    {"id": "track_record", "label": f"{label}: {detail}"[:200], "status": "unmet"}
                )
                break

    if _has_designated_signal(risk, cost):
        de = _f(cost.get("designated_eok") or risk.get("designated_eok"))
        label = "지정·파트너 SW 서면 견적·공급·기술지원 확약(배타 조건 없음)"
        if de > 0:
            label = f"지정대금 약 {de:g}억 — 서면 견적·공급·기술지원 확약(배타 조건 없음)"
        prime_conditions.append({"id": "partner_quotes", "label": label, "status": "unmet"})

    if _has_pass_wall_signal(analysis, risk):
        ps = _pass_score_value(analysis, risk, notice)
        if ps is not None:
            label = f"기술 적격선 {ps:g}점 이상 확보 가능 근거"
        else:
            label = "공고 적격선(pass_score) 이상 확보 가능 근거"
        # Prefer flag detail when present
        for f in risk.get("flags") or []:
            if isinstance(f, dict) and f.get("id") == "pass_wall" and f.get("detail"):
                label = str(f["detail"])[:200]
                break
        prime_conditions.append({"id": "pass_wall", "label": label, "status": "unmet"})

    prime_conditions.append(
        {
            "id": "staffing_cap",
            "label": f"실명 인력표로 투입 {mm_cap:g} M/M 이하",
            "status": "unmet",
        }
    )

    if margin_short:
        prime_conditions.append(
            {
                "id": "margin_exception",
                "label": f"경영진이 매출총이익률 {margin_pct}% 예외·최대 손실 한도 승인",
                "status": "unmet",
            }
        )

    if _has_payment_blank(risk):
        prime_conditions.append(
            {
                "id": "payment_terms",
                "label": "선금 청구 가능 또는 공급사 동시 지급 조건 확보",
                "status": "unmet",
            }
        )

    period_label = _period_scope_label(notice, analysis)
    if period_label:
        prime_conditions.append({"id": "period_scope", "label": period_label, "status": "unmet"})

    n_cond = len(prime_conditions)
    reopen = (
        f"아래 {n_cond}개 조건이 마감 14일 전까지 모두 충족되면 주관 안을 재판정"
        if n_cond
        else "공고 근거 재판정 조건 없음 — 자격·리스크 신호 재확인"
    )

    sol = scored.get("solution")
    sol_bit = f"{sol} " if sol else "자사 솔루션 "
    supplier_conditions = [
        {
            "id": "prime_outreach",
            "label": f"유력 주관사 1–2곳에 {sol_bit}공급 제안(독립 견적)",
            "status": "unmet",
        },
        {
            "id": "quote_floor",
            "label": (
                f"견적 하한·범위를 {sol} 제품 영역에 한정(공수 상한 준수)"
                if sol
                else "견적 하한·범위를 제품 영역에 한정(공수 상한 준수)"
            ),
            "status": "unmet",
        },
        {
            "id": "perf_evidence",
            "label": _tech_perf_label(scored, analysis, body),
            "status": "unmet",
        },
        {
            "id": "pay_after_prime",
            "label": "대금은 주관사 수령 후 기한 내 지급·하자 범위 제품 한정",
            "status": "unmet",
        },
        {
            "id": "no_bid_collusion",
            "label": "투찰가·입찰 정보를 주관 후보와 교환하지 않음",
            "status": "unmet",
        },
    ]

    gate_lines = _gate_summary_reasons(scored)
    if gate_lines:
        supplier_reasons = [
            "주관 대비 자격 게이트 요약 — " + gate_lines[0],
            *gate_lines[1:3],
            "조건 충족 전제 — 현재 전부 미확인",
        ]
    else:
        supplier_reasons = [
            "공고 자격 게이트 요약 없음 — 원문 자격 재확인",
            "자사 제품 영역에 범위 한정 가능",
            "조건 충족 전제 — 현재 전부 미확인",
        ]

    return {
        "prime": {
            "verdict": prime_verdict,
            "label": "주관사(단독·컨소시엄 대표)",
            "reasons": prime_reasons[:10],
            "reopen_note": reopen,
            "conditions": prime_conditions,
            "gross_note": gross_note or None,
        },
        "supplier": {
            "verdict": CONDITIONAL_GO,
            "label": "솔루션 공급사",
            "reasons": supplier_reasons[:5],
            "conditions": supplier_conditions,
            "note": "조건이 모두 확인되면 CONDITIONAL GO. 초안 시점 체크는 없음.",
        },
    }


def _exec_rfp_facts(
    notice: dict[str, Any],
    analysis: dict[str, Any],
    scored: dict[str, Any] | None,
    risk: dict[str, Any],
) -> list[str]:
    lines: list[str] = []
    card = analysis.get("business_card") or {}
    budget = notice.get("budget_eok")
    if budget is None:
        budget = card.get("budget_eok")
    if budget is not None:
        try:
            b = float(budget)
            budget_s = f"{b:.2f}".rstrip("0").rstrip(".")
        except (TypeError, ValueError):
            budget_s = str(budget)
        lines.append(f"예산 약 {budget_s}억")

    tech, price = notice_tech_price(notice)
    ratio = (analysis.get("evaluation") or {}).get("tech_price_ratio") or {}
    if tech is None:
        tech = ratio.get("tech")
    if price is None:
        price = ratio.get("price")
    if tech is not None:
        lines.append(f"기술:가격 {tech}:{price if price is not None else '-'}")

    ps = _pass_score_value(analysis, risk, notice)
    if ps is not None:
        lines.append(f"적격선 {ps:g}점")

    elig_bits: list[str] = []
    for label, _status, detail in _iter_gates(scored):
        if label in ("자격", "인증") or "업종" in detail or "직접생산" in detail:
            elig_bits.append(detail[:80])
        if len(elig_bits) >= 2:
            break
    if not elig_bits:
        for e in (card.get("eligibility") or [])[:2]:
            elig_bits.append(str(e)[:80])
    if elig_bits:
        lines.append("핵심 자격: " + " · ".join(elig_bits))
    return lines


def build_review_report(
    notice: dict[str, Any],
    analysis: dict[str, Any] | None,
    *,
    body: str = "",
    scored: dict[str, Any] | None = None,
    risk: dict[str, Any] | None = None,
    track: dict[str, Any] | None = None,
    assumptions: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Full Claude-parity draft block for company_strategy.review_report."""
    analysis = analysis or {}
    risk = risk or evaluate_rfp_risk_gates(notice, analysis, body=body)
    cost = build_cost_table(notice, analysis, body=body, risk=risk, assumptions=assumptions)
    dual = build_dual_participation(
        scored, risk, cost, notice=notice, analysis=analysis, track=track, body=body
    )

    title = notice.get("title") or (analysis.get("business_card") or {}).get("title") or ""
    org = notice.get("org") or (analysis.get("business_card") or {}).get("org") or ""
    prime_v = dual["prime"]["verdict"]
    supplier_v = dual["supplier"]["verdict"]

    exec_lines = [
        f"{org} '{title}' 검토 초안 — 견적 0건, 원가 전부 임시 가정({cost['assumption_source']}).",
        f"주관 판정: {prime_v}. 공급사 판정: {supplier_v}.",
    ]
    facts = _exec_rfp_facts(notice, analysis, scored, risk)
    if facts:
        exec_lines.append("공고 요약: " + " · ".join(facts) + ".")
    base = next((s for s in cost["scenarios"] if s["id"] == "base"), None)
    if base:
        exec_lines.append(
            f"기준 시나리오 실행원가 {base['cost_million']}백만(VAT 제외 가정), "
            f"예산 100% 매출 {base.get('revenue_million_at_budget')}백만 대비 "
            f"매출총이익 {base.get('gross_million')}백만."
        )
    if cost.get("designated_million_ex_vat"):
        exec_lines.append(
            f"RFP 추출 지정·협약 {cost['designated_million_ex_vat']}백만(VAT 제외 환산)은 고정비로 반영."
        )

    return {
        "banner": "견적 0건 · 원가 전부 임시 가정",
        "assumption_source": cost["assumption_source"],
        "quotes_received": 0,
        "condition_source": "rfp_signals",
        "executive_summary": exec_lines,
        "cost": cost,
        "participation": dual,
        "risks": list(risk.get("stops") or []) + list(risk.get("reviews") or []),
        "source": "bid_cost_engine",
    }
