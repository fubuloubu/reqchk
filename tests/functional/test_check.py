"""Findings, filters, and exit status for req check."""

import json
import re
from pathlib import Path

from rich.console import Console
from rich.text import Text

from reqchk.check import (
    _finding_renderable,
    _statement_text,
    _summary_line,
    build_check_report,
    execute_check,
    render_text,
)
from reqchk.extract import extract_sentences
from reqchk.identify import requirement_id
from reqchk.refs import Malformed, Reference, Scan


def _scan(
    references: list[Reference] | None = None,
    malformed: list[Malformed] | None = None,
    skipped: list[str] | None = None,
) -> Scan:
    return Scan(references or [], malformed or [], skipped or [], [])


def _report(
    text: str,
    references: list[Reference] | None = None,
    *,
    identifier: str | None = None,
    section: str | None = None,
    keyword: str | None = None,
) -> tuple[int, dict]:
    code, report, message = build_check_report(
        extract_sentences(text),
        "SPECIFICATION.md",
        _scan(references),
        identifier=identifier,
        section=section,
        keyword=keyword,
    )
    assert message is None
    assert report is not None
    return code, json.loads(json.dumps(_payload(report)))


def _payload(report):
    from reqchk.check import report_dict

    return report_dict(report)


def test_gaps_unknown_references_and_malformed_markers() -> None:
    # @req ftrjgo
    # @req fq4pg4
    # @req chskr6
    # @req ku4qqp
    # @req z57qxk
    # @req yw3o74
    # @req mg2ciy
    # @req 7ff2kc
    # @req fe3pvy
    # @req 4cm3tr
    # @req 6ngnap
    # @req 6kaukn
    # @req oo34ji
    # @req ufmhyk
    # @req ob2orf
    # @req b74z3k
    # @req e7uhke
    # @req hzae4p
    # @req ofikzm
    # @req tfdz66
    # @req nqlcac
    text = "The widget MUST be red.\n"
    identifier = requirement_id("The widget MUST be red.")
    references = [
        Reference("source", "src/gone.py", 2, "aaaaaa"),
        Reference("test", "tests/test_gone.py", 4, "aaaaaa"),
        Reference("test", "tests/test_other.py", 8, "bbbbbb"),
    ]
    malformed = [
        Malformed("source", "src/bad.py", 3),
        Malformed("test", "tests/bad.py", 5),
    ]
    code, report, message = build_check_report(
        extract_sentences(text),
        "SPECIFICATION.md",
        _scan(references, malformed, ["src/skip.py"]),
    )
    assert message is None
    assert code == 1
    assert report is not None
    payload = _payload(report)
    assert payload["command"] == "check"
    assert payload["ok"] is False
    categories = [item["category"] for item in payload["findings"]]
    assert categories == [
        "missing-source",
        "missing-test",
        "unknown-reference",
        "unknown-reference",
        "unknown-reference",
        "malformed-reference",
        "malformed-reference",
    ]
    missing_source = payload["findings"][0]
    assert missing_source["id"] == identifier
    assert missing_source["statement"] == "The widget MUST be red."
    assert missing_source["locations"] == [
        {"role": "spec", "path": "SPECIFICATION.md", "line": 1}
    ]
    assert (
        missing_source["action"]
        == "Add a source reference for this requirement, or implement it first."
    )
    assert (
        payload["findings"][1]["action"] == "Add a test reference for this requirement."
    )
    unknown = payload["findings"][2]
    assert unknown["id"] == "aaaaaa"
    assert unknown["statement"] is None
    assert unknown["locations"] == [
        {"role": "source", "path": "src/gone.py", "line": 2}
    ]
    assert unknown["action"] == (
        "Remove this reference or correct the identifier, "
        "because it is not a live requirement."
    )
    malformed_finding = payload["findings"][5]
    assert malformed_finding["id"] is None
    assert malformed_finding["statement"] is None
    assert malformed_finding["locations"] == [
        {"role": "source", "path": "src/bad.py", "line": 3}
    ]
    assert (
        malformed_finding["action"]
        == "Fix this reference so it contains a valid identifier."
    )
    summary = payload["summary"]
    assert summary["requirements"] == 1
    assert summary["missing_source"] == 1
    assert summary["missing_test"] == 1
    assert summary["unknown_reference"] == 3
    assert summary["malformed_reference"] == 2
    assert summary["collision"] == 0
    assert summary["duplicate_statement"] == 0
    assert summary["skipped_files"] == 1
    assert payload["skipped_file_paths"] == ["src/skip.py"]


