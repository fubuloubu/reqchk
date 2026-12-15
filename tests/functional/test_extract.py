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


def _statements(text: str) -> list[str]:
    return [sentence.normalized for sentence in extract_sentences(text)]


def test_ignore_marker_skips_one_prose_block() -> None:
    # @req jfjjf5
    # @req pcbkoq
    # @req 52lrwc
    # @req ubyspn
    # @req ro6kkt
    # @req phhwjb
    blank = """
The tool MUST stay.

<!-- reqchk: ignore -->

The tool MUST go. The tool SHOULD also go.

The tool MUST remain.
"""
    assert _statements(blank) == [
        "The tool MUST stay.",
        "The tool MUST remain.",
    ]

    flush = """<!-- reqchk: ignore -->
The key words MUST be interpreted as described in RFC 2119.
# After
The parser MUST keep this sentence.
"""
    sentences = extract_sentences(flush)
    assert [sentence.normalized for sentence in sentences] == [
        "The parser MUST keep this sentence."
    ]
    assert sentences[0].section == "After"
    assert "reqchk" not in sentences[0].normalized

    listed = """
- The listed tool MUST stay.
<!-- reqchk: ignore -->
- The listed tool MUST go.
- The listed tool MUST remain.
"""
    assert _statements(listed) == [
        "The listed tool MUST stay.",
        "The listed tool MUST remain.",
    ]
    assert all("reqchk" not in statement for statement in _statements(listed))

    quoted = """
<!-- reqchk: ignore -->

> The quoted tool MUST go. The quoted tool SHOULD vanish.

> The quoted tool MUST remain.
"""
    assert _statements(quoted) == ["The quoted tool MUST remain."]

    stacked = """
<!-- reqchk: ignore -->

<!-- reqchk: ignore -->

The tool MUST go.

The tool MUST remain.
"""
    assert _statements(stacked) == ["The tool MUST remain."]

    spaced = (
        "   <!-- reqchk: ignore -->  \n\nThe tool MUST go.\n\nThe tool MUST stay.\n"
    )
    assert _statements(spaced) == ["The tool MUST stay."]
    windows = "<!-- reqchk: ignore -->\r\n\r\nThe tool MUST go.\r\n"
    assert _statements(windows) == []

    glued = "The tool MUST stay.\n<!-- reqchk: ignore -->\nThe tool MUST go.\n"
    assert _statements(glued) == ["The tool MUST stay."]
    assert _statements("<!-- reqchk: ignore -->\n") == []
    kept = "The tool MUST stay.\n\n<!-- reqchk: ignore -->\n"
    assert _statements(kept) == ["The tool MUST stay."]


def test_ignore_marker_matches_the_line_exactly() -> None:
    # @req pcbkoq
    # @req bshm3z
    for text in (
        "<!-- reqchk: ignore this -->\n\nThe tool MUST remain.\n",
        "<!-- REQCHK: IGNORE -->\n\nThe tool MUST remain.\n",
        "<!--reqchk: ignore-->\n\nThe tool MUST remain.\n",
        "    <!-- reqchk: ignore -->\n\nThe tool MUST remain.\n",
        "\t<!-- reqchk: ignore -->\n\nThe tool MUST remain.\n",
        "See <!-- reqchk: ignore --> and the tool MUST continue.\n",
        "> <!-- reqchk: ignore -->\n>\n> The quoted tool MUST remain.\n",
        "```\n<!-- reqchk: ignore -->\n```\n\nThe tool MUST remain.\n",
    ):
        assert any("MUST" in statement for statement in _statements(text))

    heading = "<!-- reqchk: ignore -->\n\n# Section\n\nThe tool MUST remain.\n"
    sentences = extract_sentences(heading)
    assert [sentence.normalized for sentence in sentences] == ["The tool MUST remain."]
    assert sentences[0].section == "Section"

    for text in (
        "<!-- reqchk: ignore -->\n\n---\n\nThe tool MUST remain.\n",
        "<!-- reqchk: ignore -->\n\n```\nThe fenced tool MUST be ignored.\n```\n\n"
        "The tool MUST remain.\n",
        "<!-- reqchk: ignore -->\n\n| The table tool MUST be ignored. |\n\n"
        "The tool MUST remain.\n",
        "<!-- reqchk: ignore -->\n\n    The indented tool MUST be ignored.\n\n"
        "The tool MUST remain.\n",
        "<!-- reqchk: ignore -->\n\n[^note]: The footnote tool MUST be ignored.\n\n"
        "The tool MUST remain.\n",
        "<!-- reqchk: ignore -->\n\n<!-- note -->\n\nThe tool MUST remain.\n",
    ):
        statements = _statements(text)
        assert "The tool MUST remain." in statements
        assert not any("ignored" in statement for statement in statements)


def test_other_html_comments_keep_their_region() -> None:
    # @req cumqjl
    # @req btp2zt
    # @req jfjjf5
    separated = "<!-- A note about MUST. -->\n\nThe tool MUST remain.\n"
    assert _statements(separated) == ["The tool MUST remain."]

    swallowed = (
        "<!-- A note about MUST. -->\nThe swallowed tool MUST vanish.\n"
        "# Swallowed\nThe swallowed tool MUST also vanish.\n\n"
        "The tool MUST remain.\n"
    )
    assert _statements(swallowed) == ["The tool MUST remain."]

    block = "<div>\nThe html block tool MUST vanish.\n</div>\n\nThe tool MUST remain.\n"
    assert _statements(block) == ["The tool MUST remain."]

    hidden = "<div>\n<!-- reqchk: ignore -->\n</div>\n\nThe tool MUST remain.\n"
    assert _statements(hidden) == ["The tool MUST remain."]


def test_rfc2119_boilerplate_is_not_a_requirement() -> None:
    # @req ubyspn
    # @req ro6kkt
    # @req jfjjf5
    # @req phhwjb
    classic = (
        'The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", '
        '"SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and '
        '"OPTIONAL" in this document are to be interpreted as described in '
        "RFC 2119. Later words SHOULD keep their ordinary meaning."
    )
    wrapped = (
        "The key words MUST, SHOULD, and MAY in this document are to be\n"
        "interpreted as described in RFC 2119."
    )
    text = (
        "# Widgets\n\n"
        "<!-- reqchk: ignore -->\n\n"
        f"{classic}\n\n"
        "<!-- reqchk: ignore -->\n\n"
        f"{wrapped}\n\n"
        "The widget MUST be red.\n"
    )
    sentences = extract_sentences(text)
    assert [sentence.normalized for sentence in sentences] == [
        "The widget MUST be red."
    ]
    assert sentences[0].section == "Widgets"
    assert "ordinary meaning" not in sentences[0].normalized
    assert "interpreted as described" not in sentences[0].normalized
