"""Default cost assumption set for Claude-parity review drafts.

Git-safe example numbers (not company secrets). Override later via secret is optional.
All monetary bands are 백만 원 unless noted. Labor rates are 백만 원 / M/M.
"""

from __future__ import annotations

from typing import Any

# Reference budget used to scale HW/other/warranty bands (장학콜봇 ~8.01억).
REF_BUDGET_EOK = 8.01

DEFAULT_V1: dict[str, Any] = {
    "assumption_set_id": "default_v1",
    "label": "임시 가정 (견적 0건 · 기본 세트)",
    "vat_divisor": 1.1,  # 예산 VAT 포함 → 제외 환산
    "labor_rate_million_per_mm": {
        "optimistic": 8.0,
        "base": 9.0,
        "pessimistic": 10.0,
    },
    "mm_bands": {
        "optimistic": 20.0,
        "base": 28.0,
        "pessimistic": 42.0,
    },
    # Scaled by budget_eok / REF_BUDGET_EOK
    "hw_million": {"optimistic": 62.0, "base": 85.0, "pessimistic": 121.0},
    "other_direct_million": {"optimistic": 8.0, "base": 12.0, "pessimistic": 18.0},
    "warranty_million": {"optimistic": 10.0, "base": 15.0, "pessimistic": 25.0},
    # When RFP designated spend is thin, assume residual partner/SW share of budget (VAT excl).
    "assumed_sw_residual_pct": {"optimistic": 0.25, "base": 0.30, "pessimistic": 0.35},
    "min_gross_margin_pct": 0.10,
    "mm_cap_for_reopen": 18.0,
}


def load_assumptions(overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return default_v1 merged with optional overrides (secret path later)."""
    out = dict(DEFAULT_V1)
    if overrides:
        for k, v in overrides.items():
            if isinstance(v, dict) and isinstance(out.get(k), dict):
                merged = dict(out[k])
                merged.update(v)
                out[k] = merged
            else:
                out[k] = v
    return out
