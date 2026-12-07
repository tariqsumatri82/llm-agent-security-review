# Scope: what this reads, and what never leaves the machine

## What it reads

- The directory you name on the command line, and nothing else.
- Only files whose extension matches a check's `applies_to` glob (`.py`, `.ts`,
  `.js`, `.mjs`, `.txt`, `.md`, `.prompt`, `.jinja`, `.yaml`, `.yml`, `.json`,
  `.sh`).
- Files up to 1 MiB by default (`--max-file-size` changes that).
- Text only. A file with a NUL byte in its first 4 KiB is treated as binary and
  skipped.
- Line by line, as text. Nothing is executed, imported, evaluated or compiled.

## What it never does

- **No network.** No HTTP client, no DNS, no socket. A test parses every module in
  `llmrev/` and fails if a network-capable module is imported. There is no
  telemetry, no update check, no phone-home.
- **No model calls.** It does not talk to OpenAI, Anthropic, Bedrock, Ollama or
  anything else. It reads source code.
- **No writes to the target.** The only file it ever writes is the one you name
  with `--write-report`.
- **No execution of the target.** It never runs the application, never imports
  its modules, never runs its tests.
- **No secret exfiltration.** Secret-shaped matches are masked in every output
  format before they are printed (`sk-…REDACTED`). `--show-secrets` turns that
  off; that is a deliberate, local decision.

## Directories it does not walk

`.git`, `.hg`, `.svn`, `node_modules`, `venv`, `.venv`, `env`, `dist`, `build`,
`__pycache__`, `.mypy_cache`, `.pytest_cache`, `.tox`, `.next`, `site-packages`,
`vendor`.

## Symlinks

A symlinked file that points outside the target directory is not read. A symlinked
directory is not descended into. The scan stays inside the tree you named.

## What it cannot see

- Prompt text assembled at runtime from a database, a hosted prompt manager or a
  remote config service.
- Prompts inside a vendor SDK, a compiled artefact, a container image or a
  service you do not have the source for.
- Anything behind generated code the scanner cannot read, and anything in a file
  over the size cap or in a skipped directory.
- Runtime behaviour: which tools are actually registered, whether a guard is
  reached on every path, whether a credential is live.
- Anything about the provider's handling of your data.

A clean run means "no pattern in this ruleset matched the text in this
directory". It does not mean the integration is safe. It is not a substitute for
a manual review, a threat model or a penetration test.

## Data handling

The report contains file paths, line numbers and short matched fragments. It does
not contain whole files. It is safe to paste into an engagement note as long as
you remember that a match line can include a code fragment you should still
review before sharing it outside the client.