def test_duplicate_is_reported_and_is_not_blocking() -> None:
    # @req jgcdbb
    # @req auq3r7
    # @req plftsk
    # @req 4c5rmv
    # @req zsjtmi
    # @req kjpwek
    # @req od2umy
    # @req 4l4iej
    text = "The widget MUST be red.\n\nThe widget MUST be red.\n"
    identifier = requirement_id("The widget MUST be red.")
    references = [
        Reference("source", "src/widget.py", 1, identifier),
        Reference("test", "tests/test_widget.py", 1, identifier),
    ]
    code, payload = _report(text, references)
    assert code == 0
    assert payload["ok"] is True
    assert [item["category"] for item in payload["findings"]] == ["duplicate-statement"]
    finding = payload["findings"][0]
    assert finding["id"] == identifier
    assert (
        finding["action"]
        == "This statement appears more than once and is a single requirement."
    )
    assert [place["line"] for place in finding["locations"]] == [1, 3]
    assert payload["summary"] == {
        "requirements": 1,
        "with_source": 1,
        "with_tests": 1,
        "missing_source": 0,
        "missing_test": 0,
        "unknown_reference": 0,
        "malformed_reference": 0,
        "collision": 0,
        "duplicate_statement": 1,
        "skipped_files": 0,
    }


def test_collision_is_blocking(monkeypatch) -> None:
    # @req b2krrm
    # @req efha56
    # @req h65rbu
    def collided(text: str) -> str:
        return "aaaaaa"

    monkeypatch.setattr("reqchk.catalog.requirement_id", collided)
    code, payload = _report("The alpha tool MUST exist.\n\nThe beta tool MUST exist.\n")
    assert code == 1
    assert payload["ok"] is False
    collision = payload["findings"][-1]
    assert collision["category"] == "collision"
    assert collision["id"] == "aaaaaa"
    assert (
        collision["statement"]
        == "The alpha tool MUST exist.\nThe beta tool MUST exist."
    )
    assert (
        collision["action"]
        == "Reword one of these statements so each requirement has its own identifier."
    )
    assert payload["summary"]["collision"] == 1
    assert payload["summary"]["missing_source"] == 2


