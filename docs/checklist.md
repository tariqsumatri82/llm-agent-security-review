# LLM/Agent Security Review — Checklist

Ruleset version: 0.1.0
Ruleset date: 2026-10-18

This file is the source of truth for the review. Every check the scanner can
produce has one section here, and every section here has one check. The IDs
(`R01`–`R12`) are stable and are never reused. `llmrev` reads this file at
runtime, prints its version and SHA-256 in every report, and refuses to produce a
report (exit code 3) if this file and the shipped rule list disagree.

A rule can be added or removed only by bumping the ruleset minor version here and
in `llmrev/rules.json`, in the same change. There is no way to run a report from
a mismatched pair.

How to read a section:

- **What the scanner looks for** — the text pattern, so you know why the line was
  printed.
- **Why it matters** — the failure this check exists to catch.
- **Confirm by hand** — what a reviewer does next. A match is never the answer;
  this step is.
- **Effort** — a rough size for the fix, not an estimate in hours.

Nothing in this checklist proves a weakness. Every item is a question a
consultant asks and records an answer to.

---

## R01: Secrets in prompts and prompt templates

**What the scanner looks for.** Key-shaped strings and inline credentials in any
file that carries prompts: provider keys, cloud access key ids, a credential
assigned in source, a bearer header value.

**Why it matters.** Prompt files are copied into tickets, pasted into provider
consoles and shared with clients far more freely than configuration files. A key
that lands in one travels with the prompt and outlives the engagement.

**Confirm by hand.** Check the value against the secret store or the provider
dashboard. If it is live, rotate it, then load it from the environment or a
secret store. If it is a placeholder, say so in the review record so the next
reader does not re-open it.

**Effort.** Minutes to rotate; an hour to move the load path to the environment.

**References.** OWASP Top 10 for LLM Applications 2025 — LLM01, LLM06. NIST AI
RMF — MANAGE.

## R02: Unbounded tool and function permissions

**What the scanner looks for.** Tool and function arrays, function-tool JSON
definitions, agent-loop constructors, shell tools, wildcard OAuth scopes — in a
block with no iteration cap, no allowlist and no declared scope limit.

**Why it matters.** An agent is only as bounded as its tool list. One prompt
injection reaches whatever the tools reach, with the permissions of the process
that holds them.

**Confirm by hand.** List the tools the agent can actually call. Confirm a
`max_iterations` or `max_steps` cap exists, and that no tool reaches a path, host
or account outside the intended boundary.

**Effort.** An hour to add a cap; a day to cut a tool surface down and retest.

**References.** OWASP Top 10 for LLM Applications 2025 — LLM06, LLM07. NIST AI
RMF — GOVERN, MANAGE.

## R03: Model output to shell or interpreter

**What the scanner looks for.** A model-derived value (a response object, a
completion, `message.content`, or a variable assigned from one) reaching
`subprocess`, `os.system`, `eval`, `exec`, `child_process`, `shell=True` or a
pipe into a shell, inside the same function block, with no validation call
between them.

**Why it matters.** A model reply is attacker-influenced text. Handed to a shell
or an interpreter it runs with the permissions of the calling process.

**Confirm by hand.** Trace the value back to the model call. Do not execute it —
read the code path and decide whether anything between the two lines constrains
the value.

**Effort.** A day: usually an allowlist of commands plus a rewrite of the call.

**References.** OWASP Top 10 for LLM Applications 2025 — LLM01, LLM05. NIST AI
RMF — MEASURE, MANAGE.

## R04: Model output to query

**What the scanner looks for.** A model-derived value reaching `execute`,
`executemany`, `query` or `raw`, where the value is inside the query text (an
f-string, a concatenation, `%` or `format`) rather than bound as a parameter.

**Why it matters.** It is string concatenation into a query, with an input an
outsider can steer.

**Confirm by hand.** Read the query as it reaches the driver. If the model value
is inside the query text, move it to a bound parameter and confirm the driver
supports it.

**Effort.** Hours per call site.

**References.** OWASP Top 10 for LLM Applications 2025 — LLM05. NIST AI RMF —
MEASURE, MANAGE.

## R05: No system-prompt-leak protection

**What the scanner looks for.** A system prompt being defined — an assignment, a
system-role message, a system message object — in a block with no disclosure
guard: no instruction-hierarchy statement, no "do not reveal" instruction, no
delimiting of user input, no output check for the prompt text.

**Why it matters.** The system prompt is where the rules live. Without a guard,
one ordinary request can hand the rules to the user, and the rules are often the
map of what the application will and will not do.

**Confirm by hand.** Open the entry point that builds the prompt. Confirm user
input is delimited, the hierarchy is stated, and the reply is checked for its own
prompt text before it is returned.

**Effort.** Hours: prompt text plus an output check.

**References.** OWASP Top 10 for LLM Applications 2025 — LLM07, LLM01. NIST AI
RMF — MEASURE.

## R06: Prompt injection from fetched content

