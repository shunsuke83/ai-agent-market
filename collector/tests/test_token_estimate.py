from g2b.token_estimate import estimate_tokens, _heuristic_tokens


def test_empty():
    n, method = estimate_tokens("")
    assert n == 0
    assert method == "heuristic"


def test_hangul_heuristic_roughly_one_per_char():
    text = "제안요청서평가표요구사항" * 10
    n, method = estimate_tokens(text)
    assert method == "heuristic"
    assert abs(n - len(text)) <= 2


def test_latin_heuristic_about_four_chars():
    text = "abcd" * 25  # 100 chars
    n, method = estimate_tokens(text)
    assert method == "heuristic"
    assert 20 <= n <= 30


def test_cl100k_reports_method_or_fallback():
    n, method = estimate_tokens("hello 한글", method="cl100k")
    assert n > 0
    assert method in ("cl100k", "heuristic")


def test_heuristic_helper():
    assert _heuristic_tokens("") == 0
