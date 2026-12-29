"""The concrete suite used for the sample orders dataset."""
from .expectations import not_null, unique, in_set, in_range, matches_regex, valid_date
from .suite import Suite


def orders_suite() -> Suite:
    return Suite([
        not_null("order_id"),
        unique("order_id"),
        not_null("customer_id"),
        in_set("status", {"pending", "shipped", "delivered", "cancelled"}),
        in_range("amount", min_value=0),
        in_range("amount", max_value=10000, severity="warn"),  # suspicious, not fatal
        valid_date("order_date"),
        matches_regex("email", r"[^@\s]+@[^@\s]+\.[a-z]{2,}", severity="warn"),
    ])
