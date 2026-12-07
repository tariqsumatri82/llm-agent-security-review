"""Synthetic fixture for llmrev: an irreversible action with no approval (R12)."""


def publish(client, draft):
    reply = client.chat.completions.create(
        model="gpt-4o-2024-11-20",
        messages=[{"role": "user", "content": draft}],
        max_tokens=200,
        timeout=20,
    )
    send_email(to="ops@example.com", body=reply.choices[0].message.content)
