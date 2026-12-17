"""Anchors that req anchor injects into built HTML pages."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from reqchk.anchor import ANCHOR_CLASS, STYLE, STYLE_ID, Wanted, anchor_html
from reqchk.identify import qualify, requirement_id
from reqchk.main import main


def _wanted(*statements: str, prefix: str | None = None) -> dict[str, Wanted]:
    wanted: dict[str, Wanted] = {}
    for line, statement in enumerate(statements, start=1):
        identifier = qualify(requirement_id(statement), prefix)
        wanted[identifier] = Wanted(identifier, statement, line)
    return wanted


def _span(statement: str, prefix: str | None = None) -> str:
    identifier = qualify(requirement_id(statement), prefix)
    return f'<span class="{ANCHOR_CLASS}" id="{identifier}">'


def _page(body: str) -> str:
    return (
        "<!doctype html>\n<html><head><title>Spec</title></head>\n"
        f"<body>\n{body}\n</body></html>\n"
    )


def _strip(output: str) -> str:
    """Remove what req anchor inserts, to compare the rest with the input."""
    output = output.replace(STYLE, "")
    while f'<span class="{ANCHOR_CLASS}"' in output:
        start = output.index(f'<span class="{ANCHOR_CLASS}"')
        output = output[:start] + output[output.index(">", start) + 1 :]
        # the matching close is the first </span> after it with no span inside
        close = output.index("</span>", start)
        output = output[:close] + output[close + len("</span>") :]
    return output


def test_sentence_with_inline_markup_is_wrapped() -> None:
    statement = "The tool MUST accept --spec in a link and emphasis."
    source = _page(
        "<p>The tool MUST accept <code>--spec</code> in a "
        '<a href="#x">link</a> and <em>emphasis</em>.</p>'
    )
    output, result = anchor_html(source, _wanted(statement), None)
    # @req mmwwtt code, link, and emphasis text joined into one sentence
    # @req 33f5aq the sentence's derived id matched the live id
    # @req adceo3 a span with that id and the reqchk-req class wraps it
    assert (
        f"<p>{_span(statement)}The tool MUST accept <code>--spec</code> in a "
        '<a href="#x">link</a> and <em>emphasis</em>.</span></p>'
    ) in output
    assert result.anchors == [requirement_id(statement)]


def test_only_the_requirement_sentence_of_a_paragraph_is_wrapped() -> None:
    statement = "A widget MUST be red."
    source = _page("<p>Some context. A widget MUST be red. Then more words.</p>")
    output, _ = anchor_html(source, _wanted(statement), None)
    # @req pi7rhx the paragraph was split, so only the middle sentence is wrapped
    assert f"<p>Some context. {_span(statement)}{statement}</span> Then" in output


def test_list_items_and_block_quotes_are_searched() -> None:
    first = "An item MUST be found."
    second = "A quote MUST be found."
    source = _page(
        f"<ul>\n<li>{first}</li>\n</ul>\n<blockquote>\n<p>{second}</p>\n</blockquote>"
    )
    output, result = anchor_html(source, _wanted(first, second), None)
    # @req pi7rhx list items and block quotations are runs of visible text
    assert f"<li>{_span(first)}{first}</span></li>" in output
    assert f"<p>{_span(second)}{second}</span></p>" in output
    assert len(result.anchors) == 2


def test_sentence_that_starts_inside_an_element_is_widened() -> None:
    statement = "Emphasis MUST work across tags."
    source = _page("<p><em>Emphasis MUST work</em> across tags.</p>")
    output, _ = anchor_html(source, _wanted(statement), None)
    # @req nj3fja the span opens before <em>, so the markup stays nested
    assert f"<p>{_span(statement)}<em>Emphasis MUST work</em> across tags.</span>" in (
        output
    )


def test_sentence_that_ends_inside_an_element_is_widened() -> None:
    statement = "A thing MUST end."
    source = _page("<p>A thing MUST <strong>end. Then</strong> more.</p>")
    output, _ = anchor_html(source, _wanted(statement), None)
    # @req nj3fja the span closes after </strong>, not inside it
    assert f"<p>{_span(statement)}A thing MUST <strong>end. Then</strong></span>" in (
        output
    )


def test_overlapping_widened_ranges_leave_the_second_unanchored() -> None:
    first = "One MUST a."
    second = "Two MUST b."
    source = _page("<p>One MUST <em>a. Two MUST</em> b.</p>")
    output, result = anchor_html(source, _wanted(first, second), None)
    assert _span(first) in output
    # @req bdgg2j the second range would overlap the first, so it is not located
    assert _span(second) not in output
    assert requirement_id(second) not in result.anchors
    assert any("overlaps" in message for message in result.warnings)


def test_excluded_elements_are_not_searched() -> None:
    statement = "Hidden text MUST NOT be anchored."
    hidden = "".join(
        f"<{tag}>{statement}</{tag}>" for tag in ("h2", "pre", "nav", "script", "style")
    )
    table = f"<table><tr><td>{statement}</td></tr></table>"
    source = (
        f"<html><head><title>{statement}</title></head>"
        f"<body>{hidden}{table}</body></html>"
    )
    output, result = anchor_html(source, _wanted(statement), None)
    # @req loywhn heading, pre, table, nav, head, script, and style are skipped
    assert result.anchors == []
    assert output == source


def test_only_the_first_occurrence_on_a_page_is_wrapped() -> None:
    statement = "A duplicate MUST appear once."
    source = _page(f"<p>{statement}</p>\n<p>{statement}</p>")
    output, _ = anchor_html(source, _wanted(statement), None)
    # @req adceo3 a page gets one span per requirement, on the first sentence
    assert output.count(_span(statement)) == 1
    assert output.index(_span(statement)) < output.index(f"<p>{statement}</p>")


def test_an_id_the_page_already_uses_is_not_inserted() -> None:
    statement = "A clash MUST be avoided."
    identifier = requirement_id(statement)
    source = _page(f'<div id="{identifier}"></div>\n<p>{statement}</p>')
    output, result = anchor_html(source, _wanted(statement), None)
    # @req 6iu5js the page already has that id, so no second element gets it
    assert output.count(f'id="{identifier}"') == 1
    assert result.anchors == []
    assert any(identifier in message for message in result.warnings)


def test_a_second_run_leaves_the_page_unchanged() -> None:
    statement = "A rerun MUST be stable."
    once, first = anchor_html(_page(f"<p>{statement}</p>"), _wanted(statement), None)
    twice, second = anchor_html(once, _wanted(statement), None)
    # @req s74qaq the second pass finds its own span and style and adds nothing
    assert twice == once
    assert second.changed is False
    assert second.anchors == first.anchors


def test_style_is_inserted_once_in_head_unless_disabled() -> None:
    statement = "A style MUST be added."
    source = _page(f"<p>{statement}</p>")
    styled, _ = anchor_html(source, _wanted(statement), None)
    # @req egme5k one style element, placed before </head>, with a :target rule
    assert styled.count(f'id="{STYLE_ID}"') == 1
    assert f"{STYLE}</head>" in styled
    assert ":target" in STYLE
    plain, _ = anchor_html(source, _wanted(statement), None, style=False)
    # @req egme5k --no-style leaves the style out
    assert STYLE_ID not in plain
    untouched, _ = anchor_html(_page("<p>No match.</p>"), _wanted(statement), None)
    # @req egme5k a page with no anchor gets no style
    assert STYLE_ID not in untouched


def test_only_the_inserted_markup_changes_the_page() -> None:
    statement = "The bytes MUST stay put."
    source = _page(
        "<!-- a comment -->\r\n<p class='x'>Before &amp; after. "
        f"{statement}</p>\r\n<p>caf&eacute; &#169;</p>"
    )
    output, _ = anchor_html(source, _wanted(statement), None)
    assert output != source
    # @req xfoang removing the span and the style gives back the input exactly
    assert _strip(output) == source


def test_prefix_is_part_of_the_anchor_id() -> None:
    statement = "A prefixed id MUST be used."
    source = _page(f"<p>{statement}</p>")
    output, result = anchor_html(
        source, _wanted(statement, prefix="RQ"), "RQ", display="spec"
    )
    identifier = "RQ-" + requirement_id(statement)
    # @req 7umfwe the qualified id is what the span carries
    assert f'id="{identifier}"' in output
    assert result.anchors == [identifier]


def test_whitespace_differences_fall_back_to_a_compact_match() -> None:
    statement = "Sections MUST be joined by > ."
    source = _page("<p>Sections MUST be joined by <code>&gt;</code>.</p>")
    output, result = anchor_html(source, _wanted(statement), None)
    # @req dxywic the rendered code span lost its spaces, and it is still found
    assert result.anchors == [requirement_id(statement)]
    assert _span(statement) in output


def test_compact_match_does_not_start_inside_a_word() -> None:
    statement = "The tool MUST work."
    source = _page("<p>PreThe tool MUST work.</p>")
    output, result = anchor_html(source, _wanted(statement), None)
    # @req dxywic the only match starts inside a word, so it is refused
    assert result.anchors == []
    assert output == source


SPEC = "# Spec\n\nThe widget MUST be red.\n\nThe gadget MUST be blue.\n"


def _site(root: Path) -> Path:
    site = root / "site"
    (site / "spec").mkdir(parents=True)
    (site / "spec" / "index.html").write_text(
        _page("<p>The widget MUST be red.</p>\n<p>The gadget MUST be blue.</p>"),
        encoding="utf-8",
    )
    (site / "index.html").write_text(_page("<p>Welcome.</p>"), encoding="utf-8")
    return site


def _run(argv: list[str]) -> int:
    with pytest.raises(SystemExit) as exited:
        main(argv)
    code = exited.value.code
    return 0 if code is None else int(code)


def test_cli_anchors_every_page_and_reports(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (project / "SPECIFICATION.md").write_text(SPEC, encoding="utf-8")
    site = _site(project)
    (project / "src" / "keep.py").write_text("VALUE = 1\n", encoding="utf-8")
    outside = {
        path: path.read_bytes()
        for path in project.rglob("*")
        if path.is_file() and site not in path.parents
    }
    # @req re7lnb the site directory is the one positional argument
    code = _run(["anchor", "site"])
    captured = capsys.readouterr()
    assert code == 0
    spec_page = (site / "spec" / "index.html").read_text(encoding="utf-8")
    # @req cgawci the nested page was found without --page
    assert _span("The widget MUST be red.") in spec_page
    assert _span("The gadget MUST be blue.") in spec_page
    # @req e3mwzz the last line gives anchored and live counts
    assert captured.out.strip().splitlines()[-1] == "2 of 2 requirements anchored."
    # @req oxk5b5 every live requirement was located, so the exit is 0
    # @req 6enbhy nothing outside the site directory changed
    assert {
        path: path.read_bytes()
        for path in project.rglob("*")
        if path.is_file() and site not in path.parents
    } == outside


def test_cli_page_option_limits_the_pages(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (project / "SPECIFICATION.md").write_text(SPEC, encoding="utf-8")
    site = _site(project)
    (site / "other.html").write_text(
        _page("<p>The widget MUST be red.</p>"), encoding="utf-8"
    )
    # @req neqqcm --page given twice is accepted
    code = _run(["anchor", "site", "--page", "spec/index.html", "--page", "index.html"])
    assert code == 0
    # @req rorkl6 spec/index.html resolved inside site and was anchored
    assert _span("The widget MUST be red.") in (site / "spec" / "index.html").read_text(
        encoding="utf-8"
    )
    # @req rorkl6 a page not named by --page was not read
    assert ANCHOR_CLASS not in (site / "other.html").read_text(encoding="utf-8")
    capsys.readouterr()


def test_cli_unlocated_requirement_warns_and_exits_1(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    spec = SPEC + "\nThe sprocket MUST spin.\n"
    (project / "SPECIFICATION.md").write_text(spec, encoding="utf-8")
    _site(project)
    code = _run(["anchor", "site", "--format", "json"])
    captured = capsys.readouterr()
    missing = requirement_id("The sprocket MUST spin.")
    # @req m3z2gv the unlocated requirement makes the exit status 1
    assert code == 1
    # @req dojnvr the warning names the identifier on stderr
    assert f"warning: {missing} was not found in any page" in captured.err
    payload = json.loads(captured.out)
    # @req nccw67 the JSON object has exactly these keys
    assert set(payload) == {
        "command",
        "ok",
        "requirements",
        "anchored",
        "pages",
        "unlocated",
    }
    assert payload["command"] == "anchor"
    # @req msdbaw ok is false because one requirement was not located
    assert payload["ok"] is False
    assert payload["requirements"] == 3
    assert payload["anchored"] == 2
    assert [item["id"] for item in payload["unlocated"]] == [missing]
    assert payload["pages"][0]["path"] == "spec/index.html"


def test_cli_unchanged_page_is_not_written(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (project / "SPECIFICATION.md").write_text(SPEC, encoding="utf-8")
    site = _site(project)
    welcome = site / "index.html"
    os.utime(welcome, ns=(1_000_000_000, 1_000_000_000))
    assert _run(["anchor", "site"]) == 0
    # @req crcroq the page with no requirement kept its old modification time
    assert welcome.stat().st_mtime_ns == 1_000_000_000
    capsys.readouterr()


def test_cli_page_that_is_not_utf8_is_left_alone(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (project / "SPECIFICATION.md").write_text(SPEC, encoding="utf-8")
    site = _site(project)
    broken = site / "broken.html"
    broken.write_bytes(b"<p>The widget MUST be red. \xff</p>")
    assert _run(["anchor", "site"]) == 0
    captured = capsys.readouterr()
    # @req aj5kpd a warning on stderr, and the bytes are unchanged
    assert "broken.html is not valid UTF-8" in captured.err
    assert broken.read_bytes() == b"<p>The widget MUST be red. \xff</p>"


@pytest.mark.parametrize("kind", ["missing", "file"])
def test_cli_bad_site_exits_2(
    project: Path, capsys: pytest.CaptureFixture[str], kind: str
) -> None:
    (project / "SPECIFICATION.md").write_text(SPEC, encoding="utf-8")
    if kind == "file":
        (project / "site").write_text("", encoding="utf-8")
    code = _run(["anchor", "site"])
    captured = capsys.readouterr()
    # @req opsqsi a missing site or a site that is a file exits 2
    assert code == 2
    assert captured.out == ""
    assert "site" in captured.err


@pytest.mark.parametrize("kind", ["missing", "directory"])
def test_cli_bad_spec_exits_2(
    project: Path, capsys: pytest.CaptureFixture[str], kind: str
) -> None:
    _site(project)
    if kind == "directory":
        (project / "SPECIFICATION.md").mkdir()
    code = _run(["anchor", "site"])
    captured = capsys.readouterr()
    # @req n5set4 a missing or directory specification exits 2
    assert code == 2
    assert captured.out == ""


@pytest.mark.parametrize("page", ["../SPECIFICATION.md", "nope.html"])
def test_cli_bad_page_exits_2(
    project: Path, capsys: pytest.CaptureFixture[str], page: str
) -> None:
    (project / "SPECIFICATION.md").write_text(SPEC, encoding="utf-8")
    _site(project)
    code = _run(["anchor", "site", "--page", page])
    captured = capsys.readouterr()
    # @req xz24zo a page outside the site, or a missing page, exits 2
    assert code == 2
    assert captured.out == ""


@pytest.mark.skipif(shutil.which("zensical") is None, reason="zensical not installed")
def test_zensical_build_then_anchor(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (project / "SPECIFICATION.md").write_text(SPEC, encoding="utf-8")
    (project / "docs").mkdir()
    (project / "docs" / "index.md").write_text(SPEC, encoding="utf-8")
    (project / "zensical.toml").write_text(
        '[project]\nsite_name = "t"\ndocs_dir = "docs"\nsite_dir = "site"\n',
        encoding="utf-8",
    )
    subprocess.run(["zensical", "build", "--clean"], check=True, cwd=project)
    # @req 33f5aq the sentences Zensical rendered produce the live identifiers
    assert _run(["anchor", "site", "--page", "index.html"]) == 0
    page = (project / "site" / "index.html").read_text(encoding="utf-8")
    assert _span("The widget MUST be red.") in page
    assert _span("The gadget MUST be blue.") in page
    capsys.readouterr()
