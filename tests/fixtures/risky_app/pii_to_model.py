"""Synthetic fixture for llmrev: personal data on the way into a prompt (R09)."""


def draft_reply(client, customer):
    prompt = "Write a reply to " + customer["email"] + " about the order for " + customer["dob"]
    reply = client.chat.completions.create(
        model="gpt-4o-2024-11-20",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=300,
        timeout=20,
    )
    return reply.choices[0].message.content
