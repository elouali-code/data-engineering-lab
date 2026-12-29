import pandas as pd

from dqx import Suite, not_null, in_range
from dqx.__main__ import main
from dqx.orders_suite import orders_suite


def load():
    return pd.read_csv("data/orders.csv", dtype=str)


def test_warnings_do_not_block():
    d = pd.DataFrame({"a": ["1", None]})
    rep = Suite([not_null("a", severity="warn")]).run(d)
    assert rep.success and len(rep.warnings) == 1


def test_errors_block():
    rep = Suite([in_range("a", 0)]).run(pd.DataFrame({"a": ["-1"]}))
    assert not rep.success


def test_orders_dataset_findings():
    rep = orders_suite().run(load())
    failed = {(r.name, r.column): r.failed for r in rep.errors}
    assert [(w.name, w.column) for w in rep.warnings] == [("in_range", "amount"), ("matches_regex", "email")]
    assert failed[("unique", "order_id")] == 2
    assert failed[("not_null", "customer_id")] == 1
    assert failed[("in_set", "status")] == 1
    assert failed[("in_range", "amount")] == 1  # the negative amount; the 15000 one is the warn check
    assert failed[("valid_date", "order_date")] == 1
    assert not rep.success


def test_quarantine_split_is_a_partition():
    d = load()
    clean, rejected = orders_suite().split(d)
    assert len(clean) + len(rejected) == len(d)
    assert set(clean.index).isdisjoint(rejected.index)
    # warn-only problems (bad email, huge amount) stay in the clean set
    assert "1009" in set(clean["order_id"])


def test_clean_rows_pass_error_checks():
    clean, _ = orders_suite().split(load())
    assert orders_suite().run(clean).success


def test_cli_exit_codes(tmp_path):
    assert main(["data/orders.csv", "--quarantine", str(tmp_path / "q.csv")]) == 1
    assert (tmp_path / "q.csv").exists()
    good = tmp_path / "g.csv"
    good.write_text("order_id,customer_id,status,amount,order_date,email\n1,C1,shipped,5,2024-01-01,a@b.co\n")
    assert main([str(good)]) == 0