def test_section_and_keyword_filters() -> None:
    # @req sz7yi2
    # @req 33dfn4
    # @req imcp3t
    # @req zpewr7
    # @req keipmk
    # @req bjub6r
    # @req kjpwek
    # @req od2umy
    # @req 4l4iej
    text = """
# Requirements

## Commands

The tool MUST run.

## Reports

The tool MUST NOT hide a gap.

The tool SHOULD explain the gap.
"""
    sentences = extract_sentences(text)
    command = next(sentence for sentence in sentences if "run" in sentence.normalized)
    must_not = next(sentence for sentence in sentences if "hide" in sentence.normalized)
    should = next(
        sentence for sentence in sentences if "explain" in sentence.normalized
    )
    command_id = requirement_id(command.normalized)
    references = [
        Reference("source", "src/run.py", 1, command_id),
        Reference("test", "tests/test_run.py", 1, command_id),
        Reference("source", "src/explain.py", 2, requirement_id(should.normalized)),
        Reference("source", "src/old.py", 9, "aaaaaa"),
    ]
    malformed = [Malformed("test", "tests/bad.py", 1)]

    def run(
        *,
        identifier: str | None = None,
        section: str | None = None,
        keyword: str | None = None,
    ) -> tuple[int, dict]:
        code, report, message = build_check_report(
            sentences,
            "SPECIFICATION.md",
            _scan(references, malformed),
            identifier=identifier,
            section=section,
            keyword=keyword,
        )
        assert message is None
        assert report is not None
        return code, _payload(report)

    code, commands = run(section="Commands")
    assert code == 0
    assert commands["findings"] == []
    assert commands["summary"]["requirements"] == 1
    assert commands["summary"]["with_source"] == 1
    assert commands["summary"]["with_tests"] == 1
    assert commands["summary"]["unknown_reference"] == 0
    assert commands["summary"]["malformed_reference"] == 0

    code, reports = run(section="Requirements > Reports")
    assert code == 1
    assert [item["statement"] for item in reports["findings"]] == [
        must_not.normalized,
        must_not.normalized,
        should.normalized,
    ]
    assert [item["category"] for item in reports["findings"]] == [
        "missing-source",
        "missing-test",
        "missing-test",
    ]

    code, empty = run(section="commands")
    assert code == 0
    assert empty["summary"]["requirements"] == 0

    code, must = run(keyword="MUST")
    assert code == 0
    assert must["summary"]["requirements"] == 1
    code, must_not_only = run(keyword="MUST NOT")
    assert code == 1
    assert [item["statement"] for item in must_not_only["findings"]] == [
        must_not.normalized,
        must_not.normalized,
    ]

    code, narrowed = run(
        section="Reports",
        keyword="SHOULD",
        identifier=requirement_id(should.normalized),
    )
    assert code == 1
    assert [item["category"] for item in narrowed["findings"]] == ["missing-test"]
    assert narrowed["summary"]["requirements"] == 1
    assert narrowed["summary"]["with_source"] == 1
    assert narrowed["summary"]["with_tests"] == 0

    code, hidden = run(section="Commands", keyword="SHOULD")
    assert code == 0
    assert hidden["findings"] == []
    assert hidden["summary"]["requirements"] == 0

    rejected, report, message = build_check_report(
        sentences,
        "SPECIFICATION.md",
        _scan(references, malformed),
        keyword="must",
        identifier="not-live",
    )
    assert rejected == 2
    assert report is None
    assert message == "must is not a normative keyword."


def test_unknown_identifier_still_writes_the_report() -> None:
    # @req snymyl
    # @req imcp3t
    # @req hzae4p
    # @req zsjtmi
    text = "The tool MUST run.\n"
    code, report, message = build_check_report(
        extract_sentences(text),
        "SPECIFICATION.md",
        _scan([Reference("source", "src/old.py", 4, "aaaaaa")]),
        identifier="aaaaaa",
    )
    assert code == 1
    assert message == "aaaaaa is not a live requirement."
    assert report is not None
    payload = _payload(report)
    assert payload["ok"] is False
    assert [item["category"] for item in payload["findings"]] == ["unknown-reference"]
    assert payload["summary"]["requirements"] == 0

    bare_code, bare_report, bare_message = build_check_report(
        extract_sentences(text),
        "SPECIFICATION.md",
        _scan(),
        identifier="bbbbbb",
    )
    assert bare_code == 1
    assert bare_message == "bbbbbb is not a live requirement."
    assert bare_report is not None
    assert _payload(bare_report)["findings"] == []


def test_text_report_anchors_findings_to_files_then_the_summary() -> None:
    # @req yw3o74
    # @req 6fivor
    # @req 3wjfe2
    # @req 3y3kcg
    # @req mirk2w
    # @req zwhxb2
    text = "The widget MUST be red.\n"
    code, report, message = build_check_report(
        extract_sentences(text),
        "SPECIFICATION.md",
        _scan([Reference("source", "src/old.py", 4, "aaaaaa")]),
    )
    assert code == 1 and message is None and report is not None
    statement = _statement_text("The widget MUST be red.")
    assert any(
        span.style == "bold" or str(span.style) == "bold" for span in statement.spans
    )
    console = Console(width=80, force_terminal=False, highlight=False, record=True)
    render_text(report, console)
    rendered = console.export_text()
    assert "╭" not in rendered
    source_at = rendered.index("SPECIFICATION.md:1: missing-source")
    test_at = rendered.index("SPECIFICATION.md:1: missing-test")
    unknown_at = rendered.index("src/old.py:4: unknown-reference aaaaaa")
    assert source_at < test_at < unknown_at
    assert "\n  The widget MUST be red." in rendered
    assert "\n  spec SPECIFICATION.md:1" not in rendered
    assert "\n  source src/old.py:4" not in rendered
    assert rendered.count("SPECIFICATION.md:1") == 2
    assert rendered.count("src/old.py:4") == 1
    assert (
        "\n  Add a source reference for this requirement, or implement it first."
        in rendered
    )
    assert "check  ok=false" in rendered
    assert rendered.strip().endswith("skipped_files=0")


