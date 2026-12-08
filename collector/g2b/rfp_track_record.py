"""Plan stage 3 / repo Stage 4: RFP 실적 요건 vs 원장·프로필·계약.

원장: collector/config/track_record_ledger.local.json (또는 TRACK_RECORD_LEDGER).
없으면 COMPANY_PROFILE.track_record + contracts.json 으로 폴백.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from .gonogo_policy import _RECORD_RE
from .track_record_ledger import ledger_capacity, ledger_customers, load_ledger

PASS, FAIL, UNKNOWN = "pass", "fail", "unknown"

_YEARS_RE = re.compile(r"최근\s*(\d+)\s*년")
_DOMAIN_RE = re.compile(
    r"(AI|AX|LLM|클라우드|플랫폼|정보화|시스템\s*구축|데이터|보안)[^\n,]{0,20}",
    re.I,
)


_CUMULATIVE_RE = re.compile(r"누적|합계|합산")
_TRACK_SECTION_RE = re.compile(
    r"(?:실적|유사\s*사업|수행\s*실적|계약\s*실적|참가\s*자격|입찰\s*참가)[^\n]{0,400}",
    re.I,
)


def _requirement_texts(
    notice: dict[str, Any],
    analysis: dict[str, Any],
    *,
    body: str = "",
) -> list[str]:
    texts: list[str] = []
    payload = notice.get("payload") or {}
    for key in ("record_limit",):
        v = notice.get(key) or payload.get(key)
        if v and not isinstance(v, bool):
            texts.append(str(v))
    card = analysis.get("business_card") or {}
    elig = card.get("eligibility")
    if isinstance(elig, list):
        texts.extend(str(x) for x in elig if x)
    elif elig:
        texts.append(str(elig))
    for d in analysis.get("defects") or []:
        if d.get("summary") and re.search(r"실적|유사", str(d.get("summary") or "")):
            texts.append(str(d["summary"]))
    # Only requirement rows that look like track-record lines (avoid SW price noise).
    for r in analysis.get("requirements") or []:
        blob = f"{r.get('name') or ''} {r.get('text') or ''}"
        if re.search(r"실적|유사\s*사업|수행\s*실적", blob):
            texts.append(blob)
    for c in card.get("cites") or []:
        q = str(c.get("quote") or "")
        if re.search(r"실적", q):
            texts.append(q)
    # Body: eligibility / 실적 windows only.
    if body:
        for m in _TRACK_SECTION_RE.finditer(body):
            texts.append(m.group(0))
    return texts


def _parse_need(texts: list[str]) -> dict[str, Any]:
    amounts: list[float] = []
    years: int | None = None
    domains: list[str] = []
    cumulative = False
    for t in texts:
        if not t:
            continue
        if _CUMULATIVE_RE.search(t) and re.search(r"실적", t):
            cumulative = True
        for a, b in _RECORD_RE.findall(t):
            amounts.append(float(a or b))
        if "실적" in t:
            m = re.search(r"(\d+(?:\.\d+)?)\s*억", t)
            if m:
                amounts.append(float(m.group(1)))
            ym = _YEARS_RE.search(t)
            if ym:
                years = int(ym.group(1))
            for dm in _DOMAIN_RE.finditer(t):
                tok = dm.group(0).strip()
                if tok and tok not in domains:
                    domains.append(tok[:40])
    return {
        "need_eok": max(amounts) if amounts else None,
        "within_years": years,
        "domains": domains[:6],
        "cumulative": cumulative,
    }


def _need_eok(notice: dict[str, Any], analysis: dict[str, Any]) -> float | None:
    return _parse_need(_requirement_texts(notice, analysis)).get("need_eok")


def _entry_credited(e: dict[str, Any]) -> float:
    amt = float(e.get("amount_eok") or 0)
    share = e.get("share_pct")
    share_f = float(share) / 100.0 if share is not None else 1.0
    return amt * share_f


def _entry_in_window(e: dict[str, Any], within_years: int | None, *, now: datetime | None = None) -> bool:
    if not within_years:
        return True
    now = now or datetime.now()
    cutoff = now - timedelta(days=365 * within_years + 2)
    for key in ("end_date", "signed_date"):
        raw = e.get(key)
        if not raw:
            continue
        try:
            dt = datetime.fromisoformat(str(raw)[:10])
        except ValueError:
            continue
        return dt >= cutoff
    # No dates on entry → cannot prove window.
    return False


_AI_ALIASES = ("ai", "ax", "인공지능", "artificial intelligence", "머신러닝", "딥러닝", "llm")


def _entry_domain_ok(e: dict[str, Any], domains: list[str]) -> bool:
    if not domains:
        return True
    tags = [str(t).lower() for t in (e.get("tags") or [])]
    blob = f"{e.get('title') or ''} {' '.join(tags)}".lower()
    for d in domains:
        dl = d.lower().strip()
        tokens = [t for t in re.split(r"[\s,/]+", dl) if len(t) >= 2][:4]
        if tokens and all(t in blob for t in tokens[:2]):
            return True
        # Short English tokens (ai) — word-ish match, not bare first-2-chars (AIDC≠AI).
        for t in tokens or [dl]:
            if t in _AI_ALIASES or t in ("ai", "ax"):
                if any(a in blob for a in _AI_ALIASES) or re.search(r"(?<![a-z])ai(?![a-z])", blob):
                    return True
            elif len(t) >= 3 and t in blob:
                return True
    return False


def _ledger_entry_judgements(
    ledger: dict[str, Any] | None,
    *,
    need_eok: float | None,
    within_years: int | None,
    domains: list[str],
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if not ledger:
        return out
    for e in ledger.get("entries") or []:
        if not isinstance(e, dict):
            continue
        credited = _entry_credited(e)
        window_ok = _entry_in_window(e, within_years)
        domain_ok = _entry_domain_ok(e, domains)
        amount_ok = need_eok is not None and credited + 1e-9 >= need_eok
        if need_eok is None:
            status = UNKNOWN
        elif amount_ok and window_ok and domain_ok:
            status = PASS
        elif not window_ok or not domain_ok:
            status = FAIL if credited > 0 else UNKNOWN
        else:
            status = FAIL if credited > 0 else UNKNOWN
        out.append(
            {
                "id": e.get("id"),
                "title": e.get("title"),
                "amount_eok": round(credited, 2),
                "window_ok": window_ok,
                "domain_ok": domain_ok,
                "amount_ok": amount_ok,
                "status": status,
            }
        )
    out.sort(key=lambda r: -float(r.get("amount_eok") or 0))
    return out[:12]


def _known_capacity_eok(
    profile: dict[str, Any],
    repo_root: Path,
    *,
    ledger: dict[str, Any] | None = None,
    within_years: int | None = None,
    domains: list[str] | None = None,
    cumulative: bool = False,
) -> tuple[float, list[dict[str, Any]], str]:
    """Capacity from qualifying ledger entries (preferred) + profile + contracts.

    Single: max credited among qualifying rows. Cumulative: sum of those rows.
    """
    ledger = ledger if ledger is not None else load_ledger(repo_root)
    domains = domains or []
    if ledger:
        best = 0.0
        total = 0.0
        sources: list[dict[str, Any]] = []
        for e in ledger.get("entries") or []:
            if not isinstance(e, dict):
                continue
            if not _entry_in_window(e, within_years):
                continue
            if not _entry_domain_ok(e, domains):
                continue
            credited = _entry_credited(e)
            if credited <= 0:
                continue
            sources.append(
                {
                    "kind": "ledger",
                    "amount_eok": round(credited, 2),
                    "title": e.get("title"),
                    "customer": e.get("customer"),
                    "id": e.get("id"),
                }
            )
            best = max(best, credited)
            total += credited
        if ledger.get("entries"):
            # Ledger present: do not fall back to raw profile max for the verdict amount.
            sources.sort(key=lambda r: -float(r.get("amount_eok") or 0))
            return (total if cumulative else best), sources[:8], "ledger"

    known = 0.0
    sources = []
    mode = "profile+contracts"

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
    *,
    body: str = "",
) -> dict[str, Any]:
    parsed = _parse_need(_requirement_texts(notice, analysis, body=body))
    need = parsed.get("need_eok")
    within_years = parsed.get("within_years")
    domains = list(parsed.get("domains") or [])
    cumulative = bool(parsed.get("cumulative"))
    ledger = load_ledger(repo_root)
    known, sources, mode = _known_capacity_eok(
        profile,
        repo_root,
        ledger=ledger,
        within_years=within_years,
        domains=domains,
        cumulative=cumulative,
    )
    judgements = _ledger_entry_judgements(
        ledger, need_eok=need, within_years=within_years, domains=domains
    )
    customers = list((profile.get("track_record") or {}).get("own_customers") or [])
    customers = list(dict.fromkeys([*ledger_customers(ledger), *customers]))
    org = notice.get("org") or ""
    own_customer = any(c and str(c) in org for c in customers) or any(
        org and org in str(c) for c in customers
    )

    any_pass = any(j.get("status") == PASS for j in judgements)

    if need is None:
        status = UNKNOWN
        summary = "실적 금액 요건을 본문·공고에서 확정하지 못함"
        if notice.get("record_limit") or (notice.get("payload") or {}).get("record_limit"):
            summary = "실적 제한 문구 있음 — 금액 파싱 실패, 원문 확인"
    elif judgements and any_pass:
        status = PASS
        summary = f"요건 {need:g}억 — 원장 건별 충족"
        if within_years:
            summary += f" (최근 {within_years}년)"
    elif known <= 0 and mode == "ledger":
        status = FAIL if need else UNKNOWN
        summary = f"요건 {need:g}억 — 원장에 기간·분야 조건에 맞는 실적 없음"
    elif known <= 0:
        status = UNKNOWN
        summary = f"요건 {need:g}억 — 원장·프로필·계약 실적 미등록"
    elif need <= known and not within_years and not domains:
        status = PASS
        summary = f"요건 {need:g}억 ≤ 보유 최대 {known:g}억"
    elif need <= known and (within_years or domains) and mode == "ledger":
        # Capacity on ledger after filters, or only non-qualifying rows remain.
        if known + 1e-9 >= need:
            status = PASS
            summary = f"요건 {need:g}억 ≤ 조건 충족 실적 {known:g}억"
            if within_years:
                summary += f" (최근 {within_years}년)"
        else:
            status = FAIL
            summary = f"요건 {need:g}억 — 기간·분야 조건에 맞는 실적 없음"
    elif need <= known:
        # Profile/contracts path cannot verify year/domain — pass with caveat.
        status = PASS
        summary = f"요건 {need:g}억 ≤ 보유 최대 {known:g}억"
        if within_years or domains:
            summary += " (기간·분야는 원장 없어 미검증)"
    else:
        hard = mode == "ledger" or (profile.get("track_record") or {}).get("non_g2b_amounts_eok") is not None
        status = FAIL if hard else UNKNOWN
        summary = f"요건 {need:g}억 > 보유 최대 {known:g}억"

    note = (
        "실적 원장 건별 대조 (금액·기간·분야)"
        if mode == "ledger"
        else "원장 없음 — 프로필·계약 폴백. 로컬 track_record_ledger.local.json 또는 TRACK_RECORD_LEDGER 사용"
    )

    return {
        "source": mode,
        "status": status,
        "need_eok": need,
        "within_years": within_years,
        "domains": domains,
        "known_eok": known if known > 0 else None,
        "own_customer": own_customer,
        "summary": summary,
        "sources": sources[:6],
        "entries": judgements,
        "note": note,
    }
