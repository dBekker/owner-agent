from __future__ import annotations

import pytest

from app.rag.chunking import split


def test_short_text_stays_one_chunk():
    assert split("Короткий абзац.") == ["Короткий абзац."]


def test_paragraphs_are_packed_until_limit():
    text = "\n\n".join(["А" * 300, "Б" * 300, "В" * 300])
    chunks = split(text, max_chars=700, overlap=100)

    assert len(chunks) == 2
    assert all(len(c) <= 700 for c in chunks)


def test_long_paragraph_is_split_with_overlap():
    chunks = split("Я" * 2000, max_chars=800, overlap=200)

    assert len(chunks) > 1
    assert all(len(c) <= 800 for c in chunks)
    # перекрытие: суммарная длина больше исходной, значит края повторяются
    assert sum(len(c) for c in chunks) > 2000


def test_empty_input_yields_nothing():
    assert split("   \n\n  ") == []


@pytest.mark.parametrize("max_chars,overlap", [(0, 0), (100, 100), (100, 150), (100, -1)])
def test_invalid_parameters_are_rejected(max_chars, overlap):
    with pytest.raises(ValueError):
        split("текст", max_chars=max_chars, overlap=overlap)
