"""Claude-parity bid cost + dual participation draft (no human inputs required).

Uses RFP fixed designated spend when available, otherwise residual SW assumptions.
Every figure is tagged as temporary assumption except RFP-confirmed designated lines.
"""

from __future__ import annotations

from typing import Any

from .bid_cost_assumptions import REF_BUDGET_EOK, load_assumptions
from .gonogo_policy import GO, NO_GO, REVIEW
from .rfp_risk_gates import evaluate_rfp_risk_gates

SCENARIOS = ("optimistic", "base", "pessimistic")
SCENARIO_KO = {"optimistic": "낙관", "base": "기준", "pessimistic": "비관"}

# Supplier draft verdict (not a list fit value).
CONDITIONAL_GO = "CONDITIONAL-GO"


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
        line_defs.append(
            {
                "id": "assumed_sw_residual",
                "label": "가정 SW·파트너 잔여(미분해)",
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


def _gate_unknown_info_comm(scored: dict[str, Any] | None, risk: dict[str, Any]) -> bool:
    for g in (scored or {}).get("gates") or []:
        if isinstance(g, (list, tuple)) and len(g) >= 3:
            detail = str(g[2])
            if "0036" in detail or "정보통신" in detail:
                if str(g[1]) in ("미확인", "UNKNOWN", "unknown"):
                    return True
        elif isinstance(g, dict):
            detail = str(g.get("detail") or "")
            if "0036" in detail or "정보통신" in detail:
                st = str(g.get("status") or "")
                if st in ("미확인", "UNKNOWN", "unknown"):
                    return True
    blob = " ".join(list(risk.get("reviews") or []) + list(risk.get("stops") or []))
    return "0036" in blob or "정보통신공사업" in blob


def build_dual_participation(
    scored: dict[str, Any] | None,
    risk: dict[str, Any],
    cost: dict[str, Any],
) -> dict[str, Any]:
    """Prime vs supplier verdicts. Draft conditions start unmet."""
    scored = scored or {}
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
    prime_conditions = [
        {
            "id": "info_comm_0036",
            "label": "정보통신공사업(0036) 나라장터 등록 확인 또는 마감 전일 등록 확실",
            "status": "unmet",
        },
        {
            "id": "partner_quotes",
            "label": "지정·파트너 SW 서면 견적·공급·기술지원 확약(배타 조건 없음)",
            "status": "unmet",
        },
        {
            "id": "staffing_cap",
            "label": f"실명 인력표로 투입 {mm_cap:g} M/M 이하",
            "status": "unmet",
        },
        {
            "id": "margin_exception",
            "label": f"경영진이 매출총이익률 {margin_pct}% 예외·최대 손실 한도 승인",
            "status": "unmet",
        },
        {
            "id": "payment_terms",
            "label": "선금 청구 가능 또는 공급사 동시 지급 조건 확보",
            "status": "unmet",
        },
    ]

    supplier_conditions = [
        {
            "id": "prime_outreach",
            "label": "유력 주관사 1–2곳에 자사 솔루션 공급 제안(독립 견적)",
            "status": "unmet",
        },
        {
            "id": "quote_floor",
            "label": "견적 하한·범위를 제품 영역에 한정(공수 상한 준수)",
            "status": "unmet",
        },
        {
            "id": "perf_evidence",
            "label": "요구 환경에서 모델·응답시간 실측치 확보",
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

    return {
        "prime": {
            "verdict": prime_verdict,
            "label": "주관사(단독·컨소시엄 대표)",
            "reasons": prime_reasons[:10],
            "reopen_note": "아래 5개 조건이 마감 14일 전까지 모두 충족되면 주관 안을 재판정",
            "conditions": prime_conditions,
            "gross_note": gross_note or None,
        },
        "supplier": {
            "verdict": CONDITIONAL_GO,
            "label": "솔루션 공급사",
            "reasons": [
                "자격(업종) 부담이 주관 대비 낮음",
                "자사 제품 영역에 범위 한정 가능",
                "조건 충족 전제 — 현재 전부 미확인",
            ],
            "conditions": supplier_conditions,
            "note": "조건이 모두 확인되면 CONDITIONAL GO. 초안 시점 체크는 없음.",
        },
    }


def build_review_report(
    notice: dict[str, Any],
    analysis: dict[str, Any] | None,
    *,
    body: str = "",
    scored: dict[str, Any] | None = None,
    risk: dict[str, Any] | None = None,
    assumptions: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Full Claude-parity draft block for company_strategy.review_report."""
    analysis = analysis or {}
    risk = risk or evaluate_rfp_risk_gates(notice, analysis, body=body)
    cost = build_cost_table(notice, analysis, body=body, risk=risk, assumptions=assumptions)
    dual = build_dual_participation(scored, risk, cost)

    title = notice.get("title") or (analysis.get("business_card") or {}).get("title") or ""
    org = notice.get("org") or (analysis.get("business_card") or {}).get("org") or ""
    prime_v = dual["prime"]["verdict"]
    supplier_v = dual["supplier"]["verdict"]

    exec_lines = [
        f"{org} '{title}' 검토 초안 — 견적 0건, 원가 전부 임시 가정({cost['assumption_source']}).",
        f"주관 판정: {prime_v}. 공급사 판정: {supplier_v}.",
    ]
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
        "executive_summary": exec_lines,
        "cost": cost,
        "participation": dual,
        "risks": list(risk.get("stops") or []) + list(risk.get("reviews") or []),
        "source": "bid_cost_engine",
    }
