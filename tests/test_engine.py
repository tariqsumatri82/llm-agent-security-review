"""The walk: pruning, binary and size handling, symlinks, line endings."""

import os
import sys
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from llmrev import engine, rules  # noqa: E402

FAKE_KEY = "sk-fake-4f9a2b7c1d8e3a6b5c0d9e2f7a1b3c5d"


class EngineTest(unittest.TestCase):
    def setUp(self):
        self.rules = rules.load_rules()
        self.root = tempfile.mkdtemp()
        self.addCleanup(self._cleanup)

    def _cleanup(self):
        import shutil

        shutil.rmtree(self.root, ignore_errors=True)

    def write(self, relpath, content, binary=False):
        path = os.path.join(self.root, relpath)
        parent = os.path.dirname(path)
        if parent and not os.path.isdir(parent):
            os.makedirs(parent)
        mode = "wb" if binary else "w"
        with open(path, mode) as handle:
            handle.write(content)
        return path

    def test_finds_a_secret_in_a_prompt_file(self):
        self.write("prompt.py", 'API_KEY = "%s"\n' % FAKE_KEY)
        result = engine.scan(self.root, self.rules)
        self.assertEqual([finding.rule_id for finding in result.findings], ["R01"])
        self.assertEqual(result.findings[0].line, 1)

    def test_binary_files_are_skipped(self):
        self.write("blob.py", b"\x00\x01\x02sk-fake-4f9a2b7c1d8e3a6b5c0d9e2f", binary=True)
        result = engine.scan(self.root, self.rules)
        self.assertEqual(result.findings, [])
        self.assertEqual(result.files_scanned, 0)

    def test_pruned_directories_are_not_walked(self):
        self.write("node_modules/pkg/prompt.py", 'API_KEY = "%s"\n' % FAKE_KEY)
        self.write("__pycache__/prompt.py", 'API_KEY = "%s"\n' % FAKE_KEY)
        self.write("app/prompt.py", 'API_KEY = "%s"\n' % FAKE_KEY)
        result = engine.scan(self.root, self.rules)
        self.assertEqual({finding.file for finding in result.findings}, {"app/prompt.py"})

    def test_size_cap_is_enforced(self):
        self.write("big.py", 'API_KEY = "%s"\n' % FAKE_KEY + "# padding\n" * 200)
        capped = engine.scan(self.root, self.rules, max_file_size=100)
        self.assertEqual(capped.findings, [])
        uncapped = engine.scan(self.root, self.rules, max_file_size=100000)
        self.assertEqual(len(uncapped.findings), 1)

    def test_a_symlink_out_of_the_root_is_not_followed(self):
        outside = tempfile.mkdtemp()
        self.addCleanup(self._cleanup_outside, outside)
        target = os.path.join(outside, "outside.py")
        with open(target, "w") as handle:
            handle.write('API_KEY = "%s"\n' % FAKE_KEY)
        link = os.path.join(self.root, "linked.py")
        try:
            os.symlink(target, link)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks are not available here")
        result = engine.scan(self.root, self.rules)
        self.assertEqual(result.findings, [])

    def _cleanup_outside(self, path):
        import shutil

        shutil.rmtree(path, ignore_errors=True)

    def test_crlf_line_numbers_survive(self):
        self.write("crlf.py", 'x = 1\r\nAPI_KEY = "%s"\r\n' % FAKE_KEY)
        result = engine.scan(self.root, self.rules)
        self.assertEqual(result.findings[0].line, 2)

    def test_unicode_content_is_scanned(self):
        self.write("unicode.py", '# ünïcode — “quotes”\nAPI_KEY = "%s"\n' % FAKE_KEY)
        result = engine.scan(self.root, self.rules)
        self.assertEqual(result.findings[0].line, 2)

    def test_findings_are_sorted_by_file_line_rule(self):
        self.write("b.py", 'API_KEY = "%s"\n' % FAKE_KEY)
        self.write("a.py", 'API_KEY = "%s"\n' % FAKE_KEY)
        result = engine.scan(self.root, self.rules)
        self.assertEqual([finding.file for finding in result.findings], ["a.py", "b.py"])

    def test_rule_status_counts(self):
        self.write("app.py", 'API_KEY = "%s"\n' % FAKE_KEY)
        result = engine.scan(self.root, self.rules)
        self.assertEqual(result.flagged, {"R01"})
        self.assertIn("R02", result.applicable)
        self.assertNotIn("R01", result.applicable - result.flagged)

    def test_missing_target_raises(self):
        with self.assertRaises(engine.ScanError):
            engine.scan(os.path.join(self.root, "nope"), self.rules)

    def test_blocks_split_on_functions(self):
        lines = ["a = 1", "def one():", "    pass", "", "def two():", "    pass"]
        self.assertEqual(engine.blocks(lines), [(0, 1), (1, 4), (4, 6)])

    def test_read_lines_returns_empty_for_binary(self):
        path = self.write("bin.py", b"\x00abc", binary=True)
        self.assertEqual(engine.read_lines(path), [])


if __name__ == "__main__":
    unittest.main()
