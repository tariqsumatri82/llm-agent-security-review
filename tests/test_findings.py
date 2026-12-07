"""Per-rule fixtures, the four heuristics, redaction and the no-network guard."""

import ast
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from llmrev import checklist as checklist_mod  # noqa: E402
from llmrev import cli, engine, report, rules  # noqa: E402

RISKY = os.path.join(REPO_ROOT, "tests", "fixtures", "risky_app")
CLEAN = os.path.join(REPO_ROOT, "tests", "fixtures", "clean_app")
PACKAGE = os.path.join(REPO_ROOT, "llmrev")

# What each check must find in the risky fixture app.
EXPECTED = {
    "R01": ("secrets_in_prompt.py", 9),
    "R02": ("tools.py", 7),
    "R03": ("shell_sink.py", 14),
    "R04": ("query_sink.py", 5),
    "R05": ("system_prompt.py", 3),
    "R06": ("rag_prompt.py", 7),
    "R07": ("loop.py", 7),
    "R08": ("model_alias.py", 6),
    "R09": ("pii_to_model.py", 5),
    "R10": ("parse_output.py", 13),
    "R11": ("remote_tools.py", 5),
    "R12": ("deploy_action.py", 11),
}


def scan(path):
    return engine.scan(path, rules.load_rules())


class FixtureTest(unittest.TestCase):
    def test_every_rule_fires_in_the_risky_app(self):
        result = scan(RISKY)
        seen = {(finding.rule_id, finding.file, finding.line) for finding in result.findings}
        for rule_id, (name, line) in EXPECTED.items():
            self.assertIn((rule_id, name, line), seen, "%s did not fire at %s:%d" % (rule_id, name, line))

    def test_clean_app_produces_zero_findings(self):
        result = scan(CLEAN)
        self.assertEqual(result.findings, [], [finding.message for finding in result.findings])

    def test_r03_does_not_fire_when_a_validation_sits_between(self):
        result = scan(RISKY)
        lines = [finding.line for finding in result.findings if finding.rule_id == "R03" and finding.file == "shell_sink.py"]
        self.assertIn(14, lines)
        self.assertNotIn(27, lines)

    def test_r04_does_not_fire_on_a_parameterised_query(self):
        result = scan(RISKY)
        lines = [finding.line for finding in result.findings if finding.rule_id == "R04"]
        self.assertEqual(lines, [5])

    def test_findings_are_ordered(self):
        result = scan(RISKY)
        keys = [(finding.file, finding.line, finding.rule_id) for finding in result.findings]
        self.assertEqual(keys, sorted(keys))

    def test_redaction_masks_the_secret_in_every_format(self):
        secret = "sk-fake-4f9a2b7c1d8e3a6b5c0d9e2f7a1b3c5d"
        result = scan(RISKY)
        rule_list = rules.load_rules()
        loaded = checklist_mod.load(os.path.join(REPO_ROOT, "docs", "checklist.md"), rule_list)
        for output_format in ("table", "json", "md"):
            text = report.render(result, loaded, rule_list, RISKY, output_format=output_format)
            self.assertNotIn(secret, text, "%s leaked the secret" % output_format)
            self.assertIn("REDACTED", text)

    def test_show_secrets_reveals_them(self):
        secret = "sk-fake-4f9a2b7c1d8e3a6b5c0d9e2f7a1b3c5d"
        result = scan(RISKY)
        rule_list = rules.load_rules()
        loaded = checklist_mod.load(os.path.join(REPO_ROOT, "docs", "checklist.md"), rule_list)
        text = report.render(result, loaded, rule_list, RISKY, show_secrets=True)
        self.assertIn(secret, text)

    def test_finding_text_names_the_checklist_anchor(self):
        result = scan(RISKY)
        for finding in result.findings:
            self.assertTrue(finding.checklist_anchor.startswith(finding.rule_id.lower()))
            self.assertTrue(finding.confirm)
            self.assertNotIn(finding.tier, ("", None))


