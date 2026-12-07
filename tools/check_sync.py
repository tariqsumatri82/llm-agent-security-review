#!/usr/bin/env python3
"""Fail if the README, llmrev/rules.json and docs/checklist.md disagree.

Run from the repository root: python3 tools/check_sync.py
"""

import json
import os
import re
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULES_PATH = os.path.join(REPO_ROOT, "llmrev", "rules.json")
CHECKLIST_PATH = os.path.join(REPO_ROOT, "docs", "checklist.md")
README_PATH = os.path.join(REPO_ROOT, "README.md")

README_COUNT = re.compile(r"\*\*(\d+) checks\*\*")
SECTION = re.compile(r"^##\s+(R\d{2}):", re.MULTILINE)


def main() -> int:
    problems = []

    with open(RULES_PATH, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    rule_ids = [rule["id"] for rule in data["rules"]]
    anchors = [rule["checklist_anchor"] for rule in data["rules"]]

    with open(CHECKLIST_PATH, "r", encoding="utf-8") as handle:
        checklist_text = handle.read()
    section_ids = SECTION.findall(checklist_text)

    with open(README_PATH, "r", encoding="utf-8") as handle:
        readme = handle.read()
    counts = README_COUNT.findall(readme)
    if not counts:
        problems.append("README has no '**N checks**' claim to check")
    else:
        for claim in set(counts):
            if int(claim) != len(rule_ids):
                problems.append(
                    "README claims %s checks, rules.json has %d" % (claim, len(rule_ids))
                )

    if len(section_ids) != len(rule_ids):
        problems.append(
            "checklist has %d sections, rules.json has %d rules"
            % (len(section_ids), len(rule_ids))
        )
    if set(section_ids) != set(rule_ids):
        problems.append(
            "checklist sections and rule ids differ: %s"
            % sorted(set(section_ids) ^ set(rule_ids))
        )
    for rule_id in rule_ids:
        if rule_id not in readme:
            problems.append("README does not mention %s" % rule_id)
    for anchor in anchors:
        if anchor not in readme:
            problems.append("README does not link the checklist anchor %r" % anchor)

    if problems:
        for problem in problems:
            print("check_sync: %s" % problem, file=sys.stderr)
        return 1
    print(
        "check_sync: ok — %d checks in README, rules.json and docs/checklist.md"
        % len(rule_ids)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
