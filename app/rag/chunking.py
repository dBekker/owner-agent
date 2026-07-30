"""Чанкинг. Чистая функция без зависимостей — поэтому его можно менять,
опираясь на evals, а не на ощущения (см. evals/README.md).
"""

from __future__ import annotations

import re

_PARAGRAPH = re.compile(r"\n\s*\n")


def split(text: str, *, max_chars: int = 800, overlap: int = 120) -> list[str]:
    """Резать по абзацам; абзац длиннее max_chars — по предложениям с перекрытием.

    Перекрытие нужно, чтобы утверждение, разорванное границей чанка, осталось
    целым хотя бы в одном фрагменте.
    """
    if max_chars <= 0:
        raise ValueError("max_chars must be positive")
    if not 0 <= overlap < max_chars:
        raise ValueError("overlap must be >= 0 and < max_chars")

    chunks: list[str] = []
    buffer = ""

    for paragraph in (p.strip() for p in _PARAGRAPH.split(text) if p.strip()):
        if len(paragraph) > max_chars:
            if buffer:
                chunks.append(buffer)
                buffer = ""
            chunks.extend(_split_long(paragraph, max_chars=max_chars, overlap=overlap))
            continue
        candidate = f"{buffer}\n\n{paragraph}".strip() if buffer else paragraph
        if len(candidate) <= max_chars:
            buffer = candidate
        else:
            chunks.append(buffer)
            buffer = paragraph

    if buffer:
        chunks.append(buffer)
    return chunks


def _split_long(paragraph: str, *, max_chars: int, overlap: int) -> list[str]:
    out: list[str] = []
    start = 0
    step = max_chars - overlap
    while start < len(paragraph):
        out.append(paragraph[start : start + max_chars].strip())
        start += step
    return [c for c in out if c]
