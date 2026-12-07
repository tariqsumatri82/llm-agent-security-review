"""Synthetic fixture for llmrev: retrieved content concatenated into a prompt (R06)."""

BASE = "Answer the question using the knowledge base."


def answer(client, question, knowledge):
    prompt = BASE + "".join(doc.text for doc in knowledge.retrieve(question))
    reply = client.chat.completions.create(
        model="gpt-4o-2024-11-20",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=300,
        timeout=20,
    )
    return reply.choices[0].message.content
