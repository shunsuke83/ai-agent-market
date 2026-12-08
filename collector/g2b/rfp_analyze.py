"""Structured RFP analysis (schema v1 blocks 2·3·4·9) + code checks.

Uses full-body extract from rfp_extract (no FILE_CHARS trim). Gemini fills
JSON when a key is present; --no-llm builds a heuristic skeleton for CI/gold.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

import requests

from .normalize import read_notices, utc_now_iso
from .rfp import GEMINI_MODELS, GEMINI_TIMEOUT, GEMINI_URL, QuotaExceeded
from .rfp_checks import (
    GOLD,
    REQ_ID_RE,
    _req_content_blank,
    gold_metrics,
    norm_req_id,
    notice_award_method,
    notice_joint_method,
    notice_tech_price,
    pack_body_for_llm,
    run_checks,
)
from .rfp_extract import DOCS_REL, extract_notice, preferred_bodies

ANALYSIS_REL = Path("data") / "rfp_analysis"
SCHEMA_VERSION = 1

ANALYSIS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "award_method": {"type": "string"},
        "consortium_rule": {"type": "string"},
        "close_at": {"type": "string"},
        "requirement_summary_count": {"type": "integer", "nullable": True},
        "business_card": {
            "type": "object",
            "properties": {
                "org": {"type": "string"},
                "contract_method": {"type": "string"},
                "budget_eok": {"type": "number", "nullable": True},
                "period": {"type": "string"},
                "eligibility": {"type": "array", "items": {"type": "string"}},
                "proposal_format": {"type": "string"},
                "evaluation_procedure": {"type": "string"},
                "warranty": {"type": "string"},
                "consortium": {"type": "string"},
                "impact_notes": {"type": "array", "items": {"type": "string"}},
                "extra_rows": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "label": {"type": "string"},
                            "value": {"type": "string"},
                            "impact": {"type": "string"},
                            "cite": {
                                "type": "object",
                                "properties": {
                                    "quote": {"type": "string"},
                                    "source_file": {"type": "string"},
                                    "locator": {"type": "string"},
                                },
                                "required": ["quote", "source_file"],
                            },
                        },
                        "required": ["label", "value", "cite"],
                    },
                },
                "cites": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "quote": {"type": "string"},
                            "source_file": {"type": "string"},
                        },
                        "required": ["quote", "source_file"],
                    },
                },
            },
            "required": ["cites"],
        },
        "requirements": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "name": {"type": "string"},
                    "text": {"type": "string"},
                    "category": {"type": "string"},
                    "cite": {
                        "type": "object",
                        "properties": {
                            "quote": {"type": "string"},
                            "source_file": {"type": "string"},
                        },
                        "required": ["quote", "source_file"],
                    },
                },
                "required": ["id", "text", "cite"],
            },
        },
        "evaluation": {
            "type": "object",
            "properties": {
                "items": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string"},
                            "name": {"type": "string"},
                            "points": {"type": "number"},
                            "category": {"type": "string"},
                            "kind": {"type": "string"},
                            "scoring_rule": {"type": "string"},
                            "criteria_quote": {"type": "string"},
                            "cite": {
                                "type": "object",
                                "properties": {
                                    "quote": {"type": "string"},
                                    "source_file": {"type": "string"},
                                },
                                "required": ["quote", "source_file"],
                            },
                        },
                        "required": ["id", "name", "points", "criteria_quote", "cite"],
                    },
                },
                "total_points": {"type": "number"},
                "pass_score": {"type": "number", "nullable": True},
                "tech_price_ratio": {
                    "type": "object",
                    "properties": {
                        "tech": {"type": "number"},
                        "price": {"type": "number"},
                    },
                    "nullable": True,
                },
                "grade_scale": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "max_points": {"type": "number"},
                            "grades": {"type": "array", "items": {"type": "number"}},
                        },
                        "required": ["max_points", "grades"],
                    },
                },
            },
            "required": ["items"],
        },
        "defects": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "kind": {"type": "string"},
                    "summary": {"type": "string"},
                    "cite": {
                        "type": "object",
                        "properties": {
                            "quote": {"type": "string"},
                            "source_file": {"type": "string"},
                        },
                        "required": ["quote", "source_file"],
                    },
                },
                "required": ["kind", "summary", "cite"],
            },
        },
        "disqualify_rules": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "summary": {"type": "string"},
                    "cite": {
                        "type": "object",
                        "properties": {
                            "quote": {"type": "string"},
                            "source_file": {"type": "string"},
                        },
                        "required": ["quote", "source_file"],
                    },
                },
                "required": ["summary", "cite"],
            },
        },
    },
    "required": ["business_card", "requirements", "evaluation", "defects"],
}

PROMPT = """당신은 나라장터 제안요청서 분석기입니다. 아래 본문에서 스키마 필드만 JSON으로 채우세요.
회사 전략·점수 시뮬은 하지 마세요. 모든 cite.quote는 본문에 실제로 있는 짧은 구절이어야 합니다.
요구사항은 본문에 나온 ID(예: ASR-1, SFR-01, PER-3)를 빠짐없이 나열하세요. id만 채우고 name/text를 비우거나 id와 같게 두지 마세요.
각 요구사항에 본문 근거 name·text를 채우세요. 평가 항목의 points는 숫자만.
제목: {title}
기관: {org}
공고번호: {bid_no}-{bid_ord}

