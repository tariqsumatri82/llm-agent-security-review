"""Rule data: schema, IDs, tiers, anchors and the wording rules."""

import json
import os
import sys
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from llmrev import RULESET_VERSION, checklist, hooks, rules  # noqa: E402

RULES_PATH = os.path.join(REPO_ROOT, "llmrev", "rules.json")
CHECKLIST_PATH = os.path.join(REPO_ROOT, "docs", "checklist.md")
BANNED = ("vulnerab", "exploit", "critical")


def raw_rules():
    with open(RULES_PATH, "r", encoding="utf-8") as handle:
        return json.load(handle)


class RuleDataTest(unittest.TestCase):
    def setUp(self):
        self.rules = rules.load_rules()

    def test_twelve_rules_in_order(self):
        self.assertEqual(len(self.rules), 12)
        self.assertEqual([rule.id for rule in self.rules], ["R%02d" % n for n in range(1, 13)])

    def test_every_rule_has_every_required_field(self):
        for entry in raw_rules()["rules"]:
            for field in rules.REQUIRED_FIELDS:
                self.assertIn(field, entry, "%s is missing %s" % (entry.get("id"), field))
                self.assertTrue(entry[field] not in ("", None, []), "%s has an empty %s" % (entry["id"], field))

    def test_ids_are_unique(self):
        ids = [rule.id for rule in self.rules]
        self.assertEqual(len(ids), len(set(ids)))

    def test_tiers_are_review_or_note(self):
        for rule in self.rules:
            self.assertIn(rule.tier, ("review", "note"))

    def test_references_are_ids_not_claims(self):
        for rule in self.rules:
            self.assertTrue(rule.references)
            for key in rule.references:
                self.assertIn(key, ("owasp_llm_2025", "nist_ai_rmf"), "%s: unknown reference key" % rule.id)

    def test_hook_rules_have_a_hook(self):
        hook_ids = {rule.id for rule in self.rules if rule.detection == "hook"}
        self.assertEqual(hook_ids, set(hooks.HOOKS))
        self.assertEqual(hook_ids, {"R03", "R04", "R07", "R12"})

    def test_every_anchor_exists_in_the_checklist(self):
        loaded = checklist.load(CHECKLIST_PATH, self.rules)
        for rule in self.rules:
            self.assertIn(rule.checklist_anchor, loaded.sections.values(), rule.id)

    def test_every_checklist_section_maps_to_a_rule(self):
        loaded = checklist.load(CHECKLIST_PATH, self.rules)
        self.assertEqual(set(loaded.sections), {rule.id for rule in self.rules})

    def test_output_wording_never_claims_a_weakness(self):
        for rule in self.rules:
            for text in (rule.message, rule.why, rule.confirm, rule.title):
                lowered = text.lower()
                for word in BANNED:
                    self.assertNotIn(word, lowered, "%s uses the word %r" % (rule.id, word))

    def test_no_message_template_token_survives(self):
        for rule in self.rules:
            for pattern in rule.patterns:
                message = rule.message_for(pattern)
                self.assertNotIn("{", message, "%s left a template token in its message" % rule.id)
                self.assertNotIn("}", message, "%s left a template token in its message" % rule.id)

    def test_a_rule_that_does_not_compile_names_itself(self):
        data = raw_rules()
        data["rules"][0]["patterns"][0]["regex"] = "sk-[unclosed"
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as handle:
            json.dump(data, handle)
            path = handle.name
        try:
            with self.assertRaises(rules.RulesetError) as caught:
                rules.load_rules(path)
            self.assertIn("R01", str(caught.exception))
        finally:
            os.unlink(path)

    def test_a_missing_field_is_rejected(self):
        data = raw_rules()
        del data["rules"][3]["confirm"]
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as handle:
            json.dump(data, handle)
            path = handle.name
        try:
            with self.assertRaises(rules.RulesetError) as caught:
                rules.load_rules(path)
            self.assertIn("confirm", str(caught.exception))
        finally:
            os.unlink(path)

    def test_ruleset_version_matches_the_package(self):
        self.assertEqual(raw_rules()["ruleset"], RULESET_VERSION)

    def test_applies_to_globs(self):
        first = self.rules[0]
        self.assertTrue(first.applies_to_path("src/prompt.py"))
        self.assertTrue(first.applies_to_path("prompts/system.txt"))
        self.assertFalse(first.applies_to_path("src/main.rs"))


if __name__ == "__main__":
    unittest.main()
