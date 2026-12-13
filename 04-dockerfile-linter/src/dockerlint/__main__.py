"""CLI: python -m dockerlint PATH [--strict]. Exit code 1 if errors (or any finding with --strict)."""
import argparse
import sys
from pathlib import Path

from .rules import lint


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="dockerlint")
    ap.add_argument("path", type=Path)
    ap.add_argument("--strict", action="store_true", help="fail on warnings too")
    args = ap.parse_args(argv)

    findings = lint(args.path.read_text())
    for f in findings:
        print(f"{args.path}:{f.line}: {f.severity.upper()} {f.rule} {f.message}")
    if not findings:
        print(f"{args.path}: OK")
    failing = [f for f in findings if args.strict or f.severity == "error"]
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
