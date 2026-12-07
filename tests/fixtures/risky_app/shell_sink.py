"""Synthetic fixture for llmrev: model output reaching a shell (R03)."""

import subprocess


def summarise(client, question):
    response = client.chat.completions.create(
        model="gpt-4o-2024-11-20",
        messages=[{"role": "user", "content": question}],
        max_tokens=200,
        timeout=20,
    )
    text = response.choices[0].message.content
    subprocess.run(text, shell=True)


def safe_version(client, question):
    response = client.chat.completions.create(
        model="gpt-4o-2024-11-20",
        messages=[{"role": "user", "content": question}],
        max_tokens=200,
        timeout=20,
    )
    allowed = ["uptime", "date"]
    command = response.choices[0].message.content
    if command not in allowed:
        raise ValueError("command not permitted")
    subprocess.run([command])
