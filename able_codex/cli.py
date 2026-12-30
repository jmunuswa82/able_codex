"""ABLE Codex command-line interface."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from . import __version__
from .agents import ROLES, PROVIDERS, advise
from .core import inventory, load_checks, scan, verify, write_report

CONFIG = '''# Commands execute only when --allow-exec is explicitly supplied.
[[checks]]
name = "unit"
command = ["{python}", "-m", "unittest", "discover", "-s", "tests", "-v"]
timeout = 120
required = true
'''

def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="able", description="Evidence-driven engineering workflow")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--root", default=".", help="Workspace directory")
    subs = p.add_subparsers(dest="action", required=True)
    subs.add_parser("init", help="Create starter configuration without overwriting existing files")
    subs.add_parser("inspect", help="Inspect bounded file inventory")
    subs.add_parser("scan", help="Heuristic secret-pattern scan (no secret values)")
    v = subs.add_parser("verify", help="Execute configured quality gates")
    v.add_argument("--allow-exec", action="store_true", help="Authorize execution of trusted project commands")
    a = subs.add_parser("advise", help="Create bounded advisory agent runs")
    a.add_argument("--task", required=True)
    a.add_argument("--role", choices=ROLES, action="append", required=True)
    a.add_argument("--file", action="append", default=[])
    a.add_argument("--provider", choices=["dry-run", *PROVIDERS], default="dry-run")
    a.add_argument("--budget", type=int, default=12000, help="Maximum UTF-8 prompt bytes per role; not model token count")
    a.add_argument("--timeout", type=int, default=120)
    a.add_argument("--allow-provider", action="store_true")
    a.add_argument("--include-output", action="store_true", help="Opt-in to potentially sensitive provider output")
    for sub in (v, a):
        sub.add_argument("--report", type=Path, help="Write JSON evidence to this explicitly selected path")
    return p

def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        root = Path(args.root).resolve(strict=True)
        if not root.is_dir():
            raise ValueError("Root must be a directory")
        if args.action == "init":
            path = root / "able.toml"
            with path.open("x", encoding="utf-8") as out:
                out.write(CONFIG)
            data = {"status": "PASS", "created": "able.toml"}
        elif args.action == "inspect":
            rows, truncated = inventory(root)
            data = {"status": "PASS", "files": rows, "truncated": truncated}
        elif args.action == "scan":
            data = scan(root)
            data["status"] = "FINDINGS" if data["findings"] else "NO_FINDINGS"
        elif args.action == "verify":
            if not args.allow_exec:
                raise ValueError("Review able.toml, then authorize trusted commands with --allow-exec")
            data = verify(root, load_checks(root / "able.toml"))
        elif args.action == "advise":
            data = advise(root, args.task, args.role, args.file, args.provider, args.budget,
                          args.timeout, args.allow_provider, args.include_output)
        else:
            raise ValueError("Unsupported action")
        report = getattr(args, "report", None)
        if report:
            write_report(report, data)
        print(json.dumps(data, ensure_ascii=True, indent=2))
        return 1 if data["status"] in {"FAIL", "FINDINGS"} else 0
    except (ValueError, OSError) as exc:
        print(f"ABLE: {exc}", file=sys.stderr)
        return 2
