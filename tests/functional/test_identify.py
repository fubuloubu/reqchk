"""Normalization, keywords, and identifier derivation."""

import base64
import hashlib

from reqchk.identify import keywords_in, normalize, requirement_id


def test_keywords_prefer_the_longer_phrase_and_keep_order() -> None:
    # @req zaqoke
    # @req 4uey6b
    # @req y7p5z7
    # @req pcydhu
    text = "The tool MUST NOT wait, and it MUST report, and it MAY stop."
    assert keywords_in(text) == ["MUST NOT", "MUST", "MAY"]


def test_keywords_require_exact_case_and_whole_words() -> None:
    # @req gn2fdt
    # @req ja6ctn
    assert keywords_in("The tool must wait. MUSTARD is not a keyword.") == []
    assert keywords_in("A REQUIRED field SHOULD be present.") == ["REQUIRED", "SHOULD"]


def test_normalize_preserves_case_and_collapses_whitespace() -> None:
    # @req 3s3dxj
    # @req zojzlv
    # @req hwprq7
    assert normalize("  The tool\nMUST   wait. ") == "The tool MUST wait."


def test_normalize_folds_typography_and_compatibility_characters() -> None:
    # @req r5dyqn
    # @req klqyds
    # @req qiu4ba
    curly = normalize("The tool MUST use “quotes” and an em—dash.")
    plain = normalize('The tool MUST use "quotes" and an em-dash.')
    assert curly == plain
    assert normalize("The ﬁle MUST exist.") == normalize("The file MUST exist.")


def test_word_case_and_punctuation_stay_significant() -> None:
    # @req nesqv6
    # @req 6u2h23
    assert normalize("The tool MUST Run.") != normalize("The tool MUST run.")
    assert normalize("The tool MUST run.") != normalize("The tool MUST run!")


def test_identifier_is_a_sha256_base32_prefix() -> None:
    # @req eaiknh
    # @req l7ib7u
    # @req 4usdwz
    # @req scmn7n
    text = "The tool MUST be invocable as req."
    expected = (
        base64.b32encode(hashlib.sha256(text.encode()).digest()).decode().lower()[:6]
    )
    assert requirement_id(text) == expected
    assert requirement_id(text) == requirement_id(text)


def test_identifier_ignores_section_and_changes_with_wording() -> None:
    # @req pqysen
    # @req yvamkj
    # @req q5q3ny
    from reqchk.extract import extract_sentences

    statement = "The tool MUST move."
    assert requirement_id(normalize(statement)) == requirement_id(
        normalize(f"  {statement}  ")
    )
    assert requirement_id(statement) != requirement_id("The tool MUST stay.")
    first = extract_sentences(f"# One\n\n{statement}\n")
    second = extract_sentences(f"# Two\n\n## Inner\n\n{statement}\n")
    assert first[0].section != second[0].section
    assert requirement_id(first[0].normalized) == requirement_id(second[0].normalized)
