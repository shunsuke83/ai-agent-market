"""Stage 5 cost / token baseline for the gold RFP set.

Records heuristic token estimates from stored analysis packs so model or
prompt changes can be compared against a committed baseline.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .rfp_analyze import ANALYSIS_REL
from .rfp_checks import GOLD
from .token_estimate import estimate_tokens

# Rough Flash list prices (USD / 1M tokens). Update when the vendor rate card changes.
_INPUT_USD_PER_M = 0.10
_OUTPUT_USD_PER_M = 0.40
# Assume structured JSON reply ~2k tokens out when live LLM ran.
_ASSUMED_OUT_TOKENS = 2000

BASELINE_REL = Path("docs/rfp-cost-baseline.md")
BASELINE_JSON_REL = Path("data/rfp_cost_baseline.json")


def _utc_date() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _row_from_record(bid: str, rec: dict[str, Any]) -> dict[str, Any]:
    analysis = rec.get("analysis") or {}
    checks = rec.get("checks") or analysis.get("checks") or {}
    pack = checks.get("llm_pack") or {}
    sent = int(pack.get("sent_chars") or rec.get("combined_chars") or 0)
    body = int(pack.get("body_chars") or sent)
    # Estimate on the packed text length only (what we send), not the full disk body.
    # Use a synthetic string of similar CJK density via actual quote if present is hard;
    # approximate with sent_chars as CJK-heavy (tokens ≈ chars for Korean).
    tokens, method = estimate_tokens("가" * max(sent, 0) if sent else "", method="heuristic")
    if sent and tokens == 0:
        tokens = sent  # hangul heuristic: 1 token ≈ 1 syllable
    in_cost = tokens / 1_000_000 * _INPUT_USD_PER_M
    out_cost = _ASSUMED_OUT_TOKENS / 1_000_000 * _OUTPUT_USD_PER_M
    return {
        "id": bid,
        "model_id": rec.get("model_id") or (analysis.get("model") or {}).get("id"),
        "status": rec.get("status"),
        "body_chars": body,
        "sent_chars": sent,
        "truncated": bool(pack.get("truncated")),
        "tokens_est": tokens,
        "token_method": method,
        "usd_est_one_shot": round(in_cost + out_cost, 6),
        "req": len(analysis.get("requirements") or []),
        "updated_at": rec.get("updated_at"),
    }


def collect_gold_cost_rows(repo_root: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for bid in GOLD:
        path = repo_root / ANALYSIS_REL / f"{bid}.json"
        if not path.is_file():
            rows.append({"id": bid, "missing": True})
            continue
        try:
            rec = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            rows.append({"id": bid, "missing": True, "error": "invalid_json"})
            continue
        rows.append(_row_from_record(bid, rec))
    return rows


def build_report(repo_root: Path) -> dict[str, Any]:
    rows = collect_gold_cost_rows(repo_root)
    present = [r for r in rows if not r.get("missing")]
    tokens = sum(int(r.get("tokens_est") or 0) for r in present)
    usd = sum(float(r.get("usd_est_one_shot") or 0) for r in present)
    return {
        "as_of": _utc_date(),
        "input_usd_per_m": _INPUT_USD_PER_M,
        "output_usd_per_m": _OUTPUT_USD_PER_M,
        "assumed_out_tokens": _ASSUMED_OUT_TOKENS,
        "gold": list(GOLD),
        "rows": rows,
        "totals": {
            "bids": len(present),
            "missing": len(rows) - len(present),
            "tokens_est": tokens,
            "usd_est_one_shot": round(usd, 6),
            # Rough monthly if we re-analyze gold nightly (~30×).
            "usd_est_monthly_gold_nightly": round(usd * 30, 4),
        },
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# RFP 분석 비용 기준선",
        "",
        f"기준일: {report['as_of']} (UTC). 골드 세트 heuristic 토큰·단가 가정.",
        "",
        f"- 입력 단가 가정: ${_INPUT_USD_PER_M}/1M tokens",
        f"- 출력 단가 가정: ${_OUTPUT_USD_PER_M}/1M tokens (가정 출력 {_ASSUMED_OUT_TOKENS} tok/건)",
        "- 모델·프롬프트·pack 예산을 바꾸면 이 표를 다시 만들고 diff를 남긴다.",
        "",
        "| bid | model | sent_chars | tokens_est | usd/shot | status |",
        "|-----|-------|----------:|-----------:|---------:|--------|",
    ]
    for r in report.get("rows") or []:
        if r.get("missing"):
            lines.append(f"| {r['id']} | — | — | — | — | missing |")
            continue
        lines.append(
            f"| {r['id']} | {r.get('model_id') or '-'} | {r.get('sent_chars')} | "
            f"{r.get('tokens_est')} | {r.get('usd_est_one_shot')} | {r.get('status')} |"
        )
    tot = report.get("totals") or {}
    lines.extend(
        [
            "",
            f"합계: bids={tot.get('bids')} · tokens≈{tot.get('tokens_est')} · "
            f"${tot.get('usd_est_one_shot')}/shot · "
            f"월간(골드 매일 재분석 가정) ≈ ${tot.get('usd_est_monthly_gold_nightly')}",
            "",
            "재생성:",
            "",
            "```bash",
            "PYTHONPATH=collector python -m g2b.collect rfp-cost-check --write",
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def write_baseline(repo_root: Path, report: dict[str, Any] | None = None) -> dict[str, Any]:
    report = report or build_report(repo_root)
    md_path = repo_root / BASELINE_REL
    json_path = repo_root / BASELINE_JSON_REL
    md_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text(render_markdown(report), encoding="utf-8")
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"markdown": str(md_path.relative_to(repo_root)), "json": str(json_path.relative_to(repo_root))}


def compare_to_baseline(
    repo_root: Path,
    report: dict[str, Any] | None = None,
    *,
    max_token_ratio: float = 1.25,
) -> dict[str, Any]:
    """Return ok/fail vs committed JSON baseline (token total)."""
    report = report or build_report(repo_root)
    path = repo_root / BASELINE_JSON_REL
    if not path.is_file():
        return {"ok": True, "skipped": True, "reason": "no baseline json"}
    prev = json.loads(path.read_text(encoding="utf-8"))
    prev_tok = int((prev.get("totals") or {}).get("tokens_est") or 0)
    cur_tok = int((report.get("totals") or {}).get("tokens_est") or 0)
    if prev_tok <= 0:
        return {"ok": True, "skipped": True, "reason": "baseline tokens 0"}
    ratio = cur_tok / prev_tok
    ok = ratio <= max_token_ratio
    return {
        "ok": ok,
        "prev_tokens": prev_tok,
        "cur_tokens": cur_tok,
        "ratio": round(ratio, 3),
        "max_token_ratio": max_token_ratio,
    }
