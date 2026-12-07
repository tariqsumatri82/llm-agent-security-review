"""The checklist and the rule list must agree, or no report is produced."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from llmrev import RULESET_VERSION, checklist, rules  # noqa: E402

CHECKLIST_PATH = os.path.join(REPO_ROOT, "docs", "checklist.md")


class ChecklistSyncTest(unittest.TestCase):
    def setUp(self):
        self.rules = rules.load_rules()
        self.checklist = checklist.load(CHECKLIST_PATH, self.rules)

    def _copy(self):
        handle = tempfile.NamedTemporaryFile("r", suffix=".md", delete=False, encoding="utf-8")
        handle.close()
        shutil.copyfile(CHECKLIST_PATH, handle.name)
        self.addCleanup(os.unlink, handle.name)
        return handle.name

    def test_version_and_date_are_read(self):
        self.assertEqual(self.checklist.version, RULESET_VERSION)
        self.assertRegex(self.checklist.date, r"^\d{4}-\d{2}-\d{2}$")

    def test_sha256_is_the_file_digest(self):
        import hashlib

        with open(CHECKLIST_PATH, "rb") as handle:
            self.assertEqual(self.checklist.sha256, hashlib.sha256(handle.read()).hexdigest())

    def test_anchors_are_github_slugs(self):
        self.assertEqual(
            checklist.github_slug("R03: Model output to shell or interpreter"),
            "r03-model-output-to-shell-or-interpreter",
        )
        self.assertEqual(
            checklist.github_slug("R07: Token, timeout, rate and cost ceilings"),
            "r07-token-timeout-rate-and-cost-ceilings",
        )

    def test_a_missing_section_is_refused(self):
        path = self._copy()
        with open(path, "r", encoding="utf-8") as handle:
            text = handle.read()
        text = text.replace("## R11: Remote agent or tool trusted from its own description", "## R11 is gone")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        with self.assertRaises(rules.RulesetError) as caught:
            checklist.load(path, self.rules)
        self.assertIn("R11", str(caught.exception))

    def test_a_version_mismatch_is_refused(self):
        path = self._copy()
        with open(path, "r", encoding="utf-8") as handle:
            text = handle.read()
        text = text.replace("Ruleset version: %s" % RULESET_VERSION, "Ruleset version: 9.9.9")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        with self.assertRaises(rules.RulesetError) as caught:
            checklist.load(path, self.rules)
        self.assertIn("9.9.9", str(caught.exception))

    def test_an_anchor_mismatch_is_refused(self):
        path = self._copy()
        with open(path, "r", encoding="utf-8") as handle:
            text = handle.read()
        text = text.replace(
            "## R03: Model output to shell or interpreter",
            "## R03: Model output to a shell or interpreter",
        )
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        with self.assertRaises(rules.RulesetError) as caught:
            checklist.load(path, self.rules)
        self.assertIn("R03", str(caught.exception))

    def test_tools_check_sync_passes_on_the_shipped_tree(self):
        result = subprocess.run(
            [sys.executable, os.path.join(REPO_ROOT, "tools", "check_sync.py")],
            cwd=REPO_ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout)


if __name__ == "__main__":
    unittest.main()
