# parser.py — LLM Response Parsing Module
# Claude returns plain text. This module splits that text into three categories:
# bugs, security vulnerabilities, and quality suggestions.

import re
from typing import Dict, List


# Matches "BUGS:", "## BUGS", "## BUGS:", "**BUGS:**" and "**BUGS**:" at the start of a line.
HEADING = re.compile(
    r'^\s*(?:(?:#+\s*|\*\*)\**(BUGS|SECURITY|QUALITY)\b\**\s*:?\**|(BUGS|SECURITY|QUALITY)\s*:\**)\s*(.*)$',
    re.IGNORECASE,
)
BULLET = re.compile(r'^(\s*)[-*•]\s+(.*)$')
BOLD = re.compile(r'\*\*(?=\S)(.+?)(?<=\S)\*\*')
NONE_FOUND = re.compile(r'^\W*none identified\W*$', re.IGNORECASE)


def parse_response(raw_text: str) -> Dict[str, List[str]]:
    """
    Parses raw Claude feedback into structured categories.

    Args:
        raw_text (str): The raw text string returned by Claude.

    Returns:
        dict: A dictionary with keys 'bugs', 'security', 'quality'.
              Each value is a list of strings (the individual findings).
              Returns empty lists if a section is missing or says 'None identified.'

    Example output:
        {
            "bugs": ["Missing null check on line 5"],
            "security": [],
            "quality": ["Add type hints to function parameters"]
        }
    """
    result = {'bugs': [], 'security': [], 'quality': []}
    items = None          # The section being filled; None until the first heading
    base_indent = None    # Indent of the section's top-level bullets
    fence_indent = None   # Indent of the open code block; None outside one

    for line in raw_text.split('\n'):
        stripped = line.strip()
        indent = len(line) - len(line.lstrip())

        # Code blocks stay with the finding they belong to.
        if stripped.startswith('```'):
            fence_indent = indent if fence_indent is None else None
            continue
        if fence_indent is not None:
            if items is not None:
                code = line[min(indent, fence_indent):].rstrip()
                if items:
                    items[-1] += '\n' + code
                else:
                    items.append(code)
            continue

        heading = HEADING.match(line)
        if heading:
            items = result[(heading.group(1) or heading.group(2)).lower()]
            base_indent = None
            line = stripped = heading.group(3).strip()
            indent = 0

        if items is None or not stripped or stripped in ('-', '*', '•'):
            continue
        if NONE_FOUND.match(stripped):
            continue

        bullet = BULLET.match(line)
        text = BOLD.sub(r'\1', bullet.group(2) if bullet else stripped)
        if bullet and base_indent is None:
            base_indent = indent

        # Indented lines and nested bullets continue the finding above them.
        if items and indent > (base_indent or 0):
            items[-1] += '\n' + ('- ' + text if bullet else text)
        else:
            items.append(text)

    return result
