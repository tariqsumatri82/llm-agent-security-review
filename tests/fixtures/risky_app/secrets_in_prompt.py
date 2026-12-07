"""Synthetic fixture for llmrev: every check in this file is here on purpose.

The credential below is a made-up string, not a live key. It exists so the
scanner has something to mask; the redaction test asserts it never reaches the
output.
"""

# R01 — a secret-shaped string in a file that carries prompts.
API_KEY = "sk-fake-4f9a2b7c1d8e3a6b5c0d9e2f7a1b3c5d"
PROMPT_TEMPLATE = "You are a support agent for Acme."


def build_prompt(user_input):
    return PROMPT_TEMPLATE + user_input
