"""Render findings as a table, JSON or Markdown, and redact secret-shaped text."""

from __future__ import annotations

import json
import re
import textwrap
from typing import Dict, List, Sequence

from . import __version__
from .checklist import Checklist
from .engine import Finding, ScanResult
from .rules import Rule

REDACTIONS = (
    (re.compile(r"sk-[A-Za-z0-9_-]{6,}"), "sk-…REDACTED"),
    (re.compile(r"AKIA[0-9A-Z]{8,}"), "AKIA…REDACTED"),
    (re.compile(r"(?i)(bearer\s+)\S+"), r"\1…REDACTED"),
)

WIDTH = 88


def redact(text: str, show_secrets: bool = False) -> str:
    """Mask secret-shaped strings unless the operator asked to see them."""

    if show_secrets:
        return text
    for pattern, replacement in REDACTIONS:
        text = pattern.sub(replacement, text)
    return text


def _label(tier: str) -> str:
    return "FLAG for review" if tier == "review" else "note"


def _status(result: ScanResult, rules: Sequence[Rule]) -> Dict[str, List[Rule]]:
    flagged = [rule for rule in rules if rule.id in result.flagged]
    return {
        "review": [rule for rule in flagged if rule.tier == "review"],
        "note": [rule for rule in flagged if rule.tier == "note"],
        "no_match": [
            rule for rule in rules if rule.id in result.applicable and rule.id not in result.flagged
        ],
        "not_applicable": [rule for rule in rules if rule.id not in result.applicable],
    }


def _totals_line(result: ScanResult, rules: Sequence[Rule]) -> str:
    status = _status(result, rules)
    parts = ["%d flagged for review" % len(status["review"])]
    if status["note"]:
        parts.append("%d note%s" % (len(status["note"]), "" if len(status["note"]) == 1 else "s"))
    parts.append("%d no match" % len(status["no_match"]))
    parts.append("%d not applicable" % len(status["not_applicable"]))
    return "%d checks run — %s" % (len(rules), ", ".join(parts))


def _header(result: ScanResult, checklist: Checklist, rules: Sequence[Rule], target: str) -> List[str]:
    return [
        "LLM/Agent Security Review — llmrev %s" % __version__,
        "Target: %s   Files scanned: %d (%d prompt/model-bearing)"
        % (target, result.files_scanned, result.prompt_bearing),
        "Ruleset: %s @ v%s (%d checks)   sha256:%s"
        % (checklist.display_path, checklist.version, len(rules), checklist.sha256),
    ]


def _wrap(text: str, indent: str) -> List[str]:
    return textwrap.wrap(text, width=WIDTH, initial_indent=indent, subsequent_indent=indent) or [indent]


def render_table(
    result: ScanResult,
    checklist: Checklist,
    rules: Sequence[Rule],
    target: str,
    show_secrets: bool = False,
) -> str:
    lines = _header(result, checklist, rules, target)
    lines.append("")
    for finding in result.findings:
        lines.append(
            "%s  %-16s %s:%d"
            % (finding.rule_id, _label(finding.tier), finding.file, finding.line)
        )
        lines.extend(_wrap(finding.message, "     "))
        lines.append("     match:     %s" % redact(finding.match, show_secrets))
        lines.append("     confirm:   %s" % finding.confirm)
        lines.append("     checklist: %s#%s" % (checklist.display_path, finding.checklist_anchor))
        lines.append("")
    lines.append(_totals_line(result, rules))
    if result.findings:
        lines.extend(
            textwrap.wrap(
                "Every line above is a pattern match in the target's text. Nothing here is "
                "proven; each item needs a human to confirm it or record why it is fine.",
                width=WIDTH,
            )
        )
    else:
        lines.extend(
            textwrap.wrap(
                "No pattern matched. A clean run is not a clean bill: see docs/scope.md for "
                "what this scanner does not read, and review the checklist by hand.",
                width=WIDTH,
            )
        )
    return "\n".join(lines)


def _finding_dict(finding: Finding, checklist: Checklist, show_secrets: bool) -> Dict[str, object]:
    return {
        "rule": finding.rule_id,
        "tier": finding.tier,
        "file": finding.file,
        "line": finding.line,
        "message": finding.message,
        "match": redact(finding.match, show_secrets),
        "confirm": finding.confirm,
        "checklist": "%s#%s" % (checklist.display_path, finding.checklist_anchor),
    }


def render_json(
    result: ScanResult,
    checklist: Checklist,
    rules: Sequence[Rule],
    target: str,
    show_secrets: bool = False,
) -> str:
    status = _status(result, rules)
    payload = {
        "tool": "llmrev",
        "version": __version__,
        "ruleset": "%s @ v%s" % (checklist.display_path, checklist.version),
        "ruleset_sha256": checklist.sha256,
        "target": target,
        "totals": {
            "files_scanned": result.files_scanned,
            "prompt_bearing": result.prompt_bearing,
            "checks": len(rules),
            "flagged_for_review": len(status["review"]),
            "notes": len(status["note"]),
            "no_match": len(status["no_match"]),
            "not_applicable": len(status["not_applicable"]),
            "findings": len(result.findings),
        },
        "findings": [_finding_dict(finding, checklist, show_secrets) for finding in result.findings],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def render_markdown(
    result: ScanResult,
    checklist: Checklist,
    rules: Sequence[Rule],
    target: str,
    show_secrets: bool = False,
) -> str:
    lines = [
        "# LLM/Agent Security Review — llmrev %s" % __version__,
        "",
        "- Target: `%s`" % target,
        "- Files scanned: %d (%d prompt/model-bearing)" % (result.files_scanned, result.prompt_bearing),
        "- Ruleset: `%s` @ v%s (%d checks)" % (checklist.display_path, checklist.version, len(rules)),
        "- Ruleset SHA-256: `%s`" % checklist.sha256,
        "",
        "## Findings (%d)" % len(result.findings),
        "",
    ]
    for finding in result.findings:
        rule = next(rule for rule in rules if rule.id == finding.rule_id)
        lines.extend(
            [
                "### %s — %s" % (finding.rule_id, rule.title),
                "",
                "- **Where:** `%s:%d`" % (finding.file, finding.line),
                "- **Tier:** %s" % _label(finding.tier),
                "- **Match:** `%s`" % redact(finding.match, show_secrets),
                "- **Message:** %s" % finding.message,
                "- **Confirm:** %s" % finding.confirm,
                "- **Checklist:** [`%s`](%s#%s)"
                % (finding.checklist_anchor, checklist.display_path, finding.checklist_anchor),
                "",
            ]
        )
    lines.append(_totals_line(result, rules))
    lines.append("")
    if result.findings:
        lines.append(
            "Every item above is a pattern match in the target's text. Nothing here is "
            "proven; each item needs a human to confirm it or record why it is fine."
        )
    else:
        lines.append(
            "No pattern matched. A clean run is not a clean bill: see `docs/scope.md` for "
            "what this scanner does not read, and review the checklist by hand."
        )
    return "\n".join(lines)


def render(
    result: ScanResult,
    checklist: Checklist,
    rules: Sequence[Rule],
    target: str,
    output_format: str = "table",
    show_secrets: bool = False,
) -> str:
    if output_format == "json":
        return render_json(result, checklist, rules, target, show_secrets)
    if output_format == "md":
        return render_markdown(result, checklist, rules, target, show_secrets)
    return render_table(result, checklist, rules, target, show_secrets)
