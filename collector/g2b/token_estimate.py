"""Estimate LLM tokens for RFP bodies (stage-0 measurement).

Prefers tiktoken ``cl100k_base`` when installed; otherwise a CJK-aware heuristic
(~1 token per CJK char, ~4 Latin chars per token).
"""

from __future__ import annotations


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    try:
        import tiktoken  # type: ignore

        enc = tiktoken.get_encoding("cl100k_base")
        return len(enc.encode(text))
    except Exception:  # noqa: BLE001
        return _heuristic_tokens(text)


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
