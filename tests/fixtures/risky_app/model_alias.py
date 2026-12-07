"""Synthetic fixture for llmrev: a model referenced by a moving alias (R08)."""


def classify(client, text):
    reply = client.chat.completions.create(
        model="gpt-4",
        messages=[{"role": "user", "content": text}],
        max_tokens=100,
        timeout=15,
    )
    return reply.choices[0].message.content
