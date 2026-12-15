from tickets.preprocess import normalize


def test_lowercase_and_spaces():
    assert normalize("  Hello   WORLD ") == "hello world"


def test_masks_url_email_number():
    out = normalize("See https://x.io/a?b=1 or mail me@ex.com about order 12345")
    assert "urltoken" in out and "emailtoken" in out and "numtoken" in out
    assert "12345" not in out and "@" not in out


def test_non_string_is_empty():
    assert normalize(None) == ""
    assert normalize(float("nan")) == ""
