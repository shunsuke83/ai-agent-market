"""Estimate LLM tokens for RFP bodies (stage-0 measurement).

Primary method is a CJK-aware **heuristic** so docs/CI stay stable across machines.
Optional ``cl100k`` via tiktoken is available for reference only.
"""

from __future__ import annotations


def estimate_tokens(text: str, *, method: str = "heuristic") -> tuple[int, str]:
    """Return ``(count, method_used)``.

    Default ``method="heuristic"``. Pass ``method="cl100k"`` to prefer tiktoken;
    if tiktoken is missing, falls back to heuristic and reports that.
    """
    if not text:
        return 0, method if method in ("heuristic", "cl100k") else "heuristic"
    if method == "cl100k":
        n = _cl100k_tokens(text)
        if n is not None:
            return n, "cl100k"
        return _heuristic_tokens(text), "heuristic"
    return _heuristic_tokens(text), "heuristic"


def _cl100k_tokens(text: str) -> int | None:
    try:
        import tiktoken  # type: ignore

        enc = tiktoken.get_encoding("cl100k_base")
        return len(enc.encode(text))
    except Exception:  # noqa: BLE001
        return None


def _heuristic_tokens(text: str) -> int:
    cjk = 0
    other = 0
    for ch in text:
        o = ord(ch)
        if (
            0xAC00 <= o <= 0xD7A3  # Hangul syllables
            or 0x1100 <= o <= 0x11FF
            or 0x3130 <= o <= 0x318F
            or 0x4E00 <= o <= 0x9FFF  # CJK unified
            or 0x3400 <= o <= 0x4DBF
            or 0xF900 <= o <= 0xFAFF
        ):
            cjk += 1
        elif not ch.isspace():
            other += 1
    return cjk + max(1, (other + 3) // 4) if (cjk or other) else 0