def test_color_does_not_change_check_report_characters() -> None:
    # @req h7pii6
    text = "The widget MUST be red.\n"
    code, report, message = build_check_report(
        extract_sentences(text),
        "SPECIFICATION.md",
        _scan(
            [Reference("source", "src/old.py", 4, "aaaaaa")],
            [Malformed("test", "tests/test_old.py", 2)],
        ),
    )
    assert code == 1 and message is None and report is not None
    plain = _capture(report, force=False)
    colored = _capture(report, force=True)
    assert plain == colored
    assert "\x1b[" not in plain
    assert _capture(report, force=False, width=40) == _capture(
        report, force=True, width=40
    )
    ansi = _capture(report, force=True, styles=True)
    assert "\x1b[" in ansi
    assert re.sub(r"\x1b\[[0-9;]*m", "", ansi) == plain

    for width in (80, 40):
        for finding in report.findings:
            styled = _finding_renderable(finding, width)
            assert _printed(styled, width) == _printed(Text(styled.plain), width)
        summary = _summary_line(report)
        assert _printed(summary, width) == _printed(Text(summary.plain), width)

    source = next(item for item in report.findings if item.category == "missing-source")
    view = _finding_renderable(source, 200)
    _assert_styled(view, "SPECIFICATION.md:1:", "bold cyan")
    _assert_styled(view, "missing-source", "bold red")
    _assert_styled(view, source.id or "", "bold")
    _assert_styled(view, "MUST", "bold")
    assert view.plain.count("SPECIFICATION.md:1") == 1
    _assert_plain(view, source.action)

    unknown = next(
        item for item in report.findings if item.category == "unknown-reference"
    )
    unknown_view = _finding_renderable(unknown, 200)
    _assert_styled(unknown_view, "src/old.py:4:", "bold cyan")
    _assert_styled(unknown_view, "unknown-reference", "bold red")
    _assert_styled(unknown_view, "aaaaaa", "bold")
    assert unknown_view.plain.count("src/old.py:4") == 1
    _assert_plain(unknown_view, unknown.action)

    malformed = next(
        item for item in report.findings if item.category == "malformed-reference"
    )
    malformed_view = _finding_renderable(malformed, 200)
    assert malformed_view.plain.startswith("tests/test_old.py:2: malformed-reference\n")
    assert "\n  test " not in malformed_view.plain
    _assert_styled(malformed_view, "tests/test_old.py:2:", "bold cyan")
    _assert_styled(malformed_view, "malformed-reference", "bold red")
    _assert_plain(malformed_view, malformed.action)

    summary = _summary_line(report)
    assert summary.plain == (
        "check  ok=false  requirements=1  with_source=0  with_tests=0  "
        "missing_source=1  missing_test=1  unknown_reference=1  "
        "malformed_reference=1  collision=0  duplicate_statement=0  "
        "skipped_files=0"
    )
    assert set(_pieces(summary)) == {("bold red", "false"), ("bold red", "1")}

    identifier = requirement_id("The widget MUST be red.")
    ok_code, ok_report, ok_message = build_check_report(
        extract_sentences(text),
        "SPECIFICATION.md",
        _scan(
            [
                Reference("source", "src/widget.py", 1, identifier),
                Reference("test", "tests/test_widget.py", 1, identifier),
            ]
        ),
    )
    assert ok_code == 0 and ok_message is None and ok_report is not None
    ok_summary = _summary_line(ok_report)
    assert ok_summary.plain.startswith(
        "check  ok=true  requirements=1  with_source=1  with_tests=1  "
    )
    assert set(_pieces(ok_summary)) == {("bold green", "true")}

    dup_code, dup_report, dup_message = build_check_report(
        extract_sentences("The widget MUST be red.\n\nThe widget MUST be red.\n"),
        "SPECIFICATION.md",
        _scan(),
    )
    assert dup_code == 1 and dup_message is None and dup_report is not None
    duplicate = next(
        item for item in dup_report.findings if item.category == "duplicate-statement"
    )
    duplicate_view = _finding_renderable(duplicate, 200)
    _assert_styled(duplicate_view, "duplicate-statement", "bold yellow")
    later = duplicate.locations[1]
    later_at = duplicate_view.plain.index(f"\n  {later.role} ")
    _assert_styled(duplicate_view, later.role, "dim", later_at + 3)
    _assert_styled(duplicate_view, f"{later.path}:{later.line}", "cyan", later_at)
    assert (
        duplicate_view.plain.count(
            f"{duplicate.locations[0].path}:{duplicate.locations[0].line}"
        )
        == 1
    )
    assert ("bold yellow", "1") in _pieces(_summary_line(dup_report))


