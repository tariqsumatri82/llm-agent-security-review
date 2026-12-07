"""Synthetic fixture for llmrev: a system prompt with no leak guard (R05)."""

system_prompt = "You are a helpful assistant for Acme support."


def answer(client, question):
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": question},
    ]
    reply = client.chat.completions.create(
        model="gpt-4o-2024-11-20",
        messages=messages,
        max_tokens=200,
        timeout=20,
    )
    return reply.choices[0].message.content
