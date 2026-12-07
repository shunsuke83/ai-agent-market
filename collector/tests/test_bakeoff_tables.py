import importlib.util
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_SPEC = importlib.util.spec_from_file_location(
    "rfp_extractor_bakeoff",
    _ROOT / "collector" / "scripts" / "rfp_extractor_bakeoff.py",
)
assert _SPEC and _SPEC.loader
b = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(b)


def test_separator_alone_is_not_a_table():
    text = "본문입니다.\n----------\n다음 문단."
    sig = b._table_signals(text)
    assert sig["has_table_structure"] is False


def test_real_markdown_table_counts():
    text = "\n".join(
        [
            "| a | b |",
            "|---|---|",
            "| 1 | 2 |",
            "",
            "끝",
        ]
    )
    sig = b._table_signals(text)
    assert sig["md_tables"] >= 1
    assert sig["has_table_structure"] is True


def test_req_id_gold_komeri_shape():
    sample = "ASR-01 내용 RCR-1 QCR-02 PMR-3 PSR-1 ASR-02"
    m = b._gold_metrics(sample)
    assert m["prefixes"].get("ASR") == 2
    assert m["req_count"] >= 5
