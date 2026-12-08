"""Generate a deliberately dirty raw orders CSV so the pipeline has work to do."""
import argparse
import csv
import random
from datetime import date, timedelta

COUNTRIES = ["FR", "DE", "ES", "IT", "fr", "de", " ES "]  # inconsistent casing/spacing
PRODUCTS = {"P1": 9.99, "P2": 24.5, "P3": 100.0, "P4": 3.2}


def generate_rows(n: int, seed: int = 42) -> list[dict]:
    rng = random.Random(seed)
    start = date(2024, 1, 1)
    rows = []
    for i in range(1, n + 1):
        product = rng.choice(list(PRODUCTS))
        qty = rng.randint(1, 5)
        row = {
            "order_id": i,
            "customer_id": rng.randint(1, max(2, n // 10)),
            "product_id": product,
            "quantity": qty,
            "unit_price": PRODUCTS[product],
            "order_date": (start + timedelta(days=rng.randint(0, 364))).isoformat(),
            "country": rng.choice(COUNTRIES),
        }
        roll = rng.random()
        if roll < 0.02:
            row["order_date"] = "not-a-date"       # corrupted date
        elif roll < 0.04:
            row["quantity"] = -qty                  # invalid negative quantity
        elif roll < 0.06:
            row["customer_id"] = ""                 # missing key
        rows.append(row)
    # ~3% exact duplicates (typical of at-least-once ingestion)
    rows += [dict(r) for r in rng.sample(rows, int(n * 0.03))]
    rng.shuffle(rows)
    return rows


def write_csv(rows: list[dict], path: str) -> None:
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=5000)
    ap.add_argument("--out", default="data/raw_orders.csv")
    a = ap.parse_args()
    data = generate_rows(a.rows)
    write_csv(data, a.out)
    print(f"wrote {len(data)} rows to {a.out}")