def _capture(report, force: bool, width: int = 80, styles: bool = False) -> str:
    console = Console(
        width=width,
        height=25,
        force_terminal=force,
        color_system="truecolor" if force else None,
        highlight=False,
        record=True,
    )
    render_text(report, console)
    return console.export_text(styles=styles)


def _printed(content: Text, width: int) -> str:
    console = Console(
        width=width,
        height=25,
        force_terminal=False,
        color_system=None,
        highlight=False,
        record=True,
    )
    console.print(content, highlight=False)
    return console.export_text()


def _pieces(text: Text) -> list[tuple[str, str]]:
    return [
        (
            span.style if isinstance(span.style, str) else str(span.style),
            text.plain[span.start : span.end],
        )
        for span in text.spans
    ]


def _assert_plain(text: Text, needle: str, start: int = 0) -> None:
    at = text.plain.index(needle, start)
    for index in range(at, at + len(needle)):
        found = {
            span.style if isinstance(span.style, str) else str(span.style)
            for span in text.spans
            if span.start <= index < span.end
        }
        assert found == set()


def _assert_styled(text: Text, needle: str, style: str, start: int = 0) -> None:
    at = text.plain.index(needle, start)
    for index in range(at, at + len(needle)):
        found = {
            span.style if isinstance(span.style, str) else str(span.style)
            for span in text.spans
            if span.start <= index < span.end
        }
        assert found == {style}


def test_execute_check_reads_the_working_copy_and_leaves_files_unchanged(
    project: Path,
) -> None:
    # @req ftrjgo
    # @req rhmxro
    # @req lszufl
    # @req zsjtmi
    # @req zwhxb2
    spec = project / "SPECIFICATION.md"
    spec.write_text("The widget MUST be red.\n", encoding="utf-8")
    identifier = requirement_id("The widget MUST be red.")
    (project / "src" / "widget.py").write_text(
        "# " + "@" + f"req {identifier}\n", encoding="utf-8"
    )
    (project / "tests" / "test_widget.py").write_text(
        "# " + "@" + f"req {identifier}\n", encoding="utf-8"
    )
    before = {
        path: path.read_bytes()
        for path in (
            spec,
            project / "src" / "widget.py",
            project / "tests" / "test_widget.py",
        )
    }
    output = project / "out.json"
    code = execute_check(
        spec=spec,
        src=project / "src",
        tests=project / "tests",
        output_format="json",
        identifier=None,
        stdout=output.open("w", encoding="utf-8"),
    )
    assert code == 0
    assert {path: path.read_bytes() for path in before} == before
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["command"] == "check"
    assert payload["ok"] is True
    assert payload["summary"]["with_source"] == 1
    assert payload["summary"]["with_tests"] == 1
    assert payload["findings"] == []

    missing = execute_check(
        spec=project / "missing.md",
        src=project / "src",
        tests=project / "tests",
        output_format="json",
        identifier=None,
        stdout=output.open("w", encoding="utf-8"),
    )
    assert missing == 2
