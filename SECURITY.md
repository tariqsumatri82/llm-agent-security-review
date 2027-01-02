# Security Policy

## Supported Versions

| Version | Supported |
| --- | --- |
| `0.1.x` / `main` | Yes |

## Security Model

`llmrev` is an **offline static reviewer**: it never executes target code, never calls an LLM/API endpoint, never accesses the network (enforced by a unit test), and masks secret-shaped matches by default unless `--show-secrets` is passed.

## Reporting a Vulnerability

If you discover a security issue (for example, unmasked secret leaks in output, regex DoS, or unsafe path handling):

1. **Please do not open a public issue** with live secrets or exploit details.
2. Report it privately via GitHub's **Security → Report a vulnerability** tab or reach out directly via [LinkedIn](https://www.linkedin.com/in/tariqsumatri/).
3. Include a minimal sanitized sample, command flags, and affected file/line.

We aim to acknowledge reports within **72 hours** and ship fixes with regression tests.
