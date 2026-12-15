"""Normalization, keywords, and identifier derivation."""

import base64
import hashlib

from reqchk.identify import keywords_in, normalize, requirement_id


def test_keywords_prefer_the_longer_phrase_and_keep_order() -> None:
    text = "The tool MUST NOT wait, and it MUST report, and it MAY stop."
    # @req zaqoke MUST NOT, MUST, and MAY are the RFC phrases in this sentence
    # @req 4uey6b the result is drawn only from that phrase set
    # @req y7p5z7 MUST NOT is kept whole instead of also matching MUST
    # @req pcydhu the three phrases stay in the order they appear
    assert keywords_in(text) == ["MUST NOT", "MUST", "MAY"]


def test_keywords_require_exact_case_and_whole_words() -> None:
    # @req gn2fdt lowercase must is not a keyword
    # @req ja6ctn MUSTARD is not the whole word MUST
    assert keywords_in("The tool must wait. MUSTARD is not a keyword.") == []
    # @req ja6ctn REQUIRED and SHOULD match as those whole uppercase words
    assert keywords_in("A REQUIRED field SHOULD be present.") == ["REQUIRED", "SHOULD"]


def test_normalize_preserves_case_and_collapses_whitespace() -> None:
    # @req 3s3dxj MUST stays uppercase
    # @req zojzlv the line break and the run of spaces become single spaces
    # @req hwprq7 the leading and trailing spaces are gone
    assert normalize("  The tool\nMUST   wait. ") == "The tool MUST wait."


def test_normalize_folds_typography_and_compatibility_characters() -> None:
    curly = normalize("The tool MUST use “quotes” and an em—dash.")
    plain = normalize('The tool MUST use "quotes" and an em-dash.')
    # @req r5dyqn curly quotes fold onto the ASCII quotes
    # @req klqyds the em dash folds onto the ASCII hyphen
    assert curly == plain
    # @req qiu4ba the compatibility ligature ﬁ folds onto fi
    assert normalize("The ﬁle MUST exist.") == normalize("The file MUST exist.")


def test_word_case_and_punctuation_stay_significant() -> None:
    # @req 6u2h23 a case change is still a different normalized statement
    assert normalize("The tool MUST Run.") != normalize("The tool MUST run.")
    # @req nesqv6 the period and the exclamation mark both remain
    # @req 6u2h23 that punctuation change is a different statement too
    assert normalize("The tool MUST run.") != normalize("The tool MUST run!")


def test_identifier_is_a_sha256_base32_prefix() -> None:
    text = "The tool MUST be invocable as req."
    expected = (
        base64.b32encode(hashlib.sha256(text.encode()).digest()).decode().lower()[:6]
    )
    # @req eaiknh the id is computed from this statement alone
    # @req 4usdwz expected is the first six lowercase base32 characters of sha256
    # @req scmn7n that prefix uses only a-z and 2-7
    assert requirement_id(text) == expected
    # @req l7ib7u the same statement hashes to the same id twice
    assert requirement_id(text) == requirement_id(text)


def test_identifier_ignores_section_and_changes_with_wording() -> None:
    from reqchk.extract import extract_sentences

    statement = "The tool MUST move."
    # @req q5q3ny the id is taken from normalize(), so the padding does not count
    assert requirement_id(normalize(statement)) == requirement_id(
        normalize(f"  {statement}  ")
    )
    assert requirement_id(statement) != requirement_id("The tool MUST stay.")
    first = extract_sentences(f"# One\n\n{statement}\n")
    second = extract_sentences(f"# Two\n\n## Inner\n\n{statement}\n")
    # @req pqysen the two headings differ
    assert first[0].section != second[0].section
    # @req yvamkj the id still comes out of the same normalized sentence
    assert requirement_id(first[0].normalized) == requirement_id(second[0].normalized)
