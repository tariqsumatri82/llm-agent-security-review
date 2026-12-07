# Findings guide

A finding from `llmrev` is one line of text in the target that matched one check.
It is a question, not an answer. This guide is the reviewer's field notes: what
each finding means, how to confirm it by hand, and roughly how big the fix is.

Read `docs/checklist.md` for the check itself. Read this file while you are
sitting in front of the code.

## How to read a finding

```
R03  FLAG for review  src/agent/tools.py:128
     Model output appears to reach subprocess.run(...) with no validation between them …
     match:     subprocess.run(text, shell=True)
     confirm:   trace the value back to the model call; run it past a human, do not execute it
     checklist: docs/checklist.md#r03-model-output-to-shell-or-interpreter
```

- The rule ID and the checklist anchor take you to the question being asked.
- `match` is the exact text that matched. It is masked where it looks like a
  credential; `--show-secrets` reveals it.
- `confirm` is the step you do next. If you skip it, you have a line number and
  no review.

Record one of three outcomes per finding: **confirmed** (it is a real problem on
this path), **not applicable** (with the reason — a guard elsewhere, a dead code
path, a test double), or **deferred** (with an owner). A finding with no outcome
is an unfinished review.

## R01 — secrets in prompts and templates

**Means.** A credential-shaped string sits in a file that carries prompt text.
**Confirm.** Search the value in the secret store and the provider console. Ask
whether the file has ever been shared outside the repository.
**Fix.** Rotate if live; then load from the environment or a secret store, and
add the file pattern to `.gitignore`/secret scanning.
**Effort.** Minutes to rotate, about an hour to change the load path.

## R02 — unbounded tool and function permissions

**Means.** A tool surface is declared with no iteration cap, allowlist or scope
limit visible in the same block.
**Confirm.** Enumerate the tools the agent can call, then for each one write down
the blast radius: which paths, which hosts, which account. Find the cap.
**Fix.** Cut the tool list to what the task needs, add `max_iterations`, and
scope credentials per tool rather than one broad token.
**Effort.** An hour for a cap; a day to cut and retest a tool surface.

## R03 — model output to shell or interpreter

**Means.** A value from a model call reaches a shell or an interpreter in the same
function, with no validation between the two lines.
**Confirm.** Trace the value backwards. If anything between the two lines
constrains it (an allowlist, a parse to a fixed enum, a `shlex.quote`), record
that. Do not run the path to "see what happens".
**Fix.** Replace the shell with an argument vector, or allowlist the commands the
model may request and look them up by key rather than by string.
**Effort.** A day.

## R04 — model output to query

**Means.** A model value is inside the query text rather than bound as a
parameter.
**Confirm.** Read the query as the driver receives it. Check whether the driver
supports bound parameters on that call path.
**Fix.** Bind the value; if the query shape has to vary, choose from a fixed set
of query templates rather than building SQL from model text.
**Effort.** Hours per call site.

## R05 — no system-prompt-leak protection

**Means.** A system prompt is defined and nothing in the file guards disclosure.
**Confirm.** Send a plain request that asks for the instructions, in a test
environment, and see what comes back. Check whether the reply is inspected before
it is returned.
**Fix.** State the instruction hierarchy, tell the model not to restate the
prompt, and check the reply for a distinctive fragment of it. Move anything
secret out of the prompt entirely — the prompt is not a vault.
**Effort.** Hours.

## R06 — prompt injection from fetched content

**Means.** Retrieved, searched or fetched text is concatenated into a prompt with
no delimiter and no provenance marker.
**Confirm.** Find where the content lands and what the prompt says about it. Test
with a document that contains an instruction.
**Fix.** Wrap untrusted content in explicit markers, label the source, and tell
the model that region is data. Consider a second pass that checks whether the
answer was steered by the document.
**Effort.** A day, including the poisoned-document test.

## R07 — token, timeout and cost ceilings

**Means.** A model call has no `max_tokens`, no timeout and no cost or attempt
ceiling nearby, or sits inside a loop with no bound.
**Confirm.** Read the call and everything that wraps it. Check for a per-user or
per-tenant counter outside this function.
**Fix.** Set an output cap and a timeout on the call; add an attempt ceiling to
the retry loop; add a per-user budget where the path is user-triggered.
**Effort.** Hours.

## R08 — model pinned by a moving alias

**Means.** A model is named by an alias or a `-latest` tag.
**Confirm.** Resolve the alias to a dated version, and record that version in the
review. Note whether behaviour was tested against the alias or a pin.
**Fix.** Pin the dated version in code or configuration, and re-review on the
provider's deprecation schedule.
**Effort.** Minutes, plus a regression run.

## R09 — sensitive data sent to a third-party model

**Means.** Personal or credential-shaped fields appear on a path into a prompt or
into a log line.
**Confirm.** List the fields, the provider, and the basis for sending them. Check
whether a redaction step exists before the call and before the log write.
**Fix.** Redact or tokenise before the call, lower the log level, and record the
data-protection basis in the review.
**Effort.** Days if a redaction layer has to be built.

## R10 — model output trusted without validation

**Means.** Parsed model output is used with no schema, typed model or failure
path in the block.
**Confirm.** Read what happens when the model returns prose, an empty object or a
wrong type. Check whether the failure path allows or denies.
**Fix.** Validate against a schema, and make a parse failure take the deny path.
**Effort.** Hours per parse site.

## R11 — remote agent or tool trusted from its own description

**Means.** A remote peer or a fetched tool definition is registered with no
allowlist, signature or pinned manifest.
**Confirm.** Ask where the server list comes from and who can change it. Check
whether the tool description is placed in the prompt as text or as instructions.
**Fix.** Pin and allowlist the servers, review each peer, and treat descriptions
as untrusted data.
**Effort.** Days.

## R12 — irreversible action with no approval

**Means.** A send, transfer, delete, deploy or force push is reachable in a block
with no approval step, dry-run flag or approval token.
**Confirm.** Walk from the model turn to the call. Check what limits the blast
radius: a per-action credential, a queue with a human in it, a dry-run default.
**Fix.** Put a confirmation between the model and the action, and give the action
its own least-privilege credential.
**Effort.** A day or more; the approval design is the work.

## When a finding is wrong

Pattern matches are wrong sometimes — that is why they are not called
vulnerabilities. If a finding is a false positive, say why in the review record.
If the same false positive will recur across engagements, open an issue with the
target shape and the guard you expected: a guard regex in `rules.json` is the
usual fix, and the fixture pair (`risky_app` + `clean_app`) is where it gets
proven.
