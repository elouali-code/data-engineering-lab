"""Command line: k8scheck PATH [--overlay DIR] [--env prod] [--format json] [--strict]."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import engine, report
from .loader import load_path
from .overlay import apply_patches, load_patches
from .rules import REGISTRY, Context


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="k8scheck", description=__doc__)
    p.add_argument("path", type=Path, help="manifest file or directory")
    p.add_argument("--overlay", type=Path, help="patch file/dir applied before checking")
    p.add_argument("--env", default="dev", choices=["dev", "prod"])
    p.add_argument("--format", default="text", choices=["text", "json"])
    p.add_argument("--disable", action="append", default=[], metavar="RULE_ID")
    p.add_argument("--strict", action="store_true", help="warnings also fail the run")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    unknown = set(args.disable) - REGISTRY.keys()
    if unknown:
        print(f"unknown rule id(s): {sorted(unknown)}", file=sys.stderr)
        return 2
    try:
        manifests = load_path(args.path)
        if args.overlay:
            manifests = apply_patches(manifests, load_patches(args.overlay))
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    findings = engine.check(manifests, Context(env=args.env), set(args.disable))
    print(report.as_json(findings) if args.format == "json" else report.as_text(findings))
    return engine.exit_code(findings, args.strict)


if __name__ == "__main__":
    sys.exit(main())
