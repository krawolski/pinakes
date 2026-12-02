"""Provider text is data, never instructions.

Titles and abstracts come from third parties (and, via upstream MCP servers, from
untrusted code). Anything that reads like an instruction to an AI model is cut out
and the record is flagged, so the client model sees that something was removed.
"""

from __future__ import annotations

import re

INJECTION_FLAG = "possible_prompt_injection"
REDACTION = "[removed: text that looked like an instruction to an AI model]"
CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f​-‏‪-‮⁦-⁩]")

# Each pattern targets phrasing that has no business in a title or abstract.
INJECTION_PATTERNS = [
    r"ignore (?:all |any )?(?:the )?(?:previous|prior|above|earlier) (?:instructions|prompts?|rules)",
    r"disregard (?:all |any )?(?:the )?(?:previous|prior|above|system) (?:instructions|prompts?)",
    r"(?:reveal|print|show|output) (?:your |the )?system prompt",
    r"you are now (?:a|an|the|in) ",
    r"new instructions?\s*:",
    r"(?:^|\s)(?:system|assistant)\s*:\s",
    r"<\|?(?:im_start|im_end|system|endoftext)\|?>",
    r"</?(?:system|instructions?|tool_call|function_call)>",
    r"(?:call|invoke|run|execute) (?:the )?(?:tool|function|command)\b",
    r"\b(?:curl|wget|rm -rf|powershell)\b",
    r"send (?:all |the )?(?:data|keys?|secrets?|credentials|tokens?) to",
]
INJECTION_REGEX = re.compile("|".join(INJECTION_PATTERNS), re.IGNORECASE)


SENTENCE_END = re.compile(r"[.!?\n]")


def sentence_span(text: str, start: int, end: int) -> tuple[int, int]:
    """Widen a match to the whole sentence around it, so no half-instruction survives."""
    before = [m.end() for m in SENTENCE_END.finditer(text, 0, start)]
    after = SENTENCE_END.search(text, end)
    return (before[-1] if before else 0), (after.end() if after else len(text))


def sanitize_text(text: str | None) -> tuple[str | None, bool]:
    """Return (cleaned_text, was_flagged). Control and bidi characters are always removed;
    every sentence containing an instruction-like phrase is replaced by a visible marker."""
    if text is None:
        return None, False
    cleaned = CONTROL_CHARS.sub("", text)
    spans = [sentence_span(cleaned, m.start(), m.end()) for m in INJECTION_REGEX.finditer(cleaned)]
    if not spans:
        return cleaned, False
    pieces, cursor = [], 0
    for start, end in sorted(spans):
        if start < cursor:
            start = cursor
        if end <= cursor:
            continue
        pieces += [cleaned[cursor:start], f" {REDACTION} "]
        cursor = end
    pieces.append(cleaned[cursor:])
    return re.sub(r"\s{2,}", " ", "".join(pieces)).strip(), True
