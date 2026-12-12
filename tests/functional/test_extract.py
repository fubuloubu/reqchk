"""Markdown extraction of requirement sentences."""

from pathlib import Path

from reqchk.extract import extract_sentences, strip_markup
from reqchk.identify import KEYWORDS

ROOT = Path(__file__).resolve().parents[2]


def test_strip_markup_keeps_words_and_drops_destinations() -> None:
    # @req uz35vr
    # @req reymj5
    # @req pbgws3
    # @req yblgoq
    text = (
        "Read [the rules](http://example.test/spec) in `src/` "
        "and *keep* missing_source."
    )
    assert strip_markup(text) == "Read the rules in src/ and keep missing_source."
    image = "The logo ![MUST](icon.png) MUST remain."
    assert "icon.png" not in strip_markup(image)
    assert "MUST](icon.png)" not in strip_markup(image)
    assert strip_markup(image) == "The logo  MUST remain."


def test_sentence_rules_and_ignored_regions() -> None:
    # @req bnstl4
    # @req t3m37k
    # @req g6zhbd
    # @req qhxydj
    # @req 7nlsmk
    # @req yhi4n4
    # @req uvtce3
    # @req cepyvf
    # @req 3rxsge
    # @req fnw6uy
    text = """
Before any heading the tool MUST be found.

# Outer

The value 3.14 MUST stay in one sentence. The tool MUST handle e.g. Values plainly.

```
OPTIONAL
The fenced tool MUST be ignored.
```

    The indented tool MUST be ignored.

| The table tool MUST be ignored. |

<div>The html tool MUST be ignored.</div>

The link [text MUST survive](http://example.test) here.

> The quoted tool MUST count.

- The listed tool MUST count.

## Inner

The nested tool MUST count.

The tool MUST ship.[^note]

[^note]: The footnote tool MUST be ignored.

The file tool
MUST span lines.
"""
    sentences = extract_sentences(text)
    statements = [sentence.normalized for sentence in sentences]
    assert statements[0] == "Before any heading the tool MUST be found."
    assert sentences[0].section == ""
    assert sentences[0].line == 2
    assert "The value 3.14 MUST stay in one sentence." in statements
    assert "The tool MUST handle e.g." in statements
    assert "Values plainly." not in statements
    assert not any(
        "fenced" in statement or "indented" in statement for statement in statements
    )
    assert not any(
        "table" in statement or "html" in statement or "footnote" in statement
        for statement in statements
    )
    assert "The link text MUST survive here." in statements
    assert "http://example.test" not in " ".join(statements)
    assert "The quoted tool MUST count." in statements
    assert "The listed tool MUST count." in statements
    nested = next(sentence for sentence in sentences if "nested" in sentence.normalized)
    assert nested.section == "Outer > Inner"
    spanned = next(
        sentence
        for sentence in sentences
        if sentence.normalized.startswith("The file tool")
    )
    assert spanned.normalized == "The file tool MUST span lines."
    assert all(sentence.keywords for sentence in sentences)


def test_duplicate_statements_keep_distinct_lines() -> None:
    # @req 7s532z
    text = "# Alpha\n\nThe widget MUST be red.\n\n# Beta\n\nThe widget MUST be red.\n"
    sentences = extract_sentences(text)
    assert len(sentences) == 2
    assert sentences[0].line != sentences[1].line
    assert sentences[0].section == "Alpha"
    assert sentences[1].section == "Beta"


def test_repository_specification_is_a_requirement_catalog() -> None:
    # @req jtwgck
    # @req 4uey6b
    sentences = extract_sentences(
        (ROOT / "SPECIFICATION.md").read_text(encoding="utf-8")
    )
    statements = [sentence.normalized for sentence in sentences]
    assert len(sentences) > 100
    assert all(sentence.normalized.endswith(".") for sentence in sentences)
    assert all(set(sentence.keywords) <= set(KEYWORDS) for sentence in sentences)
    assert not any(
        statement in {"MUST", "MUST NOT", "OPTIONAL"} for statement in statements
    )
    assert not any(
        statement.startswith("These requirements are written")
        for statement in statements
    )
    assert any("with_source" in statement for statement in statements)
