"""Plan stage 4 strategy draft blocks from structured RFP (no company profile to LLM)."""

from __future__ import annotations

import re
from typing import Any

from .rfp_checks import notice_joint_method, notice_tech_price

_AMBIG_RE = re.compile(r"등\s*$|기타|협의|별도\s*정하|발주처와\s*협의|미정|추후")
_JOINT_FORBID_RE = re.compile(r"공동\s*수급\s*불허|공동수급\s*불가|\(없음\)")
_CREDIT_SIGNAL_RE = re.compile(r"신용\s*(?:평가)?\s*등급|경영\s*상태|신용평가")
_PATENT_RE = re.compile(r"특허")
_UNMET = frozenset({"미확인", "미충족", "UNKNOWN", "unknown", "fail", "FAIL"})


def _iter_gates(scored: dict[str, Any]) -> list[tuple[str, str, str]]:
    out: list[tuple[str, str, str]] = []
    for g in scored.get("gates") or []:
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


def _has_credit_signal(notice: dict[str, Any], analysis: dict[str, Any], scored: dict[str, Any]) -> bool:
    card = analysis.get("business_card") or {}
    chunks: list[str] = []
    for e in card.get("eligibility") or []:
        chunks.append(str(e))
    chunks.append(str(card.get("summary") or ""))
    chunks.append(str(notice.get("title") or ""))
    for _label, _status, detail in _iter_gates(scored):
        chunks.append(detail)
        if "신용" in _label:
            return True
    blob = "\n".join(chunks)
    return bool(_CREDIT_SIGNAL_RE.search(blob))


