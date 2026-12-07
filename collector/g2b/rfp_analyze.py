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
from .rfp_checks import GOLD, gold_metrics, run_checks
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
요구사항 id는 문서의 ASR-1, SFR-01 형태를 그대로 쓰세요. 평가 항목의 points는 숫자만.
제목: {title}
기관: {org}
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
    payload = n.get("payload") or {}
    reqs = []
    for rid in metrics["req_ids"]:
        reqs.append(
            {
                "id": rid,
                "name": rid,
                "text": rid,
                "category": rid.split("-", 1)[0],
                "cite": {"quote": rid, "source_file": src},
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

    return {
        "schema_version": SCHEMA_VERSION,
        "bid_no": n.get("bid_no"),
        "bid_ord": n.get("bid_ord") or "000",
        "extracted_at": utc_now_iso(),
        "extractor": {
            "name": (docs[0].get("extractor") if docs else "unknown") or "unknown",
            "version": docs[0].get("extractor_version") if docs else None,
        },
        "award_method": payload.get("award_method") or n.get("contract_method"),
        "consortium_rule": payload.get("joint_method"),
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
            "consortium": payload.get("joint_method"),
            "impact_notes": [],
            "extra_rows": [],
            "cites": [{"quote": (n.get("title") or "")[:40], "source_file": src}] if n.get("title") else [],
        },
        "requirements": reqs,
        "evaluation": {
            "items": items,
            "total_points": metrics["points_sum_est"] or None,
            "pass_score": None,
            "tech_price_ratio": {
                "tech": payload.get("tech_rate"),
                "price": payload.get("price_rate"),
            }
            if payload.get("tech_rate") is not None
            else None,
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
) -> tuple[dict[str, Any], str]:
    s = session or requests.Session()
    env_model = os.environ.get("GEMINI_MODEL")
    # Cap prompt size for free tier while keeping gold regions (no silent FILE_CHARS on extract).
    text = body if len(body) <= 180_000 else body[:90_000] + "\n…\n" + body[-90_000:]
    prompt = PROMPT.format(
        title=n.get("title") or "",
        org=n.get("org") or "",
        bid_no=n.get("bid_no") or "",
        bid_ord=n.get("bid_ord") or "000",
        text=text,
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
        return json.loads(raw), model
    raise RuntimeError(last or "no gemini model")


def _merge_llm(base: dict[str, Any], llm: dict[str, Any], model_id: str) -> dict[str, Any]:
    out = dict(base)
    out["model"] = {"id": model_id}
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
    # If LLM dropped reqs/eval, keep heuristic.
    if not out.get("requirements"):
        out["requirements"] = base.get("requirements") or []
    if not (out.get("evaluation") or {}).get("items"):
        out["evaluation"] = base.get("evaluation") or {"items": []}
    return out


def analyze_notice(
    repo_root: Path,
    n: dict[str, Any],
    *,
    api_key: str | None = None,
    refresh_extract: bool = False,
    no_llm: bool = False,
) -> dict[str, Any]:
    body, docs, _index = _load_extract(repo_root, n, refresh=refresh_extract)
    base = heuristic_analysis(n, body, docs)
    model_id = None
    key = None if no_llm else (api_key if api_key is not None else os.environ.get("GEMINI_API_KEY"))
    if key:
        try:
            llm, model_id = gemini_analysis(n, body, key)
            analysis = _merge_llm(base, llm, model_id)
        except (QuotaExceeded, RuntimeError, json.JSONDecodeError) as e:
            analysis = base
            analysis["model"] = {"id": "heuristic", "error": str(e)[:200]}
    else:
        analysis = base
        analysis["model"] = {"id": "heuristic"}

    checked = run_checks(analysis, body, n)
    status = checked["status"]
    # Gold IDs: full gate (table + prefix + hits), not ID/sum alone.
    nid = _notice_id(n)
    if nid in GOLD:
        from .rfp_checks import gold_gate

        gate = gold_gate(nid, checked["metrics"])
        analysis["checks"]["requirement_count_ok"] = gate["req_ok"] and gate["prefix_ok"]
        analysis["checks"]["points_sum_ok"] = gate["points_ok"] and gate["hits_ok"] and gate["eval_ok"]
        analysis["checks"]["table_structure_ok"] = gate["table_ok"]
        if gate["pass"]:
            status = "ok"
            analysis["checks"]["incomplete_extraction"] = False
        else:
            status = "incomplete"
            analysis["checks"]["incomplete_extraction"] = True

    record = {
        "bid_no": n.get("bid_no"),
        "bid_ord": n.get("bid_ord") or "000",
        "schema_version": SCHEMA_VERSION,
        "analysis": analysis,
        "checks": analysis.get("checks"),
        "model_id": (analysis.get("model") or {}).get("id"),
        "status": status,
        "updated_at": utc_now_iso(),
        "combined_chars": len(body),
    }
    out_dir = repo_root / ANALYSIS_REL
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{nid}.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return record


def run_analyze(
    repo_root: Path,
    *,
    bids: list[str] | None = None,
    limit: int = 2,
    no_llm: bool = False,
    refresh_extract: bool = False,
) -> dict[str, Any]:
    notices = read_notices(repo_root / "data" / "notices.json", collapse=True)
    by_id = {f"{n.get('bid_no')}-{n.get('bid_ord') or '000'}": n for n in notices if n.get("bid_no")}
    by_no = {n["bid_no"]: n for n in notices if n.get("bid_no")}

    targets: list[dict[str, Any]] = []
    if bids:
        for b in bids:
            b = b.strip()
            if not b:
                continue
            n = by_id.get(b) or by_no.get(b)
            if n:
                targets.append(n)
    else:
        for eid in GOLD:
            if eid in by_id:
                targets.append(by_id[eid])
        # Also GO sample if limit allows
        if limit > len(targets):
            for n in notices:
                if n.get("fit_verdict") == "GO" and _notice_id(n) not in GOLD:
                    nid = _notice_id(n)
                    if any(t.get("bid_no") == n.get("bid_no") for t in targets):
                        continue
                    if (n.get("payload") or {}).get("notice_files") or n.get("notice_files"):
                        targets.append(n)
                    if len(targets) >= limit:
                        break
        targets = targets[:limit] if limit else targets

    results = []
    for n in targets:
        results.append(analyze_notice(repo_root, n, no_llm=no_llm, refresh_extract=refresh_extract))
    return {
        "analyzed": len(results),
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
