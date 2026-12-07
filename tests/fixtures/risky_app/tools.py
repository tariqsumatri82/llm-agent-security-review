"""Synthetic fixture for llmrev: an agent with a wide tool surface (R02)."""

from langchain.agents import initialize_agent


def make_agent(llm):
    tools = [
        {"type": "function", "name": "read_file"},
        {"type": "function", "name": "run_shell"},
    ]
    return initialize_agent(tools=tools, llm=llm, shell=True)
