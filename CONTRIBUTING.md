# Contributing

The most useful contribution to this project is a check that a consultant runs by
hand today and would like the scanner to point at. The second most useful is a
false positive, with the shape of the code that caused it.

## Adding a check

A check is four things, in one pull request:

1. **One rule object in `llmrev/rules.json`.** Copy the shape of an existing rule.
   Required fields: `id`, `title`, `tier`, `applies_to`, `detection`, `patterns`,
   `message`, `why`, `confirm`, `checklist_anchor`, `references`.
   - `tier` is `review` or `note`. There is no severity score: a pattern match
     cannot support one.
   - `detection` is `regex` (declarative, with optional `guards`) or `hook` (needs
     a function in `llmrev/hooks.py`, for line-window or control-flow checks).
   - `guards` are regexes that suppress a match when they appear in the same
     block or anywhere in the file — a validation call, a schema check, an
     approval step. A guard is how a check stays quiet on code that already does
     the right thing.
   - `references` are IDs, not claims: OWASP Top 10 for LLM Applications 2025 item
     IDs and NIST AI RMF function names. Do not describe them as compliance.
2. **One section in `docs/checklist.md`**, headed `## RNN: Title`. The anchor
   GitHub generates from that heading must equal the rule's `checklist_anchor`
   (lowercase, punctuation dropped, spaces to hyphens). The tool refuses to run
   if the two disagree.
3. **A fixture pair.** Add the risky shape to `tests/fixtures/risky_app/` and the
   guarded shape to `tests/fixtures/clean_app/`. `clean_app` must keep producing
   **zero** findings; that is the false-positive guard for the whole ruleset.
4. **A test** in `tests/test_findings.py` that names the rule, the file and the
   line it must fire at, and the shape that must stay quiet.

Then run:

```bash
python3 tools/check_sync.py
python3 -m unittest discover -s tests -v
```

## Rules for the wording

- A finding is a reason to look, never a claim. The words "vulnerable",
  "exploitable" and "critical" do not appear in output, and a test enforces that.
- Say what matched, and say what a human should confirm. If the check cannot know
  something, the `confirm` field says so.
- No invented numbers. No benchmark, star count, customer or certification claims.

## Retiring a check

A check that stops matching because the ecosystem moved is retired deliberately:
delete the rule object and its checklist section in the same change, bump the
ruleset minor version, and record it in `CHANGELOG.md`. Never leave a dead check
in the list to keep the count up.

## Code

- Standard library only, Python 3.9+. No `requirements.txt`, no dependency.
- No network code anywhere in `llmrev/` — an AST test fails the build if a
  network module is imported.
- Keep `llmrev.py` thin: argument parsing lives in `llmrev/cli.py`.
- Two runs over the same tree must produce byte-identical JSON.

## Reporting a false positive

Open an issue with the smallest snippet that reproduces it, what the scanner
printed, and what you expected. Do not paste live credentials: mask them, and say
that you did.
