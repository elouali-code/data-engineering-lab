"""Generate a small deterministic orders.csv (seeded, so the file never changes)."""
import csv
import random
import sys
from datetime import date, timedelta

REGIONS = ["north", "south", "east", "west"]


def generate(n_customers: int = 24, seed: int = 42):
    rng = random.Random(seed)
    rows, order_id = [], 1
    customers = [(f"C{i:03d}", REGIONS[i % len(REGIONS)]) for i in range(1, n_customers + 1)]
    start = date(2025, 1, 1)
    for cid, region in customers:
        day = start + timedelta(days=rng.randint(0, 20))
        for _ in range(rng.randint(3, 12)):
            # Small steps make some orders land on consecutive days (streaks).
            day += timedelta(days=rng.choice([1, 1, 2, 5, 12, 30]))
            amount = round(rng.uniform(10, 300), 2)
            rows.append((order_id, cid, region, day.isoformat(), amount))
            order_id += 1
    return rows


def main(path: str) -> None:
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["order_id", "customer_id", "region", "order_date", "amount"])
        w.writerows(generate())


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/orders.csv")
