import argparse

from .cleaning import clean, load_raw


def main() -> None:
    p = argparse.ArgumentParser(description="Clean a customers CSV with Polars")
    p.add_argument("input")
    p.add_argument("--out", required=True)
    p.add_argument("--rejects", required=True)
    a = p.parse_args()
    good, rejects = clean(load_raw(a.input))
    good.write_csv(a.out)
    rejects.write_csv(a.rejects)
    print(f"clean rows: {good.height}, rejected rows: {rejects.height}")
    for r in rejects.select("customer_id", "reject_reason").iter_rows():
        print(f"  rejected id={r[0]}: {r[1]}")


if __name__ == "__main__":
    main()
