"""Mechanical word-level diff between the original and corrected text.

The proofreading agent rewrites the text but is bad at reporting every
change it made. This module computes the change list from the two texts
so every correction is guaranteed to be enumerated.
"""

import re
from difflib import SequenceMatcher
from typing import Literal

_TOKEN_PATTERN = re.compile(r"\S+\s*")

# Hiragana, Katakana, and CJK ideographs are written without spaces between
# words, so they are tokenized per character instead of per word.
_CJK_PATTERN = re.compile(
    "[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff00-\uff9f]"
)


def _script_runs(text: str) -> list[tuple[str, bool]]:
    """Split text into consecutive runs of CJK and non-CJK characters.

    Parameters
    ----------
    text : str
        The text to split.

    Returns
    -------
    list of tuple of (str, bool)
        ``(chunk, is_cjk)`` in text order; concatenating the chunks
        rebuilds the original text.
    """
    runs: list[tuple[str, bool]] = []
    for character in text:
        is_cjk = bool(_CJK_PATTERN.match(character))
        if runs and runs[-1][1] == is_cjk:
            runs[-1] = (runs[-1][0] + character, is_cjk)
        else:
            runs.append((character, is_cjk))
    return runs


def _tokenize(text: str) -> list[str]:
    """Split text into tokens suitable for diffing.

    Whitespace-delimited scripts (Latin, Cyrillic, Korean, ...) are
    tokenized per word; unspaced CJK scripts are tokenized per character
    so that a single changed character yields a precise diff pair.

    Parameters
    ----------
    text : str
        The text to tokenize.

    Returns
    -------
    list of str
        Tokens; concatenating all tokens rebuilds the original text.
    """
    tokens: list[str] = []
    for chunk, is_cjk in _script_runs(text):
        if is_cjk:
            tokens.extend(chunk)
        else:
            tokens.extend(_TOKEN_PATTERN.findall(chunk))
    return tokens


def word_diff(original: str, corrected: str) -> list[tuple[str, str]]:
    """Compute the changed snippets between two texts.

    Adjacent changed words are merged into a single pair so a phrase
    rewrite shows up as one correction. Whitespace-only differences are
    not reported.

    Parameters
    ----------
    original : str
        The text before proofreading.
    corrected : str
        The text after proofreading.

    Returns
    -------
    list of tuple of str
        ``(original_snippet, corrected_snippet)`` pairs in text order.
        A deletion yields an empty corrected snippet, an insertion an
        empty original snippet.
    """
    original_tokens = _tokenize(original)
    corrected_tokens = _tokenize(corrected)
    matcher = SequenceMatcher(a=original_tokens, b=corrected_tokens, autojunk=False)

    pairs: list[tuple[str, str]] = []
    for group in _changed_regions(matcher.get_opcodes()):
        original_snippet = "".join(original_tokens[group[0] : group[1]]).strip()
        corrected_snippet = "".join(corrected_tokens[group[2] : group[3]]).strip()
        if not original_snippet and not corrected_snippet:
            continue
        if original_snippet == corrected_snippet:
            continue
        pairs.append((original_snippet, corrected_snippet))
    return pairs


def _changed_regions(
    opcodes: list[
        tuple[Literal["replace", "delete", "insert", "equal"], int, int, int, int]
    ],
) -> list[tuple[int, int, int, int]]:
    """Merge consecutive non-equal opcodes into single changed regions.

    Parameters
    ----------
    opcodes : list of tuple
        OpCodes from SequenceMatcher.get_opcodes(), each
        ``(tag, i1, i2, j1, j2)``.

    Returns
    -------
    list of tuple
        ``(i1, i2, j1, j2)`` regions covering all changed tokens.
    """
    regions: list[tuple[int, int, int, int]] = []
    for tag, i1, i2, j1, j2 in opcodes:
        if tag == "equal":
            continue
        if regions and _touches(regions[-1], (i1, j1)):
            last = regions[-1]
            regions[-1] = (last[0], i2, last[2], j2)
        else:
            regions.append((i1, i2, j1, j2))
    return regions


def _touches(
    region: tuple[int, int, int, int],
    position: tuple[int, int],
) -> bool:
    """Check whether a position continues directly after a changed region.

    Parameters
    ----------
    region : tuple of int
        ``(i1, i2, j1, j2)`` of the previous changed region.
    position : tuple of int
        ``(i1, j1)`` of the next change.

    Returns
    -------
    bool
        True when the next change starts right where the region ended.
    """
    i2 = region[1]
    j2 = region[3]
    return position[0] <= i2 and position[1] <= j2