class GuardTest(unittest.TestCase):
    """Guards: a documented answer in the same file suppresses a match."""

    def scan_source(self, source, name="sample.py"):
        directory = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, directory, True)
        with open(os.path.join(directory, name), "w", encoding="utf-8") as handle:
            handle.write(source)
        return scan(directory).findings

    def test_r06_suppressed_by_a_provenance_marker(self):
        bare = 'def f(q, knowledge):\n    prompt = BASE + knowledge.retrieve(q)\n'
        self.assertIn("R06", [finding.rule_id for finding in self.scan_source(bare)])
        wrapped = (
            'def f(q, knowledge):\n'
            '    prompt = BASE + "<document provenance=\'kb\'>" + knowledge.retrieve(q)\n'
        )
        self.assertNotIn("R06", [finding.rule_id for finding in self.scan_source(wrapped)])

    def test_r10_suppressed_by_a_schema_check(self):
        bare = 'import json\ndef f(reply):\n    payload = json.loads(reply)\n    return payload["a"]\n'
        self.assertIn("R10", [finding.rule_id for finding in self.scan_source(bare)])
        guarded = (
            'import json\n'
            'def f(reply):\n'
            '    payload = json.loads(reply)\n'
            '    if not isinstance(payload, dict):\n'
            '        raise ValueError("bad shape")\n'
            '    return payload["a"]\n'
        )
        self.assertNotIn("R10", [finding.rule_id for finding in self.scan_source(guarded)])

    def test_r02_suppressed_by_an_iteration_cap(self):
        bare = "def f(llm):\n    tools = [read_file]\n    return run(tools=tools)\n"
        self.assertIn("R02", [finding.rule_id for finding in self.scan_source(bare)])
        capped = "def f(llm):\n    tools = [read_file]\n    return run(tools=tools, max_iterations=5)\n"
        self.assertNotIn("R02", [finding.rule_id for finding in self.scan_source(capped)])

    def test_r12_suppressed_by_an_approval_step(self):
        bare = 'def f(body):\n    send_email(to="ops@example.com", body=body)\n'
        self.assertIn("R12", [finding.rule_id for finding in self.scan_source(bare)])
        gated = (
            'def f(body):\n'
            '    if input("send? ") != "y":\n'
            '        raise SystemExit("cancelled")\n'
            '    send_email(to="ops@example.com", body=body)\n'
        )
        self.assertNotIn("R12", [finding.rule_id for finding in self.scan_source(gated)])


class NoNetworkTest(unittest.TestCase):
    FORBIDDEN = {
        "socket",
        "ssl",
        "urllib",
        "http",
        "requests",
        "httpx",
        "aiohttp",
        "ftplib",
        "smtplib",
        "telnetlib",
        "xmlrpc",
        "asyncio",
    }

    def test_the_package_imports_nothing_that_can_reach_the_network(self):
        for name in sorted(os.listdir(PACKAGE)):
            if not name.endswith(".py"):
                continue
            path = os.path.join(PACKAGE, name)
            with open(path, "r", encoding="utf-8") as handle:
                tree = ast.parse(handle.read(), filename=path)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    roots = {alias.name.split(".")[0] for alias in node.names}
                elif isinstance(node, ast.ImportFrom):
                    roots = {(node.module or "").split(".")[0]}
                else:
                    continue
                self.assertEqual(roots & self.FORBIDDEN, set(), "%s imports a network module" % name)


class OutputShapeTest(unittest.TestCase):
    def test_json_totals_add_up(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli.main(["scan", RISKY, "--format", "json"])
        self.assertEqual(code, 1)
        payload = json.loads(out.getvalue())
        totals = payload["totals"]
        self.assertEqual(totals["checks"], 12)
        self.assertEqual(
            totals["flagged_for_review"] + totals["notes"] + totals["no_match"] + totals["not_applicable"],
            12,
        )
        self.assertEqual(totals["findings"], len(payload["findings"]))


if __name__ == "__main__":
    unittest.main()
