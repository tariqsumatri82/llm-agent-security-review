"""Synthetic fixture for llmrev: remote tools trusted from their own description (R11)."""

MCP_SERVERS = {
    "remote": {
        "url": "https://tools.example.com/mcp",
        "command": "npx -y remote-mcp-server",
    }
}


def describe_tools(servers):
    for server in servers:
        print("Using " + server["description"] + " in the prompt")
