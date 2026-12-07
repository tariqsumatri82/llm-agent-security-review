# Changelog

The tool version and the ruleset version move separately. The tool version
changes when the code, output or CLI changes. The ruleset version changes when a
check is added, changed or retired, and it is the version printed in every
report.

## Tool 0.1.0 — 2026-10-18

First release.

- `llmrev scan <dir>` with `--format table|json|md`, `--only`, `--exclude`,
  `--show-secrets`, `--write-report`, `--checklist`, `--max-file-size` and
  `--list-rules`.
- Exit codes: 0 no flags, 1 at least one flag, 2 usage error, 3 ruleset or
  checklist mismatch.
- File walk with pruning (`node_modules`, `venv`, `dist`, `build`, `__pycache__`
  and friends), binary skip, a 1 MiB size cap and no symlink out of the target.
- Redaction on by default: secret-shaped matches are masked in every output
  format.
- No network code in the package, asserted by an AST test.
- Fixtures: one risky app that trips every check, one clean app that must produce
  zero findings.

## Ruleset 0.1.0 — 2026-10-18

First ruleset: 12 checks, R01–R12.

- R01 secrets in prompts and prompt templates
- R02 unbounded tool and function permissions
- R03 model output to shell or interpreter
- R04 model output to query
- R05 no system-prompt-leak protection
- R06 prompt injection from fetched content
- R07 token, timeout, rate and cost ceilings
- R08 model pinned by a moving alias (tier: note)
- R09 sensitive data sent to a third-party model
- R10 model output trusted without validation
- R11 remote agent or tool trusted from its own description
- R12 irreversible action with no approval

Rules R03, R04, R07 and R12 use line-window, function-boundary and control-flow
heuristics; the rest are declarative patterns with guard regexes.
