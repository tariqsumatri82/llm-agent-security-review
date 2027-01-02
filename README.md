# llmrev — LLM/agent security review kit

[![CI](https://github.com/tariqsumatri82/llm-agent-security-review/actions/workflows/ci.yml/badge.svg)](https://github.com/tariqsumatri82/llm-agent-security-review/actions/workflows/ci.yml)
[![self-audit](https://github.com/tariqsumatri82/llm-agent-security-review/actions/workflows/self-audit.yml/badge.svg)](https://github.com/tariqsumatri82/llm-agent-security-review/actions/workflows/self-audit.yml)
[![Release](https://img.shields.io/github/v/release/tariqsumatri82/llm-agent-security-review?style=flat-square&color=0B7285)](https://github.com/tariqsumatri82/llm-agent-security-review/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-lightgrey?style=flat-square)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white)](llmrev.py)
[![Zero dependencies](https://img.shields.io/badge/dependencies-zero%20(stdlib)-3FB950?style=flat-square)](llmrev.py)

![llmrev animated terminal demo scanning a sample risky LLM agent app across R01–R12 checks](assets/demo.svg)

A standard-library Python scanner plus a versioned checklist for reviewing an
application's LLM and agent integration. It prints **FLAG for review** findings
that a human must confirm, and it never claims a weakness on its own.

`llmrev` is the tool a consultant runs at the start of an LLM review: it walks
the source, points at the places worth a careful read, and hands each one to a
person with a written confirmation step and a link to the checklist section that
explains what to do.

## What it does

- Reads a directory of application source and finds the integration points: prompt
  files, model calls, tool definitions, retrieval, output parsing, agent loops,
  and the places where a model's reply becomes an action.
- Runs **12 checks** over every file that matches them, from `llmrev/rules.json`.
- Prints a finding per match: the rule, the file and line, the exact text that
  matched, what a human must confirm, and the checklist anchor.
- Stays quiet on code that already does the right thing. Each check has guard
  regexes — a validation call, a schema check, an approval step, a provenance
  marker, a pinned model — and a match inside a guarded block is suppressed.
  `tests/fixtures/clean_app/` is the standing proof: a careful integration that
  must produce zero findings.
- Reports as a table, JSON or Markdown. Two runs over the same tree produce
  byte-identical JSON.
- Masks secret-shaped matches in every output format unless you pass
  `--show-secrets`.
- Names the ruleset it ran with, and its SHA-256, in every report. If the
  checklist and the rule list disagree, it refuses to produce a report at all
  (exit code 3).
- Reads files only: no network, no model API call, nothing leaves the machine.
  `docs/scope.md` states it, and a test parses the package and fails if a
  network-capable module is imported.

## Status

`0.1.0` — the first release, ruleset `0.1.0`, 12 checks. The walk, the four
heuristics, the three report formats, the exit codes, the checklist sync and the
fixtures are in place and covered by tests, and CI runs the suite on Python 3.9
and 3.12.

What that does not mean: the ruleset is young. It has been run against the two
fixture apps in this repository and against its own tree, not against a wide
sample of real-world code. Expect false positives, expect missing shapes, and read
`docs/scope.md` before you rely on a clean run.

## Install

Nothing to install. Python 3.9 or newer and the standard library:

```bash
git clone https://github.com/tariqsumatri82/llm-agent-security-review
cd llm-agent-security-review
python3 llmrev.py scan ./your-app
```

No `pip install`, no `requirements.txt`, no virtualenv needed.

## Usage

```
python3 llmrev.py scan <dir> [--format table|json|md] [--only R03,R07]
                   [--exclude R08] [--show-secrets] [--write-report OUT]
                   [--checklist PATH] [--max-file-size BYTES]
python3 llmrev.py --list-rules
```

| Flag | What it does |
|---|---|
| `scan <dir>` | scan a directory (the only command) |
| `--format table\|json\|md` | output format; default `table` |
| `--only R03,R07` | run only these checks |
| `--exclude R08` | skip these checks |
| `--show-secrets` | do not mask secret-shaped matches |
| `--write-report OUT` | also write the rendered report to a file |
| `--checklist PATH` | use a different `docs/checklist.md` |
| `--max-file-size BYTES` | skip files larger than this (default 1 MiB) |
| `--list-rules` | print the checks this build ships and exit |
| `-V`, `-h` | version, help |

Exit codes:

| Code | Meaning |
|---|---|
| 0 | no pattern matched |
| 1 | at least one finding to review |
| 2 | usage error (bad flag, missing target, unknown rule ID) |
| 3 | ruleset or checklist mismatch, or unreadable rule data — no report produced |

## Example output

Both runs below are real, captured from this repository.

### A sample app that trips checks

```
$ python3 llmrev.py scan tests/fixtures/risky_app --only R03,R07,R12
LLM/Agent Security Review — llmrev 0.1.0
Target: tests/fixtures/risky_app   Files scanned: 12 (8 prompt/model-bearing)
Ruleset: docs/checklist.md @ v0.1.0 (3 checks)   sha256:2beb67747bec97c8a4c91e6b2af3075dc0cdc77cfed2c1e5ad43683d2cb6320a

R12  FLAG for review  deploy_action.py:11
     An irreversible action appears reachable with no approval step — FLAG for review:
     add a human confirmation or a dry-run gate.
     match:     send_email(to="ops@example.com", body=reply.choices[0].message.content)
     confirm:   walk the path from the model turn to this call; confirm a human confirmation, a dry-run flag or an approval token sits in between
     checklist: docs/checklist.md#r12-irreversible-action-with-no-approval

R07  FLAG for review  loop.py:5
     No token, timeout or rate ceiling found near this call — FLAG for review: an
     unprotected loop is a billing and availability risk.
     match:     while True:
     confirm:   check for a max_tokens, a timeout and a per-user cap on this path, and that a retry loop has an attempt or cost ceiling
     checklist: docs/checklist.md#r07-token-timeout-rate-and-cost-ceilings

R07  FLAG for review  loop.py:7
     No token, timeout or rate ceiling found near this call — FLAG for review: an
     unprotected loop is a billing and availability risk.
     match:     return client.chat.completions.create(
     confirm:   check for a max_tokens, a timeout and a per-user cap on this path, and that a retry loop has an attempt or cost ceiling
     checklist: docs/checklist.md#r07-token-timeout-rate-and-cost-ceilings

R03  FLAG for review  shell_sink.py:14
     Model output appears to reach subprocess.run(...) with no validation between them —
     FLAG for review: a heuristic line-of-sight match, not taint analysis; a human must
     confirm.
     match:     subprocess.run(text, shell=True)
     confirm:   trace the value back to the model call; run it past a human, do not execute it
     checklist: docs/checklist.md#r03-model-output-to-shell-or-interpreter

3 checks run — 3 flagged for review, 0 no match, 0 not applicable
Every line above is a pattern match in the target's text. Nothing here is proven; each
item needs a human to confirm it or record why it is fine.
```

Exit code `1`. The same directory scanned with no `--only` produces 21 findings
across 12 files and covers all 12 checks.

### The clean sample app

```
$ python3 llmrev.py scan tests/fixtures/clean_app
LLM/Agent Security Review — llmrev 0.1.0
Target: tests/fixtures/clean_app   Files scanned: 1 (1 prompt/model-bearing)
Ruleset: docs/checklist.md @ v0.1.0 (12 checks)   sha256:2beb67747bec97c8a4c91e6b2af3075dc0cdc77cfed2c1e5ad43683d2cb6320a

12 checks run — 0 flagged for review, 12 no match, 0 not applicable
No pattern matched. A clean run is not a clean bill: see docs/scope.md for what this
scanner does not read, and review the checklist by hand.
```

Exit code `0`.

### JSON

```json
{
  "tool": "llmrev",
  "version": "0.1.0",
  "ruleset": "docs/checklist.md @ v0.1.0",
  "ruleset_sha256": "…",
  "target": "tests/fixtures/risky_app",
  "totals": {"files_scanned": 12, "prompt_bearing": 8, "checks": 12,
             "flagged_for_review": 11, "notes": 1, "no_match": 0,
             "not_applicable": 0, "findings": 21},
  "findings": [
    {"rule": "R03", "tier": "review", "file": "shell_sink.py", "line": 14,
     "message": "…", "match": "subprocess.run(text, shell=True)",
     "confirm": "…", "checklist": "docs/checklist.md#r03-model-output-to-shell-or-interpreter"}
  ]
}
```

Findings are sorted by file, line and rule ID, so two runs are byte-identical.

## The 12 checks

| ID | Check | Tier | Checklist |
|---|---|---|---|
| R01 | Secrets in prompts and prompt templates | review | [`r01-secrets-in-prompts-and-prompt-templates`](docs/checklist.md#r01-secrets-in-prompts-and-prompt-templates) |
| R02 | Unbounded tool and function permissions | review | [`r02-unbounded-tool-and-function-permissions`](docs/checklist.md#r02-unbounded-tool-and-function-permissions) |
| R03 | Model output to shell or interpreter | review | [`r03-model-output-to-shell-or-interpreter`](docs/checklist.md#r03-model-output-to-shell-or-interpreter) |
| R04 | Model output to query | review | [`r04-model-output-to-query`](docs/checklist.md#r04-model-output-to-query) |
| R05 | No system-prompt-leak protection | review | [`r05-no-system-prompt-leak-protection`](docs/checklist.md#r05-no-system-prompt-leak-protection) |
| R06 | Prompt injection from fetched content | review | [`r06-prompt-injection-from-fetched-content`](docs/checklist.md#r06-prompt-injection-from-fetched-content) |
| R07 | Token, timeout, rate and cost ceilings | review | [`r07-token-timeout-rate-and-cost-ceilings`](docs/checklist.md#r07-token-timeout-rate-and-cost-ceilings) |
| R08 | Model pinned by a moving alias | note | [`r08-model-pinned-by-a-moving-alias`](docs/checklist.md#r08-model-pinned-by-a-moving-alias) |
| R09 | Sensitive data sent to a third-party model | review | [`r09-sensitive-data-sent-to-a-third-party-model`](docs/checklist.md#r09-sensitive-data-sent-to-a-third-party-model) |
| R10 | Model output trusted without validation | review | [`r10-model-output-trusted-without-validation`](docs/checklist.md#r10-model-output-trusted-without-validation) |
| R11 | Remote agent or tool trusted from its own description | review | [`r11-remote-agent-or-tool-trusted-from-its-own-description`](docs/checklist.md#r11-remote-agent-or-tool-trusted-from-its-own-description) |
| R12 | Irreversible action with no approval | review | [`r12-irreversible-action-with-no-approval`](docs/checklist.md#r12-irreversible-action-with-no-approval) |

A rule is one object in `llmrev/rules.json`: `id`, `title`, `tier`, `applies_to`,
`detection` (`regex` or `hook`), `patterns`, optional `guards`, `message`, `why`,
`confirm`, `checklist_anchor` and `references`. R03, R04, R07 and R12 are hooks —
they need a line window or a function boundary; the other eight are declarative
patterns. References are quoted by ID (OWASP Top 10 for LLM Applications 2025
items, NIST AI RMF function names) as mappings, never as claims of compliance.

`tools/check_sync.py` fails CI if this README's count, `llmrev/rules.json` and the
sections in `docs/checklist.md` disagree.

## The versioned checklist

`docs/checklist.md` opens with a ruleset version and date. It is the source of
truth for rule IDs:

- IDs are stable and never reused. Adding or retiring a check bumps the ruleset
  minor version, in the checklist and in `rules.json`, in the same change.
- Every rule's `checklist_anchor` must equal the anchor GitHub generates from its
  checklist heading. The tool reads the checklist at runtime and exits `3` if the
  version, the ID set or an anchor disagrees — a report cannot be produced from a
  mismatched pair.
- Every report header prints `docs/checklist.md @ v<version>` and the file's
  SHA-256, so a review record names the exact ruleset it used.

## How findings are worded, and why

- A finding says what matched, and what a human should confirm next. It does not
  say what the impact is, because a pattern match cannot know.
- Two tiers only: `review` and `note`. There is no severity score, no CVSS, no
  "high" — a line of text cannot support one.
- The words "vulnerable", "exploitable" and "critical" never appear in output. A
  test asserts it.
- The four heuristic checks say so in their own message: line-of-sight, not taint
  analysis.
- Secret-shaped matches are masked (`sk-…REDACTED`) in every format.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

61 tests, no network, no fixtures generated at runtime. They cover the rule
schema and wording, the checklist sync and its failure modes, the walk (binary
skip, pruned directories, size cap, symlinks, CRLF, unicode), one expected
file-and-line per check, the clean fixture producing zero findings, the four
heuristics with and without their guards, redaction in all three formats, the CLI
exit codes and rule selection, JSON determinism, and an AST scan that fails if a
network-capable module is imported.

CI runs `tools/check_sync.py`, the suite and `tools/check_fixtures.py` on Python
3.9 and 3.12, with every action pinned by commit SHA.

## What this is not

- **It flags for review; it does not prove exploitation.** Every line it prints
  is a pattern in the target's text. A human confirms or dismisses it, and the
  review record says which.
- **A clean run proves nothing.** It means no pattern in this ruleset matched the
  text in this directory. See `docs/scope.md`.
- **It is a static text scanner.** It never runs the target, never imports its
  modules, never calls a model API, never contacts a network, and writes nothing
  except the report file you name. Nothing leaves the machine.
- **Model-version rot is real.** Rules are dated and versioned. A rule that stops
  matching because the ecosystem moved is retired deliberately, with the change
  recorded in `CHANGELOG.md` — never left in place to pad the count.
- **R03, R04, R07 and R12 are guesses about control flow**, not data-flow
  analysis. They look for a model-derived value and a sink in the same function
  block, with a few named guards. A determined codebase will defeat them.
- **Out of reach:** prompts assembled at runtime from a database or a hosted
  prompt manager, dynamic configuration, generated or compiled code, files over
  the size cap, and anything the scanner cannot read as text.
- **Not a substitute for manual review, a threat model or a penetration test.**
  It is the first hour of a review, not the review.

## Legal and ethical use

Run it on code you own or have written permission to review. It reads files and
prints them back; it does not attack anything, and it cannot reach a network. If
you paste a report into a client deliverable, read the `match` lines first — they
are code fragments, and `--show-secrets` output can contain a live credential.
Licensed MIT, no warranty.

## Contributing

See `CONTRIBUTING.md`. Adding a check is one rule object, one checklist section, a
fixture pair and a test; then `python3 tools/check_sync.py` and the suite. The
most useful issue is a false positive with the shape of code that caused it.

## Roadmap

- Framework-shaped checks (LangChain, LlamaIndex, the OpenAI and Vercel AI SDKs)
  once real code shows which shapes matter.
- A per-finding `--explain` that prints the checklist section into the report.
- More guards, driven by reported false positives rather than by guesswork.
- No severity scores. That is a design decision, not a backlog item.

## Licence

MIT © 2026 Tariq Sumatri. See `LICENSE`.
