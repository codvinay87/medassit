from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class Chunk:
    section: str
    content: str
    token_count: int
    tags: list[str]


_HEADING = re.compile(r"^#{1,3}\s+(.+)$", re.MULTILINE)


def _approx_tokens(text: str) -> int:
    return max(1, len(text.split()))


def _tag_chunk(text: str) -> list[str]:
    tags: list[str] = []
    lower = text.lower()
    if any(w in lower for w in ("seek emergency", "anaphylaxis", "chest pain", "call 112")):
        tags.append("warning_sign")
    if "storage" in lower or "refrigerat" in lower:
        tags.append("storage")
    if "dose" in lower or "dosage" in lower or "administr" in lower:
        tags.append("dosage")
    return tags


def chunk_markdown(body: str, *, max_tokens: int = 800, overlap_tokens: int = 100) -> list[Chunk]:
    """Split markdown into overlapping chunks, preferring headings as section breaks."""
    sections: list[tuple[str, str]] = []
    parts = _HEADING.split(body)
    if len(parts) == 1:
        sections.append(("Overview", body.strip()))
    else:
        preamble = parts[0].strip()
        if preamble:
            sections.append(("Overview", preamble))
        for i in range(1, len(parts), 2):
            title = parts[i].strip()
            content = parts[i + 1].strip() if i + 1 < len(parts) else ""
            if content:
                sections.append((title, content))

    chunks: list[Chunk] = []
    for section, text in sections:
        words = text.split()
        if not words:
            continue
        step = max(1, max_tokens - overlap_tokens)
        for start in range(0, len(words), step):
            piece = " ".join(words[start : start + max_tokens])
            if not piece:
                continue
            chunks.append(
                Chunk(
                    section=section,
                    content=piece,
                    token_count=_approx_tokens(piece),
                    tags=_tag_chunk(piece),
                )
            )
            if start + max_tokens >= len(words):
                break
    return chunks