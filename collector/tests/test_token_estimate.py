from g2b.token_estimate import estimate_tokens, _heuristic_tokens


def test_empty():
    assert estimate_tokens("") == 0


def test_hangul_heuristic_roughly_one_per_char():
    text = "제안요청서평가표요구사항" * 10
    n = _heuristic_tokens(text)
    assert abs(n - len(text)) <= 2


def test_latin_heuristic_about_four_chars():
    text = "abcd" * 25  # 100 chars
    n = _heuristic_tokens(text)
    assert 20 <= n <= 30
