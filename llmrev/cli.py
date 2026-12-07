"""Command-line arguments, output selection and exit codes."""

from __future__ import annotations

import argparse
import os
import sys
from typing import List, Optional, Sequence

from . import RULESET_VERSION, __version__
from . import checklist as checklist_mod
from . import engine, report
from .rules import Rule, RulesetError, load_rules

EXIT_CLEAN = 0
EXIT_FLAGGED = 1
EXIT_USAGE = 2
EXIT_RULESET = 3


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="llmrev",
        description=(
            "Review an application's LLM/agent integration for the patterns a security "
            "reviewer checks. Prints FLAG for review findings for a human to confirm. "
            "Reads files only: no network, no model calls, nothing leaves the machine."
        ),
    )
    parser.add_argument("-V", "--version", action="version", version="llmrev %s (ruleset %s)" % (__version__, RULESET_VERSION))
    parser.add_argument(
        "--list-rules",
        action="store_true",
        help="print the checks this build ships and exit",
    )

    subparsers = parser.add_subparsers(dest="command", metavar="command")
    scan = subparsers.add_parser("scan", help="scan a directory")
    scan.add_argument("target", help="directory to scan")
    scan.add_argument(
        "--format",
        choices=("table", "json", "md"),
        default="table",
        help="output format (default: table)",
    )
    scan.add_argument("--only", default=None, help="comma-separated rule IDs to run, e.g. R03,R07")
    scan.add_argument("--exclude", default=None, help="comma-separated rule IDs to skip, e.g. R08")
    scan.add_argument("--show-secrets", action="store_true", help="do not mask secret-shaped matches")
    scan.add_argument("--write-report", default=None, metavar="OUT", help="also write the report to a file")
    scan.add_argument("--checklist", default=None, metavar="PATH", help="use a different docs/checklist.md")
    scan.add_argument(
        "--max-file-size",
        type=int,
        default=engine.DEFAULT_MAX_FILE_SIZE,
        metavar="BYTES",
        help="skip files larger than this (default: %d)" % engine.DEFAULT_MAX_FILE_SIZE,
    )
    scan.add_argument("--list-rules", action="store_true", help=argparse.SUPPRESS)
    return parser


def _list_rules(rules: Sequence[Rule], checklist_path: str) -> int:
    print("llmrev %s — ruleset %s (%d checks)" % (__version__, RULESET_VERSION, len(rules)))
    print("")
    for rule in rules:
        print("%s  %-6s  %s" % (rule.id, rule.tier, rule.title))
        print("      files:     %s" % ", ".join(rule.applies_to))
        print("      checklist: %s#%s" % (checklist_path, rule.checklist_anchor))
    return EXIT_CLEAN


def _select(rules: Sequence[Rule], only: Optional[str], exclude: Optional[str]) -> List[Rule]:
    known = {rule.id for rule in rules}
    selected = list(rules)
    if only:
        wanted = [item.strip().upper() for item in only.split(",") if item.strip()]
        unknown = [item for item in wanted if item not in known]
        if unknown:
            raise ValueError("unknown rule id(s) in --only: %s" % ", ".join(unknown))
        selected = [rule for rule in selected if rule.id in wanted]
    if exclude:
        skipped = [item.strip().upper() for item in exclude.split(",") if item.strip()]
        unknown = [item for item in skipped if item not in known]
        if unknown:
            raise ValueError("unknown rule id(s) in --exclude: %s" % ", ".join(unknown))
        selected = [rule for rule in selected if rule.id not in skipped]
    if not selected:
        raise ValueError("no rules selected — every check was excluded")
    return selected


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        rules = load_rules()
    except RulesetError as exc:
        print("llmrev: ruleset error: %s" % exc, file=sys.stderr)
        return EXIT_RULESET

    if args.list_rules:
        return _list_rules(rules, "docs/checklist.md")

    if args.command != "scan":
        parser.error("a command is required: scan <dir> (or --list-rules)")

    if args.max_file_size <= 0:
        parser.error("--max-file-size must be a positive number of bytes")

    try:
        selected = _select(rules, args.only, args.exclude)
    except ValueError as exc:
        print("llmrev: %s" % exc, file=sys.stderr)
        return EXIT_USAGE

    try:
        checklist = checklist_mod.load(args.checklist or checklist_mod.default_path(), rules)
    except RulesetError as exc:
        print("llmrev: ruleset error: %s" % exc, file=sys.stderr)
        return EXIT_RULESET

    if not os.path.isdir(args.target):
        print("llmrev: not a directory: %s" % args.target, file=sys.stderr)
        return EXIT_USAGE

    result = engine.scan(args.target, selected, max_file_size=args.max_file_size)
    text = report.render(
        result,
        checklist,
        selected,
        args.target,
        output_format=args.format,
        show_secrets=args.show_secrets,
    )
    print(text)
    if args.write_report:
        try:
            with open(args.write_report, "w", encoding="utf-8") as handle:
                handle.write(text + "\n")
        except OSError as exc:
            print("llmrev: cannot write report: %s" % exc, file=sys.stderr)
            return EXIT_USAGE
    return EXIT_FLAGGED if result.findings else EXIT_CLEAN
