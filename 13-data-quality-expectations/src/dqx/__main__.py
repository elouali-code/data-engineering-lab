import argparse
import sys

import pandas as pd

from .orders_suite import orders_suite


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Run data quality checks on an orders CSV")
    p.add_argument("csv")
    p.add_argument("--quarantine", help="write rejected rows to this CSV")
    a = p.parse_args(argv)
    df = pd.read_csv(a.csv, dtype=str)
    suite = orders_suite()
    report = suite.run(df)
    print(report.to_text())
    if a.quarantine:
        clean, rejected = suite.split(df)
        rejected.to_csv(a.quarantine, index=False)
        print(f"clean={len(clean)} rejected={len(rejected)} -> {a.quarantine}")
    return 0 if report.success else 1  # non-zero exit code gates CI / orchestrators


if __name__ == "__main__":
    sys.exit(main())
