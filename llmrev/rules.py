"""Load the rule data file and compile its patterns once."""

from __future__ import annotations

import fnmatch
import json
import os
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from . import RULESET_VERSION

TIERS = ("review", "note")
DETECTIONS = ("regex", "hook")
REQUIRED_FIELDS = (
    "id",
    "title",
    "tier",
    "applies_to",
    "detection",
    "patterns",
    "message",
    "why",
    "confirm",
    "checklist_anchor",
    "references",
)


class RulesetError(Exception):
    """The rule data or the checklist cannot be used as shipped."""


@dataclass(frozen=True)
class Pattern:
    label: str
    regex: "re.Pattern[str]"
    message: Optional[str] = None
    guards: Tuple["re.Pattern[str]", ...] = ()


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    tier: str
    applies_to: Tuple[str, ...]
    detection: str
    patterns: Tuple[Pattern, ...]
    guards: Tuple["re.Pattern[str]", ...]
    message: str
    why: str
    confirm: str
    checklist_anchor: str
    references: Dict[str, str]

    def applies_to_path(self, relpath: str) -> bool:
        base = os.path.basename(relpath)
        return any(
            fnmatch.fnmatch(relpath, glob) or fnmatch.fnmatch(base, glob)
            for glob in self.applies_to
        )

    def message_for(self, pattern: Pattern) -> str:
        text = pattern.message or self.message
        for token in ("{label}", "{sink}"):
            if token in text:
                text = text.replace(token, pattern.label)
        return text


def default_rules_path() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "rules.json")


def _compile(regex: str, rule_id: str, where: str) -> "re.Pattern[str]":
    try:
        return re.compile(regex)
    except re.error as exc:
        raise RulesetError(
            "%s: %s pattern does not compile (%s): %r" % (rule_id, where, exc, regex)
        )


def load_rules(path: Optional[str] = None) -> List[Rule]:
    """Read rules.json and return the compiled rules, in file order."""

    path = path or default_rules_path()
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except OSError as exc:
        raise RulesetError("cannot read rules file %s: %s" % (path, exc))
    except ValueError as exc:
        raise RulesetError("rules file %s is not valid JSON: %s" % (path, exc))

    declared = data.get("ruleset")
    if declared != RULESET_VERSION:
        raise RulesetError(
            "rules.json declares ruleset %r but the tool ships %r"
            % (declared, RULESET_VERSION)
        )

    raw_rules = data.get("rules")
    if not isinstance(raw_rules, list) or not raw_rules:
        raise RulesetError("rules.json has no rules list")

    rules: List[Rule] = []
    seen = set()
    for entry in raw_rules:
        if not isinstance(entry, dict):
            raise RulesetError("rules.json contains a rule that is not an object")
        rule_id = str(entry.get("id", "?"))
        missing = [f for f in REQUIRED_FIELDS if f not in entry]
        if missing:
            raise RulesetError(
                "%s: missing required field(s): %s" % (rule_id, ", ".join(missing))
            )
        if rule_id in seen:
            raise RulesetError("%s: duplicate rule id" % rule_id)
        seen.add(rule_id)
        if entry["tier"] not in TIERS:
            raise RulesetError(
                "%s: tier must be one of %s, got %r"
                % (rule_id, ", ".join(TIERS), entry["tier"])
            )
        if entry["detection"] not in DETECTIONS:
            raise RulesetError(
                "%s: detection must be one of %s, got %r"
                % (rule_id, ", ".join(DETECTIONS), entry["detection"])
            )
        if not entry["applies_to"]:
            raise RulesetError("%s: applies_to is empty" % rule_id)

        patterns = []
        for raw_pattern in entry["patterns"]:
            if not isinstance(raw_pattern, dict) or "regex" not in raw_pattern:
                raise RulesetError("%s: every pattern needs a regex" % rule_id)
            guards = tuple(
                _compile(g, rule_id, "guard") for g in raw_pattern.get("guards", ())
            )
            patterns.append(
                Pattern(
                    label=str(raw_pattern.get("label", "a pattern")),
                    regex=_compile(raw_pattern["regex"], rule_id, "pattern"),
                    message=raw_pattern.get("message"),
                    guards=guards,
                )
            )
        if not patterns:
            raise RulesetError("%s: no patterns declared" % rule_id)

        rules.append(
            Rule(
                id=rule_id,
                title=str(entry["title"]),
                tier=str(entry["tier"]),
                applies_to=tuple(str(g) for g in entry["applies_to"]),
                detection=str(entry["detection"]),
                patterns=tuple(patterns),
                guards=tuple(
                    _compile(g, rule_id, "guard") for g in entry.get("guards", ())
                ),
                message=str(entry["message"]),
                why=str(entry["why"]),
                confirm=str(entry["confirm"]),
                checklist_anchor=str(entry["checklist_anchor"]),
                references={str(k): str(v) for k, v in entry["references"].items()},
            )
        )
    return rules
