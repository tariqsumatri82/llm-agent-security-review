"""Synthetic fixture for llmrev: parsed model output used with no validation (R10)."""

import json


def parse_action(client, text):
    reply = client.chat.completions.create(
        model="gpt-4o-2024-11-20",
        messages=[{"role": "user", "content": text}],
        max_tokens=200,
        timeout=20,
    )
    payload = json.loads(reply.choices[0].message.content)
    return payload["action"]
