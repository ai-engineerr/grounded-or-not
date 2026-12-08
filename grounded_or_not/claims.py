"""Segment text while retaining source locations."""

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Passage:
    text: str
    start: int
    end: int


# Do not split decimals or common abbreviations.
_BOUNDARY = re.compile(r"(?<!\bMr\.)(?<!\bMs\.)(?<!\bDr\.)(?<!e\.g\.)(?<!i\.e\.)(?<=[.!?])\s+(?=[A-Z0-9])")
_BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")


_QUESTION = re.compile(r"^(?:who|what|where|why|how|which|can|could|does|do(?=\s)(?!\s+not\s+)|did|is|are|must|may|should|would)\b", re.I)
_CONTINUATION = re.compile(r"^(?:only (?:if|when|after|before)|unless|except|provided that|subject to)\b", re.I)


def assertion(text: str) -> bool:
    body = _BULLET.sub("", text).strip()
    return (any(c.isalpha() for c in body) and not body.endswith(("?", ":"))
            and not _QUESTION.match(body))


def passages(text: str):
    groups = []
    current = []
    for number, line in enumerate(text.splitlines(keepends=True), 1):
        if not line.strip() or _BULLET.match(line):
            current = []
        if line.strip():
            if not current:
                groups.append((number, current))
            current.append(line)
    for start, lines in groups:
        group = "".join(lines)
        offset = 0
        for boundary in [*_BOUNDARY.finditer(group), None]:
            if boundary and _CONTINUATION.match(group[boundary.end():]):
                continue
            end = boundary.start() if boundary else len(group)
            raw = group[offset:end]
            content = raw.strip()
            line = start + len(re.findall(r"\r\n|\r|\n", group[:offset]))
            yield Passage(content, line, line + len(content.splitlines()) - 1)
            if boundary:
                offset = boundary.end()


def claims(text: str):
    for passage in passages(text):
        if assertion(passage.text):
            yield re.sub(r"\s+", " ", _BULLET.sub("", passage.text))