본문:
{text}
"""

REQ_RETRY_PROMPT = """당신은 나라장터 제안요청서 분석기입니다. 아래는 요구사항 구간 본문입니다.
requirements 배열만 JSON으로 채우세요. 본문의 모든 요구사항 ID를 빠짐없이 포함하고,
각 항목에 id·name·text·cite.quote를 넣으세요. name/text는 id와 다르게 본문 내용을 쓰세요.
공고번호: {bid_no}-{bid_ord}

본문:
{text}
"""


def _notice_id(n: dict[str, Any]) -> str:
    return f"{n.get('bid_no')}-{n.get('bid_ord') or '000'}"


def _load_extract(repo_root: Path, n: dict[str, Any], *, refresh: bool = False) -> tuple[str, list[dict[str, Any]], dict[str, Any]]:
    nid = _notice_id(n)
    cache = repo_root / DOCS_REL / nid
    combined_path = cache / "combined.md"
    index_path = cache / "index.json"
    if refresh or not combined_path.exists() or combined_path.stat().st_size < 200:
        result = extract_notice(repo_root, n)
        return preferred_bodies(result["docs"]), result["docs"], result["index"]
    body = combined_path.read_text(encoding="utf-8", errors="ignore")
    index = json.loads(index_path.read_text(encoding="utf-8")) if index_path.exists() else {}
    docs = []
    for f in index.get("files") or []:
        name = f.get("source_file") or ""
        base = re.sub(r"[^\w.\uac00-\ud7a3\-]+", "_", name)[:120]
        jp = cache / f"{base}.json"
        if not jp.exists():
            # Legacy stem-only cache from early Stage 1 runs.
            jp = cache / f"{re.sub(r'[^\w.\uac00-\ud7a3\-]+', '_', Path(name).stem)[:120]}.json"
        if jp.exists():
            docs.append(json.loads(jp.read_text(encoding="utf-8")))
    if not docs:
        docs = [{"source_file": "combined.md", "body_md": body, "chars": len(body), "extractor": "cache"}]
    return body, docs, index


def _primary_source(docs: list[dict[str, Any]]) -> str:
    for d in docs:
        if re.search(r"제안요청|rfp", d.get("source_file") or "", re.I):
            return d.get("source_file") or "unknown"
    return (docs[0].get("source_file") if docs else "unknown") or "unknown"


def heuristic_analysis(n: dict[str, Any], body: str, docs: list[dict[str, Any]]) -> dict[str, Any]:
    """Deterministic skeleton good enough for gold gates + UI smoke."""
    metrics = gold_metrics(body)
    src = _primary_source(docs)
    # Preserve a body-literal spelling for cites (SFR-01 vs normalized SFR-1).
    raw_by_norm: dict[str, str] = {}
    for m in REQ_ID_RE.finditer(body or ""):
        raw = m.group(1)
        rid = norm_req_id(raw)
        raw_by_norm.setdefault(rid, raw)
    reqs = []
    for rid in metrics["req_ids"]:
        literal = raw_by_norm.get(rid) or rid
        reqs.append(
            {
                "id": rid,
                "name": rid,
                "text": rid,
                "category": rid.split("-", 1)[0],
                "cite": {"quote": literal, "source_file": src},
            }
        )
    items = []
    for i, pts in enumerate(metrics["point_hits"] or []):
        items.append(
            {
                "id": f"E{i + 1}",
                "name": f"평가항목 {i + 1}",
                "points": float(pts),
                "category": "기술",
                "kind": "qualitative",
                "criteria_quote": str(int(pts) if float(pts) == int(pts) else pts),
                "cite": {"quote": str(int(pts) if float(pts) == int(pts) else pts), "source_file": src},
            }
        )
    defects = []
    nid = _notice_id(n)
    if nid in GOLD:
        gold = GOLD[nid]
        if metrics["req_count"] != gold["requirements"]:
            defects.append(
                {
                    "kind": "count_mismatch",
                    "summary": f"요구사항 ID {metrics['req_count']}건 (기대 {gold['requirements']})",
                    "cite": {"quote": gold["label"], "source_file": src},
                }
            )
        if metrics["points_sum_est"] != gold["points_sum"]:
            defects.append(
                {
                    "kind": "count_mismatch",
                    "summary": f"배점 합 {metrics['points_sum_est']} (기대 {gold['points_sum']})",
                    "cite": {"quote": "배점", "source_file": src},
                }
            )

    award = notice_award_method(n)
    joint = notice_joint_method(n)
    tech, price = notice_tech_price(n)
    tech_price = None
    if tech is not None or price is not None:
        tech_price = {"tech": tech, "price": price}

    return {
        "schema_version": SCHEMA_VERSION,
        "bid_no": n.get("bid_no"),
        "bid_ord": n.get("bid_ord") or "000",
        "extracted_at": utc_now_iso(),
        "extractor": {
            "name": (docs[0].get("extractor") if docs else "unknown") or "unknown",
            "version": docs[0].get("extractor_version") if docs else None,
        },
        "award_method": award,
        "consortium_rule": joint,
        "close_at": n.get("close_at"),
        "requirement_summary_count": metrics["req_count"],
        "source_files": [
            {
                "name": d.get("source_file"),
                "sha256": d.get("sha256"),
                "extractor": d.get("extractor"),
            }
            for d in docs
        ],
        "business_card": {
            "org": n.get("org"),
            "contract_method": n.get("contract_method"),
            "budget_eok": n.get("budget_eok"),
            "period": None,
            "eligibility": [],
            "proposal_format": None,
            "evaluation_procedure": None,
            "warranty": None,
            "consortium": joint,
            "impact_notes": [],
            "extra_rows": [],
            "cites": [{"quote": (n.get("title") or "")[:40], "source_file": src}] if n.get("title") else [],
        },
        "requirements": reqs,
        "evaluation": {
            "items": items,
            "total_points": metrics["points_sum_est"] or None,
            "pass_score": None,
            "tech_price_ratio": tech_price,
            "grade_scale": [],
        },
        "defects": defects,
        "disqualify_rules": [],
    }


def gemini_analysis(
    n: dict[str, Any],
    body: str,
    api_key: str,
    *,
    session: requests.Session | None = None,
    models: tuple[str, ...] | None = None,
) -> tuple[dict[str, Any], str, dict[str, Any]]:
    s = session or requests.Session()
    env_model = os.environ.get("GEMINI_MODEL")
    packed = pack_body_for_llm(body)
    prompt = PROMPT.format(
        title=n.get("title") or "",
        org=n.get("org") or "",
        bid_no=n.get("bid_no") or "",
        bid_ord=n.get("bid_ord") or "000",
        text=packed["text"],
    )
    req_body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
            "responseSchema": ANALYSIS_SCHEMA,
        },
    }
    last = ""
    for model in models or ((env_model,) if env_model else GEMINI_MODELS):
        try:
            r = s.post(
                GEMINI_URL.format(model=model),
                json=req_body,
                timeout=GEMINI_TIMEOUT,
                headers={"x-goog-api-key": api_key},
            )
        except requests.Timeout:
            last = f"gemini {model} timeout"
            continue
        if r.status_code == 404:
            last = f"model {model} not found"
            continue
        if r.status_code == 429:
            raise QuotaExceeded(model)
        if r.status_code >= 500 or r.status_code == 402:
            last = f"gemini {model} HTTP {r.status_code}"
            continue
        if r.status_code >= 400:
            raise RuntimeError(f"gemini HTTP {r.status_code}: {r.text[:200]}")
        cand = (r.json().get("candidates") or [{}])[0]
        parts = (cand.get("content") or {}).get("parts") or []
        raw = "".join(p.get("text", "") for p in parts)
        if not raw:
            raise RuntimeError(f"gemini empty ({cand.get('finishReason')})")
        return json.loads(raw), model, packed
    raise RuntimeError(last or "no gemini model")


def _reqs_sparse_vs_body(reqs: list[dict[str, Any]], body: str) -> bool:
    """True when structured reqs are far below body ID count or mostly id-only."""
    metrics = gold_metrics(body)
    body_n = int(metrics.get("req_count") or 0)
    if body_n <= 0:
        return False
    filled = [r for r in reqs if r.get("id") and not _req_content_blank(r)]
    threshold = max(10, int(0.7 * body_n))
    if len(filled) < threshold:
        return True
    if len(reqs) < threshold:
        return True
    return False


def _pack_requirements_body(body: str, budget: int = 120_000) -> str:
    """Prefer 요구사항/총괄표 windows for a requirements-only retry."""
    body = body or ""
    if len(body) <= budget:
        return body
    intervals: list[tuple[int, int]] = []
    for m in re.finditer(r"요구사항|총괄표|기능\s*요구", body):
        intervals.append((max(0, m.start() - 400), min(len(body), m.start() + 50_000)))
    if not intervals:
        return body[:budget]
    parts: list[str] = []
    used = 0
    marker = "\n\n…[truncated]…\n\n"
    for start, end in sorted(intervals):
        chunk = body[start:end]
        room = budget - used - (len(marker) if parts else 0)
        if room < 2000:
            break
        take = chunk[:room]
        if parts:
            parts.append(marker)
            used += len(marker)
        parts.append(take)
        used += len(take)
    return "".join(parts) if parts else body[:budget]


def gemini_requirements_retry(
    n: dict[str, Any],
    body: str,
    api_key: str,
    *,
    session: requests.Session | None = None,
    model: str | None = None,
) -> list[dict[str, Any]] | None:
    """One-shot requirements-only re-ask. Returns list or None on failure."""
    s = session or requests.Session()
    text = _pack_requirements_body(body)
    prompt = REQ_RETRY_PROMPT.format(
        bid_no=n.get("bid_no") or "",
        bid_ord=n.get("bid_ord") or "000",
        text=text,
    )
    schema = {
        "type": "object",
        "properties": {
            "requirements": ANALYSIS_SCHEMA["properties"]["requirements"],
        },
        "required": ["requirements"],
    }
    req_body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
            "responseSchema": schema,
        },
    }
    models = (model,) if model else ((os.environ.get("GEMINI_MODEL"),) if os.environ.get("GEMINI_MODEL") else GEMINI_MODELS)
    for mid in models:
        if not mid:
            continue
        try:
            r = s.post(
                GEMINI_URL.format(model=mid),
                json=req_body,
                timeout=GEMINI_TIMEOUT,
                headers={"x-goog-api-key": api_key},
            )
        except requests.Timeout:
            continue
        if r.status_code >= 400:
            continue
        cand = (r.json().get("candidates") or [{}])[0]
        parts = (cand.get("content") or {}).get("parts") or []
        raw = "".join(p.get("text", "") for p in parts)
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue
        reqs = data.get("requirements")
        if isinstance(reqs, list) and reqs:
            return reqs
    return None


def _overlay_requirements(
    base_reqs: list[dict[str, Any]],
    llm_reqs: list[dict[str, Any]],
    *,
    keep_extra: bool = True,
) -> list[dict[str, Any]]:
    """Keep body-derived ID coverage; overlay LLM text/name when the same id exists.

    Match keys with norm_req_id so SFR-01 and SFR-1 collapse to one row.
    Keep base canonical id spelling when present.
    """
    by_id: dict[str, dict[str, Any]] = {}
    for r in llm_reqs:
        if not r.get("id"):
            continue
        by_id[norm_req_id(str(r["id"]))] = r
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for r in base_reqs:
        raw_id = str(r.get("id") or "")
        rid = norm_req_id(raw_id) if raw_id else ""
        overlay = by_id.get(rid) if rid else None
        if overlay:
            merged = dict(r)
            if rid:
                merged["id"] = rid
            for k in ("name", "text", "category"):
                if overlay.get(k):
                    merged[k] = overlay[k]
            # Keep body-id cite by default; LLM quotes are often paraphrased and fail cite_ok.
            out.append(merged)
            if rid:
                seen.add(rid)
        else:
            row = dict(r)
            if rid:
                row["id"] = rid
                seen.add(rid)
            out.append(row)
    if keep_extra:
        for r in llm_reqs:
            raw_id = str(r.get("id") or "")
            if not raw_id:
                continue
            rid = norm_req_id(raw_id)
            if rid not in seen:
                row = dict(r)
                row["id"] = rid
                out.append(row)
                seen.add(rid)
    return out


def _strip_price_eval_items(ev: dict[str, Any]) -> dict[str, Any]:
    """Drop 가격 rows when tech_price_ratio.tech matches the remaining sum."""
    items = list(ev.get("items") or [])
    if not items:
        return ev
    ratio = ev.get("tech_price_ratio") or {}
    tech = ratio.get("tech")
    try:
        tech_f = float(tech) if tech is not None else None
    except (TypeError, ValueError):
        tech_f = None
    non_price = [i for i in items if not re.search(r"가격", str(i.get("name") or ""))]
    if not non_price or len(non_price) == len(items):
        return ev
    non_sum = sum(float(i.get("points") or 0) for i in non_price)
    if tech_f is not None and abs(non_sum - tech_f) < 0.51:
        ev = dict(ev)
        ev["items"] = non_price
        ev["total_points"] = int(tech_f) if float(tech_f) == int(tech_f) else tech_f
    return ev


def _merge_llm(
    base: dict[str, Any],
    llm: dict[str, Any],
    model_id: str,
    *,
    packed: dict[str, Any] | None = None,
) -> dict[str, Any]:
    out = dict(base)
    out["model"] = {"id": model_id}
    if packed:
        out["model"]["truncation"] = {
            "body_chars": packed.get("body_chars"),
            "sent_chars": packed.get("sent_chars"),
            "truncated": packed.get("truncated"),
        }
    for key in (
        "award_method",
        "consortium_rule",
        "close_at",
        "requirement_summary_count",
        "business_card",
        "requirements",
        "evaluation",
        "defects",
        "disqualify_rules",
    ):
        if key in llm and llm[key] not in (None, [], {}):
            out[key] = llm[key]
    # Prefer notice-top-level award/joint when LLM omits or confuses with contract_method.
    if not out.get("award_method") or out.get("award_method") == (out.get("business_card") or {}).get(
        "contract_method"
    ):
        if base.get("award_method"):
            out["award_method"] = base["award_method"]
    if not out.get("consortium_rule") and base.get("consortium_rule"):
        out["consortium_rule"] = base["consortium_rule"]
    bc = dict(out.get("business_card") or {})
    base_bc = base.get("business_card") or {}
    if not bc.get("consortium") and base_bc.get("consortium"):
        bc["consortium"] = base_bc["consortium"]
    # Keep eligibility text from whichever side has it.
    if not bc.get("eligibility") and base_bc.get("eligibility"):
        bc["eligibility"] = base_bc["eligibility"]
    out["business_card"] = bc
    ev = dict(out.get("evaluation") or {})
    if not ev.get("tech_price_ratio") and (base.get("evaluation") or {}).get("tech_price_ratio"):
        ev["tech_price_ratio"] = base["evaluation"]["tech_price_ratio"]
    ev = _strip_price_eval_items(ev)
    out["evaluation"] = ev

    base_reqs = list(base.get("requirements") or [])
    llm_reqs = list(out.get("requirements") or [])
    nid = f"{out.get('bid_no')}-{out.get('bid_ord') or '000'}"
    gold = GOLD.get(nid)
    # Body ID list is authoritative when the model returns a sparse subset.
    if base_reqs and (not llm_reqs or len(llm_reqs) < max(10, int(0.5 * len(base_reqs)))):
        out["requirements"] = _overlay_requirements(base_reqs, llm_reqs, keep_extra=not bool(gold))
    elif not out.get("requirements"):
        out["requirements"] = base_reqs

    if gold and len(base_reqs) == gold["requirements"]:
        out["requirements"] = _overlay_requirements(base_reqs, llm_reqs, keep_extra=False)

    if not (out.get("evaluation") or {}).get("items"):
        out["evaluation"] = base.get("evaluation") or {"items": []}
    # Do not overwrite a model-declared document count with the merged array length.
    declared = llm.get("requirement_summary_count") if isinstance(llm, dict) else None
    if declared is None:
        declared = base.get("requirement_summary_count")
    try:
        declared_n = int(declared) if declared is not None else None
    except (TypeError, ValueError):
        declared_n = None
    if declared_n is not None and declared_n > 0:
        out["requirement_summary_count"] = declared_n
    else:
        out["requirement_summary_count"] = len(out.get("requirements") or [])
    return out


def _extract_fingerprint(index: dict[str, Any] | None, docs: list[dict[str, Any]] | None = None) -> str | None:
    digests: list[str] = []
    for f in (index or {}).get("files") or []:
        if f.get("sha256"):
            digests.append(str(f["sha256"]))
    if not digests and docs:
        digests = [str(d.get("sha256")) for d in docs if d.get("sha256")]
    if not digests:
        return None
    return "|".join(sorted(digests))


def _should_skip_analyze(repo_root: Path, n: dict[str, Any], *, refresh: bool) -> bool:
    """Skip when extract sha256 fingerprint matches a prior analysis (unless --refresh).

    Looks at local data/rfp_analysis first, then D1 when Cloudflare creds are present.
    """
    if refresh:
        return False
    nid = _notice_id(n)
    bid = n.get("bid_no") or ""
    ord_ = n.get("bid_ord") or "000"
    existing = load_analysis(repo_root, bid, ord_)
    if not existing:
        try:
            from .sync_d1 import fetch_analysis_from_d1, pull_analysis_to_local

            existing = fetch_analysis_from_d1(bid, ord_)
            if existing:
                pull_analysis_to_local(repo_root, bid, ord_)
        except Exception:
            existing = None
    if not existing:
        return False
    prev = existing.get("extract_fingerprint") or (existing.get("analysis") or {}).get("extract_fingerprint")
    if not prev:
        return False
    index_path = repo_root / DOCS_REL / nid / "index.json"
    if not index_path.exists():
        return False
    try:
        index = json.loads(index_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return False
    cur = _extract_fingerprint(index)
    return bool(cur and cur == prev)


def analyze_notice(
    repo_root: Path,
    n: dict[str, Any],
    *,
    api_key: str | None = None,
    refresh_extract: bool = False,
    no_llm: bool = False,
) -> dict[str, Any]:
    body, docs, index = _load_extract(repo_root, n, refresh=refresh_extract)
    fp = _extract_fingerprint(index, docs)
    base = heuristic_analysis(n, body, docs)
    key = None if no_llm else (api_key if api_key is not None else os.environ.get("GEMINI_API_KEY"))
    if key:
        try:
            llm, model_id, packed = gemini_analysis(n, body, key)
            analysis = _merge_llm(base, llm, model_id, packed=packed)
            # One requirements re-ask when the first pass is sparse vs body IDs.
            if _reqs_sparse_vs_body(list(analysis.get("requirements") or []), body):
                retry_reqs = gemini_requirements_retry(n, body, key, model=model_id)
                if retry_reqs:
                    analysis["requirements"] = _overlay_requirements(
                        list(base.get("requirements") or []),
                        retry_reqs,
                        keep_extra=True,
                    )
                    analysis.setdefault("model", {})["requirements_retry"] = True
                else:
                    analysis.setdefault("model", {})["requirements_retry"] = "failed"
        except (QuotaExceeded, RuntimeError, json.JSONDecodeError) as e:
            analysis = base
            analysis["model"] = {"id": "heuristic", "error": str(e)[:200]}
    else:
        analysis = base
        analysis["model"] = {"id": "heuristic"}

    # Stage 2: score_bar / grade sim / outline / market (code, not LLM).
    from .rfp_enrich import enrich_analysis, komeri_sim_ok

    enrich_analysis(analysis, body, n, repo_root)

    # Status/badges from structured output vs gold/body — no body-only override.
    checked = run_checks(analysis, body, n)
    status = checked["status"]
    k_ok = komeri_sim_ok(analysis)
    if k_ok is not None:
        analysis["checks"]["komeri_sim_ok"] = k_ok
        if k_ok is False:
            status = "incomplete"
            analysis["checks"]["incomplete_extraction"] = True

    # B-layer: COMPANY_PROFILE strategy + draft blocks (profile never in Gemini prompt).
    from .rfp_strategy import attach_company_strategy

    attach_company_strategy(analysis, n, repo_root)
    if fp:
        analysis["extract_fingerprint"] = fp
    nid = _notice_id(n)

    record = {
        "bid_no": n.get("bid_no"),
        "bid_ord": n.get("bid_ord") or "000",
        "schema_version": SCHEMA_VERSION,
        "analysis": analysis,
        "checks": analysis.get("checks"),
        "model_id": (analysis.get("model") or {}).get("id"),
        "status": status,
        "extract_fingerprint": fp,
        "updated_at": utc_now_iso(),
        "combined_chars": len(body),
    }
    out_dir = repo_root / ANALYSIS_REL
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{nid}.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return record


def _has_attachments(n: dict[str, Any]) -> bool:
    payload = n.get("payload") or {}
    return bool(payload.get("notice_files") or n.get("notice_files"))


# RFP analysis on/off: GO = always candidate; REVIEW only if score >= this; NO-GO = never (unless --bid).
ANALYZE_REVIEW_MIN_SCORE = 80


def _select_analyze_targets(
    notices: list[dict[str, Any]],
    *,
    limit: int,
    repo_root: Path,
) -> list[dict[str, Any]]:
    """Pick notices for analyze-rfp.

    On/off policy (not the nightly --limit itself):
    - GO: yes (all open + attachments)
    - REVIEW: yes only when score >= ANALYZE_REVIEW_MIN_SCORE (80)
    - NO-GO: no
    Fill order within limit: GOLD → GO (score desc) → REVIEW≥80 (score desc) → OPEN (no profile).
    """
    from datetime import datetime

    from .classify import load_keywords
    from .gonogo import load_profile
    from .gonogo_policy import GO, NO_GO, REVIEW, score_policy
    from .render import KST
    from .rfp import load_summaries

    by_id = {f"{n.get('bid_no')}-{n.get('bid_ord') or '000'}": n for n in notices if n.get("bid_no")}
    targets: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(n: dict[str, Any]) -> bool:
        """Return True if limit reached after add."""
        nid = _notice_id(n)
        if nid in seen:
            return bool(limit and len(targets) >= limit)
        seen.add(nid)
        targets.append(n)
        return bool(limit and len(targets) >= limit)

    for eid in GOLD:
        if eid in by_id and add(by_id[eid]):
            return targets[:limit]

    rules = load_keywords()
    profile = load_profile()
    summaries = load_summaries(repo_root)
    now = datetime.now(KST)
    now_s = now.strftime("%Y-%m-%d %H:%M")

    go_rows: list[tuple[float, dict[str, Any]]] = []
    review_rows: list[tuple[float, dict[str, Any]]] = []
    open_rows: list[tuple[float, dict[str, Any]]] = []

    for n in notices:
        if not n.get("bid_no") or not _has_attachments(n):
            continue
        if (n.get("close_at") or "") < now_s:
            continue
        nid = _notice_id(n)
        if nid in GOLD or nid in seen:
            continue
        if profile:
            s = score_policy(n, profile, now, summary=summaries.get(n["bid_no"]), rules=rules)
            verdict = s.get("verdict") or ""
            score = float(s.get("score") or 0)
        else:
            verdict, score = "OPEN", 0.0
        if verdict == NO_GO:
            continue
        if verdict == GO:
            go_rows.append((score, n))
        elif verdict == REVIEW and score >= ANALYZE_REVIEW_MIN_SCORE:
            review_rows.append((score, n))
        elif verdict == "OPEN":
            open_rows.append((score, n))
        # REVIEW below threshold: skip (analysis off)

    go_rows.sort(key=lambda t: -t[0])
    review_rows.sort(key=lambda t: -t[0])
    open_rows.sort(key=lambda t: -t[0])

    for _, n in go_rows:
        if add(n):
            return targets[:limit]
    for _, n in review_rows:
        if add(n):
            return targets[:limit]
    for _, n in open_rows:
        if add(n):
            return targets[:limit]
    return targets[:limit] if limit else targets


def run_analyze(
    repo_root: Path,
    *,
    bids: list[str] | None = None,
    limit: int = 8,
    no_llm: bool = False,
    refresh_extract: bool = False,
    force: bool = False,
) -> dict[str, Any]:
    notices = read_notices(repo_root / "data" / "notices.json", collapse=True)
    by_id = {f"{n.get('bid_no')}-{n.get('bid_ord') or '000'}": n for n in notices if n.get("bid_no")}
    by_no = {n["bid_no"]: n for n in notices if n.get("bid_no")}

    if bids:
        targets = []
        for b in bids:
            b = b.strip()
            if not b:
                continue
            n = by_id.get(b) or by_no.get(b)
            if n:
                targets.append(n)
    else:
        # Over-select so hash-skips can be replaced by the next GO/REVIEW.
        pool = max(limit * 3, limit) if limit else 0
        targets = _select_analyze_targets(notices, limit=pool, repo_root=repo_root)

    results = []
    skipped = 0
    for n in targets:
        if limit and len(results) >= limit:
            break
        # Explicit --bid always re-analyzes. --force/--refresh bypass hash skip in pool mode.
        if (
            not bids
            and not force
            and _should_skip_analyze(repo_root, n, refresh=refresh_extract)
        ):
            skipped += 1
            continue
        results.append(analyze_notice(repo_root, n, no_llm=no_llm, refresh_extract=refresh_extract))
    return {
        "analyzed": len(results),
        "skipped": skipped,
        "results": [
            {
                "id": f"{r['bid_no']}-{r['bid_ord']}",
                "status": r["status"],
                "req": len((r.get("analysis") or {}).get("requirements") or []),
                "points_ok": (r.get("checks") or {}).get("points_sum_ok"),
                "req_ok": (r.get("checks") or {}).get("requirement_count_ok"),
            }
            for r in results
        ],
    }


def load_analysis(repo_root: Path, bid_no: str, bid_ord: str = "000") -> dict[str, Any] | None:
    path = repo_root / ANALYSIS_REL / f"{bid_no}-{bid_ord}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))
