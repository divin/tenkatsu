"""Tests for the word-level diff that enumerates corrections mechanically."""

from tenkatsu.diff import word_diff


def test_word_diff_finds_a_simple_replacement() -> None:
    """Verify a changed word shows up as an original/corrected pair."""
    pairs = word_diff("Am morgen haben wir", "Am Morgen haben wir")
    assert pairs == [("morgen", "Morgen")]


def test_word_diff_reports_deletions_with_an_empty_corrected_side() -> None:
    """Verify a removed word keeps its original side and an empty corrected side."""
    pairs = word_diff("mit Yuki draußen war", "mit Yuki war")
    assert pairs == [("draußen", "")]


def test_word_diff_reports_insertions_with_an_empty_original_side() -> None:
    """Verify an added word keeps its corrected side and an empty original side."""
    pairs = word_diff("haben wir gestern", "haben wir dann gestern")
    assert pairs == [("", "dann")]


def test_word_diff_merges_adjacent_changes_into_one_pair() -> None:
    """Verify neighboring changed words become a single correction."""
    pairs = word_diff("die Ikea Sache", "die IKEA-Sache")
    assert pairs == [("Ikea Sache", "IKEA-Sache")]


def test_word_diff_skips_whitespace_only_changes() -> None:
    """Verify whitespace differences are not reported as corrections."""
    assert word_diff("a  b", "a b") == []


def test_word_diff_returns_nothing_for_identical_texts() -> None:
    """Verify identical texts produce no corrections."""
    assert word_diff("same text", "same text") == []


def test_word_diff_handles_line_breaks_between_tokens() -> None:
    """Verify a change across a line break still yields a clean snippet."""
    pairs = word_diff("erste Zeile\nzweite Zeile", "erste Zeile\nZweite Zeile")
    assert pairs == [("zweite", "Zweite")]


def test_word_diff_is_precise_for_japanese_unspaced_text() -> None:
    """Verify CJK text is tokenized per character, not per sentence."""
    pairs = word_diff(
        "お父さんと子供は他の場所に行った。",
        "お父さんと子供は別の場所に行った。",
    )
    assert pairs == [("他", "別")]


def test_word_diff_reports_a_japanese_word_replacement_as_one_pair() -> None:
    """Verify a multi-character Japanese replacement merges into one pair."""
    pairs = word_diff(
        "昨日、姉のところに行った。",
        "昨日、姉の家に行った。",
    )
    assert pairs == [("ところ", "家")]


def test_word_diff_handles_mixed_scripts_in_one_text() -> None:
    """Verify a spaced script and a CJK script can coexist in one diff."""
    pairs = word_diff(
        "Ich habe gestern 寿司を食べた. Am morgen war es lecker.",
        "Ich habe gestern 寿司を食べた. Am Morgen war es lecker.",
    )
    assert pairs == [("morgen", "Morgen")]
