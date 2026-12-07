"""The four checks that need control-flow heuristics rather than a regex.

Each hook returns plain dicts (``line``, ``message``, ``match``); the engine turns
them into findings. The heuristics are line-of-sight, not data-flow analysis, and
every message says so.
"""

from __future__ import annotations

import re
from typing import Dict, List, Sequence, Tuple

# A value that came out of a model call, by the names it is usually given.
SOURCE = re.compile(
    r"\b(response|completion|completions|resp|llm_output|llm_response|reply|answer|output)\b"
    r"|message\.content"
)
ASSIGN = re.compile(r"^\s*([A-Za-z_]\w*)\s*=\s*(.+)$")
VALIDATION = re.compile(
    r"(validate|sanitise|sanitize|shlex\.quote|allowlist|allow_list|whitelist"
    r"|re\.fullmatch|re\.match\(|is_valid|is_safe|escape|check_|schema"
    r"|allowed_commands|allowed|permitted)",
    re.IGNORECASE,
)
STR_LITERAL = re.compile(r"\"[^\"\n]*\"|'[^'\n]*'")
F_STRING = re.compile(r"\bf\"[^\"\n]*\"|\bf'[^'\n]*'")
PLACEHOLDER = re.compile(r"\?|%s|%\(\w+\)s|:\w+")
CEILING = re.compile(
    r"max_tokens|max_output_tokens|max_completion_tokens|max_new_tokens"
    r"|timeout|deadline|max_cost|budget|max_retries|max_attempts",
    re.IGNORECASE,
)
APPROVAL = re.compile(
    r"approv|confirm\(|input\(|dry[_-]?run|human|sign_off|signoff|two_man"
    r"|approval_token|require_approval",
    re.IGNORECASE,
)
UNBOUNDED_LOOP = re.compile(r"^\s*(while\s+True\s*:|for\s+\w+\s+in\s+range\(|loop\s*\{)")
SWALLOWED_ERROR = re.compile(
    r"except\s*(?:Exception|BaseException)?\s*(?:as\s+\w+)?\s*:\s*pass"
    r"|catch\s*\([^)]*\)\s*\{\s*\}"
)


def _tainted(lines: Sequence[str], start: int, end: int) -> Dict[str, int]:
    """Names assigned from a model-derived value inside one block."""

    tainted: Dict[str, int] = {}
    for index in range(start, end):
        match = ASSIGN.match(lines[index])
        if match and SOURCE.search(match.group(2)):
            tainted[match.group(1)] = index
    return tainted


def _mention(line: str, names) -> bool:
    return any(re.search(r"\b%s\b" % re.escape(name), line) for name in names)


def _finding(line_index: int, message: str, line: str) -> dict:
    return {"line": line_index + 1, "message": message, "match": line.strip()[:180]}


def _r03(rule, lines: Sequence[str], blocks: Sequence[Tuple[int, int]]) -> List[dict]:
    """Model output reaching a shell or an interpreter."""

    found: List[dict] = []
    for start, end in blocks:
        tainted = _tainted(lines, start, end)
        for index in range(start, end):
            line = lines[index]
            for pattern in rule.patterns:
                if not pattern.regex.search(line):
                    continue
                source_line = None
                if SOURCE.search(line):
                    source_line = index
                elif _mention(line, tainted):
                    source_line = max(tainted[name] for name in tainted if _mention(line, [name]))
                if source_line is None:
                    continue
                if VALIDATION.search(line):
                    break
                if any(
                    VALIDATION.search(lines[between])
                    for between in range(source_line + 1, index)
                ):
                    break
                found.append(_finding(index, rule.message_for(pattern), line))
                break
    return found


def _concat_evidence(line: str) -> bool:
    """The query text is being built with the model value inside it."""

    outside = STR_LITERAL.sub("", line)
    if F_STRING.search(line):
        return True
    if ".format(" in outside:
        return True
    return bool(re.search(r"(%|\+)\s*[\w(\[]", outside))


def _r04(rule, lines: Sequence[str], blocks: Sequence[Tuple[int, int]]) -> List[dict]:
    """Model output concatenated into a query."""

    found: List[dict] = []
    for start, end in blocks:
        tainted = _tainted(lines, start, end)
        for index in range(start, end):
            line = lines[index]
            pattern = next((p for p in rule.patterns if p.regex.search(line)), None)
            if pattern is None:
                continue
            names = [name for name in tainted if _mention(line, [name])]
            if not names and not SOURCE.search(line):
                continue
            if _concat_evidence(line):
                found.append(_finding(index, rule.message_for(pattern), line))
                continue
            outside = STR_LITERAL.sub("", line)
            literals = STR_LITERAL.findall(line)
            bound = (bool(SOURCE.search(outside)) or _mention(outside, names)) and any(
                PLACEHOLDER.search(literal) for literal in literals
            )
            if bound:
                continue
            found.append(_finding(index, rule.message_for(pattern), line))
    return found


def _call_extent(lines: Sequence[str], start: int, end: int, limit: int = 40) -> int:
    """Where the arguments of a call starting on ``start`` stop."""

    depth = lines[start].count("(") - lines[start].count(")")
    index = start + 1
    while depth > 0 and index < end and index - start < limit:
        depth += lines[index].count("(") - lines[index].count(")")
        index += 1
    if depth <= 0:
        return index
    return min(start + 5, end)


def _r07(rule, lines: Sequence[str], blocks: Sequence[Tuple[int, int]]) -> List[dict]:
    """A model call with no token, timeout or cost ceiling near it."""

    found: List[dict] = []
    for start, end in blocks:
        block_text = "\n".join(lines[start:end])
        has_call = False
        for index in range(start, end):
            line = lines[index]
            pattern = next((p for p in rule.patterns if p.regex.search(line)), None)
            if pattern is None:
                continue
            has_call = True
            extent = "\n".join(lines[index : _call_extent(lines, index, end)])
            if CEILING.search(extent):
                continue
            found.append(_finding(index, rule.message_for(pattern), line))
        if has_call and not CEILING.search(block_text):
            for index in range(start, end):
                if UNBOUNDED_LOOP.match(lines[index]):
                    found.append(_finding(index, rule.message, lines[index]))
                    break
    return found


def _r12(rule, lines: Sequence[str], blocks: Sequence[Tuple[int, int]]) -> List[dict]:
    """An irreversible action with no approval step in the same block."""

    found: List[dict] = []
    for start, end in blocks:
        block_text = "\n".join(lines[start:end])
        guarded = bool(APPROVAL.search(block_text))
        for index in range(start, end):
            line = lines[index]
            pattern = next((p for p in rule.patterns if p.regex.search(line)), None)
            if pattern is None:
                continue
            if not guarded:
                found.append(_finding(index, rule.message_for(pattern), line))
        for index in range(start, end):
            if not SWALLOWED_ERROR.search(lines[index]):
                continue
            window = "\n".join(lines[max(start, index - 2) : index + 3])
            if any(pattern.regex.search(window) for pattern in rule.patterns):
                found.append(_finding(index, rule.message, lines[index]))
    return found


HOOKS = {"R03": _r03, "R04": _r04, "R07": _r07, "R12": _r12}


def run(rule, relpath: str, lines: Sequence[str], blocks: Sequence[Tuple[int, int]]) -> List[dict]:
    hook = HOOKS.get(rule.id)
    if hook is None:
        raise KeyError("rule %s is declared as a hook but has no hook implementation" % rule.id)
    return hook(rule, lines, blocks)
