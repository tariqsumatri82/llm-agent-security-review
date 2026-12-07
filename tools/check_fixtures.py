#!/usr/bin/env python3
"""CI guard: the risky fixture trips every check, the clean fixture trips none."""

import json
import os
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXPECTED = {"R%02d" % n for n in range(1, 13)}


def scan(target, extra=()):
    command = [sys.executable, os.path.join(REPO_ROOT, "llmrev.py"), "scan", target, "--format", "json"]
    command.extend(extra)
    result = subprocess.run(command, cwd=REPO_ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
    return result.returncode, result.stdout, result.stderr


def main() -> int:
    clean_code, clean_out, clean_err = scan(os.path.join(REPO_ROOT, "tests", "fixtures", "clean_app"))
    if clean_code != 0:
        print("check_fixtures: clean_app should exit 0, got %d\n%s%s" % (clean_code, clean_out, clean_err), file=sys.stderr)
        return 1
    clean = json.loads(clean_out)
    if clean["findings"]:
        print("check_fixtures: clean_app produced findings: %s" % [f["rule"] for f in clean["findings"]], file=sys.stderr)
        return 1

    risky_code, risky_out, risky_err = scan(os.path.join(REPO_ROOT, "tests", "fixtures", "risky_app"))
    if risky_code != 1:
        print("check_fixtures: risky_app should exit 1, got %d\n%s" % (risky_code, risky_err), file=sys.stderr)
        return 1
    risky = json.loads(risky_out)
    seen = {finding["rule"] for finding in risky["findings"]}
    missing = EXPECTED - seen
    if missing:
        print("check_fixtures: no finding for %s" % sorted(missing), file=sys.stderr)
        return 1

    print(
        "check_fixtures: ok — clean_app 0 findings, risky_app %d findings covering all %d checks"
        % (len(risky["findings"]), len(EXPECTED))
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