def build_strategy_draft(
    notice: dict[str, Any],
    analysis: dict[str, Any],
    *,
    scored: dict[str, Any] | None = None,
    track: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Six draft blocks. Code-only from A-layer + score_policy public fields."""
    scored = scored or {}
    track = track or {}
    card = analysis.get("business_card") or {}
    items = list((analysis.get("evaluation") or {}).get("items") or [])
    reqs = list(analysis.get("requirements") or [])
    defects = list(analysis.get("defects") or [])
    outline = analysis.get("outline_constraints") or {}
    ev = analysis.get("evaluation") or {}

    intent: list[str] = []
    title = notice.get("title") or card.get("title") or ""
    if title:
        intent.append(f"공고명: {title}")
    if card.get("purpose"):
        intent.append(str(card["purpose"])[:240])
    elif card.get("summary"):
        intent.append(str(card["summary"])[:240])
    org = notice.get("org") or card.get("org")
    if org:
        intent.append(f"발주처: {org}")
    budget = card.get("budget_eok") or notice.get("budget_eok")
    if budget is not None:
        try:
            b = float(budget)
            budget_s = f"{b:.2f}".rstrip("0").rstrip(".")
        except (TypeError, ValueError):
            budget_s = str(budget)
        intent.append(f"예산 약 {budget_s}억")

    tech, price = notice_tech_price(notice)
    ratio = ev.get("tech_price_ratio") or {}
    if tech is None:
        tech = ratio.get("tech")
    if price is None:
        price = ratio.get("price")
    if tech is not None:
        intent.append(f"기술:가격 {tech}:{price if price is not None else '-'}")

    ps = ev.get("pass_score")
    if ps is not None:
        intent.append(f"적격선 {ps}점")

    joint = notice_joint_method(notice) or card.get("consortium") or analysis.get("consortium_rule")
    if joint:
        intent.append(f"공동수급: {joint}")

    period = card.get("period") or notice.get("period") or card.get("duration")
    if period:
        intent.append(f"사업기간: {period}")

    win_themes: list[str] = []
    if scored.get("solution"):
        win_themes.append(
            f"솔루션 축: {scored['solution']}"
            + (f" ({scored.get('solution_priority')})" if scored.get("solution_priority") else "")
        )
    ranked = sorted(items, key=lambda i: float(i.get("points") or 0), reverse=True)[:5]
    for it in ranked:
        win_themes.append(f"배점 {it.get('points')}: {it.get('name') or it.get('id')}")
    if outline.get("page_limit"):
        win_themes.append(f"분량 제약 {outline['page_limit']}쪽 — 상위 배점 장에 쪽 집중")

    risks: list[str] = []
    for d in defects[:8]:
        if d.get("summary"):
            risks.append(str(d["summary"])[:200])
    for s in list(scored.get("stops") or [])[:6]:
        risks.append(f"참여 저해: {s}")
    if track.get("status") in ("fail", "unknown") and track.get("summary"):
        risks.append(f"실적: {track['summary']}")
    if (analysis.get("checks") or {}).get("truncated"):
        risks.append("긴 본문 절단 — 요구·평가 누락 가능, 원문 재확인")

    questions: list[str] = []
    for r in reqs:
        text = str(r.get("text") or "")
        if len(text) >= 8 and _AMBIG_RE.search(text):
            questions.append(f"{r.get('id') or '?'}: {text[:160]}")
        if len(questions) >= 12:
            break
    cite_fails = (analysis.get("checks") or {}).get("cite_fail_paths") or []
    if cite_fails:
        questions.append(f"인용 불일치 {len(cite_fails)}건 — 원문 위치 확인 필요")
    missing_ids = (analysis.get("checks") or {}).get("req_id_missing") or []
    if missing_ids:
        questions.append("본문 ID 미추출: " + ", ".join(missing_ids[:8]))

    decisions: list[str] = []
    if track.get("status") != "pass":
        decisions.append("실적 충족·공동수급 여부 확정")
    if joint:
        decisions.append(f"공동수급 규정 확인: {joint}")
    if outline.get("page_limit"):
        decisions.append(f"쪽 배분 확정 (상한 {outline['page_limit']})")
    elig = card.get("eligibility")
    gate_elig = any(
        label in ("자격", "인증") or "업종" in detail or "직접생산" in detail
        for label, _st, detail in _iter_gates(scored)
    )
    if elig or gate_elig:
        decisions.append("자격·필수 제출 서류 체크리스트 확정")
    if tech is not None:
        decisions.append(f"기술:가격 {tech}:{price if price is not None else '-'} 배점 전략")

    participation: list[str] = []
    if joint:
        participation.append(f"공고 공동수급: {joint}")
    else:
        participation.append("공동수급 문구 없음 — 단독 가능 여부 원문 확인")
    if _JOINT_FORBID_RE.search(str(joint or "")):
        participation.append("공동수급 불허 가능성 — 단독 제안 전제")
    else:
        participation.append("필요 시 역할 분담(주관/부관) 초안 작성")
    if scored.get("engagement"):
        participation.append(f"사업유형 분류: {scored['engagement']}")

    # Human gates (plan stage 5): cannot confirm while any remain unchecked.
    needs_confirm: list[str] = list(decisions)
    for label, status, detail in _iter_gates(scored):
        if status in _UNMET and detail:
            line = f"{label} {status}: {detail}"[:200]
            if line not in needs_confirm:
                needs_confirm.append(line)
    if track.get("status") != "pass":
        needs_confirm.append("실적증명서·원장 금액·기간·분야 사람 확인")
    elig_texts = [str(x) for x in (card.get("eligibility") or [])]
    if any(_PATENT_RE.search(x) for x in elig_texts) or any(
        _PATENT_RE.search(detail) for _l, _s, detail in _iter_gates(scored)
    ):
        needs_confirm.append("특허 건수·등록번호 사람 확인")
    if _has_credit_signal(notice, analysis, scored):
        needs_confirm.append("신용등급·유효기간 사람 확인")
    # de-dupe preserve order
    seen: set[str] = set()
    needs_uniq: list[str] = []
    for n in needs_confirm:
        if n in seen:
            continue
        seen.add(n)
        needs_uniq.append(n)

    return {
        "intent": intent[:10],
        "win_themes": win_themes[:8],
        "risks": risks[:12],
        "questions": questions[:14],
        "decisions": decisions[:8],
        "participation": participation[:6],
        "needs_confirm": needs_uniq[:12],
        "source": "code",  # structured RFP only; profile never sent to a model here
    }
