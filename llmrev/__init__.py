"""llmrev — an LLM/agent security review kit.

Flags patterns in an application's LLM integration for human review. It never
runs the target, never calls a model API and never touches the network.
"""

__version__ = "0.1.0"

# Version of the review ruleset (llmrev/rules.json + docs/checklist.md). Bumped
# whenever a check is added, changed or retired.
RULESET_VERSION = "0.1.0"
