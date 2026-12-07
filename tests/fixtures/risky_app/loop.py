"""Synthetic fixture for llmrev: an unbounded retry loop around a model call (R07)."""


def keep_trying(client, question):
    while True:
        try:
            return client.chat.completions.create(
                model="gpt-4o-2024-11-20",
                messages=[{"role": "user", "content": question}],
            )
        except Exception:
            continue
