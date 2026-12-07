"""Parse docs/checklist.md and hold the rule list and the prose in sync.

The checklist is the source of truth for rule IDs. A report can only be produced
from a pair that agrees: same ruleset version, same rule IDs, same anchors.
"""

from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass
from typing import Dict, List

from . import RULESET_VERSION
from .rules import Rule, RulesetError

SECTION_RE = re.compile(r"^##\s+(R\d{2}):\s+(.+?)\s*$")
VERSION_RE = re.compile(r"^Ruleset version:\s*(\S+)\s*$")
DATE_RE = re.compile(r"^Ruleset date:\s*(\S+)\s*$")
NOT_SLUG = re.compile(r"[^\w\s-]", re.UNICODE)


def github_slug(text: str) -> str:
    """The anchor GitHub generates for a heading, e.g. ``R03: Model output to shell``."""

    slug = NOT_SLUG.sub("", text.strip().lower())
    return slug.replace(" ", "-")


def default_path() -> str:
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(root, "docs", "checklist.md")


@dataclass(frozen=True)
class Checklist:
    path: str
    display_path: str
    version: str
    date: str
    sha256: str
    sections: Dict[str, str]

    @property
    def anchors(self) -> Dict[str, str]:
        return dict(self.sections)


def load(path: str, rules: List[Rule]) -> Checklist:
    """Read the checklist and fail loudly if it disagrees with the rule list."""

    try:
        with open(path, "rb") as handle:
            raw = handle.read()
    except OSError as exc:
        raise RulesetError("cannot read checklist %s: %s" % (path, exc))
    text = raw.decode("utf-8", errors="replace")
    digest = hashlib.sha256(raw).hexdigest()

    version = None
    date = None
    sections: Dict[str, str] = {}
    titles: Dict[str, str] = {}
    for line in text.splitlines():
        version_match = VERSION_RE.match(line)
        if version_match and version is None:
            version = version_match.group(1)
            continue
        date_match = DATE_RE.match(line)
        if date_match and date is None:
            date = date_match.group(1)
            continue
        section_match = SECTION_RE.match(line)
        if section_match:
            rule_id, title = section_match.group(1), section_match.group(2)
            if rule_id in sections:
                raise RulesetError(
                    "checklist %s defines %s twice" % (path, rule_id)
                )
            sections[rule_id] = github_slug("%s: %s" % (rule_id, title))
            titles[rule_id] = title

    if version is None:
        raise RulesetError("checklist %s has no 'Ruleset version:' line" % path)
    if date is None:
        raise RulesetError("checklist %s has no 'Ruleset date:' line" % path)
    if version != RULESET_VERSION:
        raise RulesetError(
            "checklist is at v%s but the tool ships ruleset v%s"
            % (version, RULESET_VERSION)
        )
    if not sections:
        raise RulesetError("checklist %s has no '## RNN: Title' sections" % path)

    rule_ids = [rule.id for rule in rules]
    missing = [rule_id for rule_id in rule_ids if rule_id not in sections]
    extra = [rule_id for rule_id in sections if rule_id not in rule_ids]
    if missing:
        raise RulesetError(
            "checklist has no section for %s" % ", ".join(missing)
        )
    if extra:
        raise RulesetError(
            "checklist has section(s) with no rule: %s" % ", ".join(extra)
        )

    for rule in rules:
        expected = sections[rule.id]
        if rule.checklist_anchor != expected:
            raise RulesetError(
                "%s: checklist_anchor is %r but the section anchor in the checklist is %r"
                % (rule.id, rule.checklist_anchor, expected)
            )

    display = os.path.join("docs", "checklist.md")
    return Checklist(
        path=os.path.abspath(path),
        display_path=display.replace(os.sep, "/"),
        version=version,
        date=date,
        sha256=digest,
        sections=sections,
    )
