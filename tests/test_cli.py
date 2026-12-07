"""CLI: exit codes, rule selection, JSON shape, determinism, wording."""

import io
import json
import re
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from llmrev import cli  # noqa: E402

RISKY = os.path.join(REPO_ROOT, "tests", "fixtures", "risky_app")
CLEAN = os.path.join(REPO_ROOT, "tests", "fixtures", "clean_app")
CHECKLIST = os.path.join(REPO_ROOT, "docs", "checklist.md")
BANNED = ("vulnerable", "exploitable", "critical")


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            code = cli.main(list(args))
        except SystemExit as exc:  # argparse exits on a usage error
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class CliTest(unittest.TestCase):
    def test_clean_app_exits_zero(self):
        code, out, _ = run("scan", CLEAN)
        self.assertEqual(code, 0)
        self.assertIn("0 flagged for review", out)

    def test_risky_app_exits_one(self):
        code, out, _ = run("scan", RISKY)
        self.assertEqual(code, 1)
        self.assertIn("FLAG for review", out)

    def test_missing_target_exits_two(self):
        code, _, err = run("scan", os.path.join(REPO_ROOT, "no-such-dir"))
        self.assertEqual(code, 2)
        self.assertIn("not a directory", err)

    def test_no_command_exits_two(self):
        code, _, err = run()
        self.assertEqual(code, 2)
        self.assertIn("command is required", err)

    def test_unknown_rule_in_only_exits_two(self):
        code, _, err = run("scan", RISKY, "--only", "R99")
        self.assertEqual(code, 2)
        self.assertIn("R99", err)

    def test_broken_checklist_exits_three(self):
        directory = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, directory, True)
        copy = os.path.join(directory, "checklist.md")
        shutil.copyfile(CHECKLIST, copy)
        with open(copy, "r", encoding="utf-8") as handle:
            text = handle.read()
        with open(copy, "w", encoding="utf-8") as handle:
            handle.write(text.replace("## R12: Irreversible action with no approval", "## R12 removed"))
        code, _, err = run("scan", RISKY, "--checklist", copy)
        self.assertEqual(code, 3)
        self.assertIn("R12", err)

    def test_only_restricts_the_rule_set(self):
        code, out, _ = run("scan", RISKY, "--only", "R03,R07")
        self.assertEqual(code, 1)
        headers = [line for line in out.splitlines() if re.match(r"^R\d\d  ", line)]
        self.assertTrue(headers)
        for line in headers:
            self.assertTrue(line.startswith("R03") or line.startswith("R07"), line)
        self.assertIn("2 checks run", out)

    def test_exclude_skips_a_rule(self):
        _, out, _ = run("scan", RISKY, "--exclude", "R01")
        self.assertNotIn("R01  FLAG", out)

    def test_json_has_the_documented_keys(self):
        code, out, _ = run("scan", RISKY, "--format", "json")
        self.assertEqual(code, 1)
        payload = json.loads(out)
        for key in ("tool", "version", "ruleset", "ruleset_sha256", "target", "totals", "findings"):
            self.assertIn(key, payload)
        self.assertEqual(payload["tool"], "llmrev")
        self.assertEqual(len(payload["ruleset_sha256"]), 64)
        finding = payload["findings"][0]
        for key in ("rule", "tier", "file", "line", "message", "match", "confirm", "checklist"):
            self.assertIn(key, finding)

    def test_two_runs_are_byte_identical(self):
        _, first, _ = run("scan", RISKY, "--format", "json")
        _, second, _ = run("scan", RISKY, "--format", "json")
        self.assertEqual(first, second)

    def test_list_rules_prints_twelve(self):
        code, out, _ = run("--list-rules")
        self.assertEqual(code, 0)
        self.assertEqual(sum(1 for line in out.splitlines() if line.startswith("R") and "  " in line), 12)

    def test_write_report_writes_the_same_text(self):
        directory = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, directory, True)
        path = os.path.join(directory, "report.md")
        code, out, _ = run("scan", RISKY, "--format", "md", "--write-report", path)
        self.assertEqual(code, 1)
        with open(path, "r", encoding="utf-8") as handle:
            self.assertEqual(handle.read().strip(), out.strip())

    def test_output_never_uses_claim_words(self):
        for args in (("scan", RISKY), ("scan", RISKY, "--format", "json"), ("scan", RISKY, "--format", "md")):
            _, out, _ = run(*args)
            lowered = out.lower()
            for word in BANNED:
                self.assertNotIn(word, lowered, "output uses the word %r" % word)

    def test_version_flag(self):
        code, out, _ = run("--version")
        self.assertEqual(code, 0)
        self.assertIn("llmrev 0.1.0", out)


if __name__ == "__main__":
    unittest.main()