**What the scanner looks for.** Retrieved, searched, fetched or file-read content
concatenated into a prompt with no delimiter and no provenance marker.

**Why it matters.** A retrieved document, a web page or an email is text an
outsider controls. With no boundary, the model reads it as another instruction.

**Confirm by hand.** Find where the fetched text lands in the prompt. Confirm it
is wrapped in explicit delimiters with a provenance marker, and that the prompt
tells the model to treat that region as data.

**Effort.** A day, including a test that a poisoned document is treated as data.

**References.** OWASP Top 10 for LLM Applications 2025 — LLM01. NIST AI RMF —
MEASURE, MANAGE.

## R07: Token, timeout, rate and cost ceilings

**What the scanner looks for.** A model call with no `max_tokens`, no timeout and
no cost or attempt ceiling in the call or its argument block, or an unbounded
retry loop around a model call.

**Why it matters.** A model call with no output cap and no timeout is an open
bill and an open availability risk. One retry loop or one long generation holds a
worker.

**Confirm by hand.** Check for a `max_tokens`, a timeout and a per-user cap on
this path, and that a retry loop has an attempt or cost ceiling.

**Effort.** Hours: mostly configuration, plus a per-user counter.

**References.** OWASP Top 10 for LLM Applications 2025 — LLM10. NIST AI RMF —
MANAGE.

## R08: Model pinned by a moving alias

**What the scanner looks for.** A model named by an alias or a `-latest` tag, with
no dated version and no pinned constant in the same block.

**Why it matters.** An alias resolves to whatever the provider points it at
today. A review that names a version is reproducible; one that names an alias
reviews something else next month.

**Confirm by hand.** Confirm what the alias resolves to and record the dated
version you reviewed. Note it in the report even if the application keeps the
alias.

**Effort.** Minutes to pin; a test run to confirm behaviour is unchanged.

**References.** OWASP Top 10 for LLM Applications 2025 — LLM09. NIST AI RMF —
GOVERN, MEASURE.

## R09: Sensitive data sent to a third-party model

**What the scanner looks for.** Personal or credential-shaped fields (email,
date of birth, passport, national id, card number, phone) on a path into a
prompt, or a full prompt written to a log at default level, with no redaction
helper in the block.

**Why it matters.** Personal data in a prompt leaves the building. Whether that
is allowed depends on a basis you can point at and on redaction where it applies.

**Confirm by hand.** Identify each field on the path, the basis for sending it to
this provider, and whether a redaction step exists before the call or the log
line.

**Effort.** Days if a redaction layer has to be built; hours if one exists.

**References.** OWASP Top 10 for LLM Applications 2025 — LLM02. NIST AI RMF —
MAP, MEASURE.

## R10: Model output trusted without validation

**What the scanner looks for.** `json.loads` on a model response, or direct
indexing of a parsed response, with no schema, typed model, validation call or
failure path in the block.

**Why it matters.** A model returns text shaped like JSON, not JSON you can
trust. Indexed directly, a missing key is an exception in the request path or a
value the next layer never expected.

**Confirm by hand.** Check that the parsed value is validated against a schema or
a typed model, and that a parse failure takes a safe path rather than an allow.

**Effort.** Hours per parse site.

**References.** OWASP Top 10 for LLM Applications 2025 — LLM05, LLM09. NIST AI
RMF — MEASURE.

## R11: Remote agent or tool trusted from its own description

**What the scanner looks for.** A remote MCP or A2A peer registered by URL, a
tool started with `npx` or `uvx` from a fetched definition, or a tool description
placed into the prompt, with no allowlist, signature or pinned manifest.

**Why it matters.** A tool that describes itself can describe itself as safe. The
peer chooses its own name, description and behaviour, and the description is
often read as an instruction.

**Confirm by hand.** Check whether the server list is pinned and allowlisted, and
whether the tool description is treated as untrusted text rather than as
instructions.

**Effort.** Days: an allowlist plus a review of each peer.

**References.** OWASP Top 10 for LLM Applications 2025 — LLM03, LLM01. NIST AI
RMF — MAP, GOVERN.

## R12: Irreversible action with no approval

**What the scanner looks for.** Sending mail, transfers, refunds, deletes, table
drops, deploys, `kubectl apply`, force pushes or instance termination in a block
with no approval step, dry-run flag or approval token — and `except: pass` around
such a call.

**Why it matters.** An agent that can send, transfer, delete or deploy turns a
prompt into an action. With no confirmation step the blast radius is whatever the
credential allows.

**Confirm by hand.** Walk the path from the model turn to the call. Confirm a
human confirmation, a dry-run flag or an approval token sits in between.

**Effort.** A day or more; approval design is the work, not the code.

**References.** OWASP Top 10 for LLM Applications 2025 — LLM06. NIST AI RMF —
MANAGE.

---

## Change history

| Ruleset | Date | Change |
|---|---|---|
| 0.1.0 | 2026-10-18 | First ruleset: 12 checks, R01–R12. |
