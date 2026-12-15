from tickets.generate import CATEGORIES, generate


def test_shape_and_columns():
    df = generate(rows=200, seed=1)
    assert list(df.columns) == ["ticket_id", "text", "category"]
    assert len(df) == 200
    assert df["ticket_id"].is_unique


def test_all_categories_present_and_valid():
    df = generate(rows=500, seed=1)
    assert set(df["category"]) == set(CATEGORIES)


def test_deterministic():
    assert generate(100, seed=7).equals(generate(100, seed=7))
    assert not generate(100, seed=7).equals(generate(100, seed=8))


def test_no_empty_texts():
    assert (generate(300, seed=3)["text"].str.len() > 0).all()
