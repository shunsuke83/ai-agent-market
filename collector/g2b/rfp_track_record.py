"""Stage 4: RFP 실적 요건 vs 원장·프로필·계약.

원장: collector/config/track_record_ledger.local.json (또는 TRACK_RECORD_LEDGER).
없으면 COMPANY_PROFILE.track_record + contracts.json 으로 폴백.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .gonogo_policy import _RECORD_RE
from .track_record_ledger import ledger_capacity, ledger_customers, load_ledger

PASS, FAIL, UNKNOWN = "pass", "fail", "unknown"


def _need_eok(notice: dict[str, Any], analysis: dict[str, Any]) -> float | None:
    """Best-effort 실적 요건(억) from notice record_limit, RFP quotes, summary text."""
    texts: list[str] = []
    payload = notice.get("payload") or {}
    for key in ("record_limit",):
        v = notice.get(key) or payload.get(key)
        if v:
            texts.append(str(v))
    for d in analysis.get("defects") or []:
        if d.get("summary"):
            texts.append(str(d["summary"]))
    for r in (analysis.get("requirements") or [])[:30]:
        texts.append(str(r.get("text") or r.get("name") or ""))
    # business card / cites
    for c in (analysis.get("business_card") or {}).get("cites") or []:
        texts.append(str(c.get("quote") or ""))

    amounts: list[float] = []
    for t in texts:
        for a, b in _RECORD_RE.findall(t):
            amounts.append(float(a or b))
        m = re.search(r"(\d+(?:\.\d+)?)\s*억", t)
        if m and "실적" in t:
            amounts.append(float(m.group(1)))
    if amounts:
        return max(amounts)
    return None


def _known_capacity_eok(
    profile: dict[str, Any],
    repo_root: Path,
    *,
    ledger: dict[str, Any] | None = None,
) -> tuple[float, list[dict[str, Any]], str]:
    """Max known from ledger (preferred) + profile + contracts."""
    ledger = ledger if ledger is not None else load_ledger(repo_root)
    led_best, led_sources = ledger_capacity(ledger)
    known = led_best
    sources: list[dict[str, Any]] = list(led_sources)
    mode = "ledger" if led_best > 0 else "profile+contracts"

    record = profile.get("track_record") or {}
    company = profile.get("company") or {}
    largest = float(record.get("largest_g2b_contract_eok") or 0)
    outside = record.get("non_g2b_amounts_eok")
    if largest:
        sources.append({"kind": "profile_g2b", "amount_eok": largest})
        known = max(known, largest)
    if outside:
        sources.append({"kind": "profile_non_g2b", "amount_eok": float(outside)})
        known = max(known, float(outside))

    try:
        from .plans import load_contracts

        bizno = re.sub(r"\D", "", str(company.get("bizno") or ""))
        names = {str(company.get("name") or "").strip()}
        names |= {str(a).strip() for a in (company.get("aliases") or []) if a}
        names.discard("")
        best = 0.0
        best_title = None
        for c in load_contracts(repo_root):
            amt = float(c.get("amount_eok") or 0)
            if amt <= 0:
                continue
            for f in c.get("firms") or []:
                fb = re.sub(r"\D", "", str(f.get("bizno") or ""))
                fn = str(f.get("name") or "").strip()
                if (bizno and fb == bizno) or (fn and fn in names):
                    share = f.get("share")
                    share_f = (
                        float(share) / 100.0
                        if share is not None
                        else (1.0 if len(c.get("firms") or []) <= 1 else 0.0)
                    )
                    credited = amt * share_f
                    if credited > best:
                        best = credited
                        best_title = c.get("title") or c.get("contract_no")
        if best > 0:
            sources.append({"kind": "contract", "amount_eok": round(best, 2), "title": best_title})
            known = max(known, best)
    except Exception:  # noqa: BLE001
        pass

    return known, sources, mode


def build_track_record_check(
    notice: dict[str, Any],
    analysis: dict[str, Any],
    profile: dict[str, Any],
    repo_root: Path,
) -> dict[str, Any]:
    need = _need_eok(notice, analysis)
    ledger = load_ledger(repo_root)
    known, sources, mode = _known_capacity_eok(profile, repo_root, ledger=ledger)
    customers = list((profile.get("track_record") or {}).get("own_customers") or [])
    customers = list(dict.fromkeys([*ledger_customers(ledger), *customers]))
    org = notice.get("org") or ""
    own_customer = any(c and str(c) in org for c in customers) or any(
        org and org in str(c) for c in customers
    )

    if need is None:
        status = UNKNOWN
        summary = "실적 금액 요건을 본문·공고에서 확정하지 못함"
        if notice.get("record_limit") or (notice.get("payload") or {}).get("record_limit"):
            summary = "실적 제한 문구 있음 — 금액 파싱 실패, 원문 확인"
    elif known <= 0:
        status = UNKNOWN
        summary = f"요건 {need:g}억 — 원장·프로필·계약 실적 미등록"
    elif need <= known:
        status = PASS
        summary = f"요건 {need:g}억 ≤ 보유 최대 {known:g}억"
    else:
        # Ledger or explicit non_g2b makes a hard fail; profile-only gap stays unknown.
        hard = mode == "ledger" or (profile.get("track_record") or {}).get("non_g2b_amounts_eok") is not None
        status = FAIL if hard else UNKNOWN
        summary = f"요건 {need:g}억 > 보유 최대 {known:g}억"

    note = (
        "실적 원장(track_record_ledger) 우선 · 없으면 profile.track_record + contracts.json"
        if mode == "ledger"
        else "원장 없음 — COMPANY_PROFILE.track_record + contracts.json 대조. "
        "작성: collector/config/track_record_ledger.example.json → *.local.json"
    )

    return {
        "source": mode,
        "status": status,
        "need_eok": need,
        "known_eok": known if known > 0 else None,
        "own_customer": own_customer,
        "summary": summary,
        "sources": sources[:6],
        "note": note,
    }
