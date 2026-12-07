"""Target walk, pruning, rule dispatch and the finding model."""

from __future__ import annotations

import fnmatch
import os
import re
from dataclasses import dataclass, field
from typing import Dict, Iterator, List, Sequence, Set, Tuple

from . import hooks
from .rules import Rule

DEFAULT_MAX_FILE_SIZE = 1024 * 1024

# Directories that never carry the application's own source.
SKIP_DIRS = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        "node_modules",
        "venv",
        ".venv",
        "env",
        "dist",
        "build",
        "__pycache__",
        ".mypy_cache",
        ".pytest_cache",
        ".tox",
        ".next",
        "site-packages",
        "vendor",
    }
)

# A file "carries prompts" if it is one of these, or if it makes a model call.
PROMPT_BEARING_EXTS = frozenset(
    {".md", ".txt", ".prompt", ".jinja", ".jinja2", ".yaml", ".yml", ".json"}
)
MODEL_MARKER = re.compile(
    r"(chat\.completions|completions\.create|messages\.create|ChatCompletion"
    r"|litellm|openai|anthropic|ollama|genai\.|generate_content|invoke_model)"
)

FUNCTION_START = re.compile(
    r"^\s*(?:async\s+def\s+\w+|def\s+\w+|class\s+\w+"
    r"|export\s+(?:default\s+)?(?:async\s+)?function\s+\w+"
    r"|(?:async\s+)?function\s+\w+"
    r"|const\s+\w+\s*=\s*(?:async\s*)?(?:function\s*)?\(?[^=;]*=>)"
)


class ScanError(Exception):
    """The target cannot be scanned at all."""


@dataclass(frozen=True)
class Finding:
    rule_id: str
    tier: str
    file: str
    line: int
    message: str
    confirm: str
    checklist_anchor: str
    match: str


@dataclass
class ScanResult:
    target: str
    findings: List[Finding] = field(default_factory=list)
    files_scanned: int = 0
    prompt_bearing: int = 0
    rule_ids: List[str] = field(default_factory=list)
    applicable: Set[str] = field(default_factory=set)
    flagged: Set[str] = field(default_factory=set)


def blocks(lines: Sequence[str]) -> List[Tuple[int, int]]:
    """Split a file into rough function blocks (start, end) line ranges."""

    starts = [index for index, line in enumerate(lines) if FUNCTION_START.match(line)]
    if not starts:
        return [(0, len(lines))]
    out: List[Tuple[int, int]] = []
    if starts[0] > 0:
        out.append((0, starts[0]))
    for position, start in enumerate(starts):
        end = starts[position + 1] if position + 1 < len(starts) else len(lines)
        out.append((start, end))
    return out


def _block_for(blocks_list: Sequence[Tuple[int, int]], index: int) -> Tuple[int, int]:
    for start, end in blocks_list:
        if start <= index < end:
            return start, end
    return 0, 0


def _inside(root: str, path: str) -> bool:
    root_real = os.path.realpath(root)
    target = os.path.realpath(path)
    return target == root_real or target.startswith(root_real + os.sep)


def iter_files(root: str, globs: Sequence[str], max_file_size: int) -> Iterator[Tuple[str, str]]:
    """Yield (path, relative path) for every scannable file under ``root``."""

    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = sorted(
            name
            for name in dirnames
            if name not in SKIP_DIRS and not os.path.islink(os.path.join(dirpath, name))
        )
        for name in sorted(filenames):
            path = os.path.join(dirpath, name)
            if os.path.islink(path) and not _inside(root, path):
                continue
            try:
                if os.path.getsize(path) > max_file_size:
                    continue
            except OSError:
                continue
            relpath = os.path.relpath(path, root).replace(os.sep, "/")
            if not any(
                fnmatch.fnmatch(relpath, glob) or fnmatch.fnmatch(name, glob)
                for glob in globs
            ):
                continue
            yield path, relpath


def read_lines(path: str) -> List[str]:
    """Read a text file as lines. Returns an empty list for binaries."""

    try:
        with open(path, "rb") as handle:
            head = handle.read(4096)
            if b"\x00" in head:
                return []
            rest = handle.read()
    except OSError:
        return []
    text = (head + rest).decode("utf-8", errors="replace")
    return text.splitlines()


def _guarded(rule: Rule, pattern, lines: Sequence[str], index: int, block_list) -> bool:
    """A guard regex in the same block, or anywhere in the file, suppresses the match.

    The file-wide fallback exists because the guard is often a constant defined at
    module level (a system prompt, a delimiter) rather than next to the call.
    """

    guards = tuple(rule.guards) + tuple(pattern.guards)
    if not guards:
        return False
    start, end = _block_for(block_list, index)
    block_text = "\n".join(lines[start:end])
    if any(guard.search(block_text) for guard in guards):
        return True
    file_text = "\n".join(lines)
    return any(guard.search(file_text) for guard in guards)


def _regex_findings(rule: Rule, relpath: str, lines: Sequence[str], block_list) -> List[Finding]:
    out: List[Finding] = []
    for index, line in enumerate(lines):
        for pattern in rule.patterns:
            match = pattern.regex.search(line)
            if match is None:
                continue
            if _guarded(rule, pattern, lines, index, block_list):
                break
            out.append(
                Finding(
                    rule_id=rule.id,
                    tier=rule.tier,
                    file=relpath,
                    line=index + 1,
                    message=rule.message_for(pattern),
                    confirm=rule.confirm,
                    checklist_anchor=rule.checklist_anchor,
                    match=match.group(0),
                )
            )
            break
    return out


def scan(
    target: str,
    rules: Sequence[Rule],
    max_file_size: int = DEFAULT_MAX_FILE_SIZE,
) -> ScanResult:
    """Walk ``target`` and run every applicable rule over every text file."""

    if not os.path.isdir(target):
        raise ScanError("not a directory: %s" % target)

    globs: List[str] = []
    for rule in rules:
        for glob in rule.applies_to:
            if glob not in globs:
                globs.append(glob)

    result = ScanResult(target=target, rule_ids=[rule.id for rule in rules])
    for path, relpath in iter_files(target, globs, max_file_size):
        lines = read_lines(path)
        if not lines:
            continue
        result.files_scanned += 1
        suffix = os.path.splitext(path)[1].lower()
        if suffix in PROMPT_BEARING_EXTS or MODEL_MARKER.search("\n".join(lines[:200])):
            result.prompt_bearing += 1
        block_list = blocks(lines)
        for rule in rules:
            if not rule.applies_to_path(relpath):
                continue
            result.applicable.add(rule.id)
            if rule.detection == "hook":
                raw = hooks.run(rule, relpath, lines, block_list)
                for item in raw:
                    result.findings.append(
                        Finding(
                            rule_id=rule.id,
                            tier=rule.tier,
                            file=relpath,
                            line=int(item["line"]),
                            message=str(item["message"]),
                            confirm=rule.confirm,
                            checklist_anchor=rule.checklist_anchor,
                            match=str(item["match"]),
                        )
                    )
            else:
                result.findings.extend(_regex_findings(rule, relpath, lines, block_list))

    result.findings.sort(key=lambda finding: (finding.file, finding.line, finding.rule_id))
    result.flagged = {finding.rule_id for finding in result.findings}
    return result
