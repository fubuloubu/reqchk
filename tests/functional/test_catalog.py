"""Catalog assembly and text rendering for req list."""

import json
from pathlib import Path

from rich.console import Console

from reqchk.catalog import (
    COLLISION_ACTION,
    Location,
    _link_cell,
    _section_cell,
    _statement_cell,
    build_catalog,
    execute_catalog,
    render_text,
    report_dict,
)
from reqchk.extract import extract_sentences
from reqchk.identify import requirement_id
from reqchk.refs import Reference, Scan


def _scan(
    references: list[Reference] | None = None, skipped: list[str] | None = None
) -> Scan:
    return Scan(references or [], [], skipped or [], [])


def _report(
    text: str,
    references: list[Reference] | None = None,
    *,
    identifier: str | None = None,
    sort: str = "document",
    gaps: bool = False,
    section: str | None = None,
    keyword: str | None = None,
) -> dict:
    sentences = extract_sentences(text)
    code, report, message = build_catalog(
        sentences,
        "SPECIFICATION.md",
        _scan(references),
        identifier=identifier,
        sort=sort,
        gaps=gaps,
        section=section,
        keyword=keyword,
    )
    assert message is None
    assert code == 0
    assert report is not None
    from reqchk.catalog import report_dict

    return report_dict(report)


def test_status_sort_gaps_and_document_order() -> None:
    # @req icdkon
    # @req o4rfts
    # @req ucpiqs
    # @req wqmccx
    # @req 2gavdh
    # @req yratdu
    # @req vpicck
    # @req 6ctsdh
    # @req 7nrtkl
    # @req 2jruf3
    text = "\n\n".join(
        [
            "The alpha tool MUST wait.",
            "The beta tool MUST wait.",
            "The gamma tool MUST wait.",
            "The delta tool MUST wait.",
            "The epsilon tool MUST wait.",
        ]
    )
    sentences = extract_sentences(text)
    ids = [requirement_id(sentence.normalized) for sentence in sentences]
    references = [
        Reference("source", "src/b.py", 2, ids[1]),
        Reference("test", "tests/test_b.py", 3, ids[1]),
        Reference("source", "src/c.py", 4, ids[2]),
        Reference("test", "tests/test_d.py", 5, ids[3]),
    ]
    payload = _report(text, references, sort="status")
    assert [item["status"] for item in payload["requirements"]] == [
        "missing-both",
        "missing-both",
        "missing-source",
        "missing-test",
        "complete",
    ]
    assert [item["statement"] for item in payload["requirements"]] == [
        sentences[0].normalized,
        sentences[4].normalized,
        sentences[3].normalized,
        sentences[2].normalized,
        sentences[1].normalized,
    ]
    gaps = _report(text, references, gaps=True)
    assert all(item["status"] != "complete" for item in gaps["requirements"])
    assert len(gaps["requirements"]) == 4
    by_id = _report(text, references, sort="id")
    assert [item["id"] for item in by_id["requirements"]] == sorted(ids)


def test_section_and_keyword_filters() -> None:
    # @req acko4t
    # @req 5yx5xw
    # @req bjub6r
    # @req keipmk
    # @req buyzhp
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
    references = [
        Reference("source", "src/run.py", 1, requirement_id(command.normalized)),
        Reference("test", "tests/test_run.py", 1, requirement_id(command.normalized)),
    ]

    def statements(
        *,
        section: str | None = None,
        keyword: str | None = None,
        gaps: bool = False,
    ) -> list[str]:
        return [
            item["statement"]
            for item in _report(
                text,
                references,
                section=section,
                keyword=keyword,
                gaps=gaps,
            )["requirements"]
        ]

    assert statements(section="Commands") == [command.normalized]
    assert statements(section="Requirements > Commands") == [command.normalized]
    assert statements(section="Reports") == [must_not.normalized, should.normalized]
    assert statements(section="commands") == []
    assert statements(keyword="MUST") == [command.normalized]
    assert statements(keyword="MUST NOT") == [must_not.normalized]
    code, report, message = build_catalog(
        extract_sentences(text),
        "SPECIFICATION.md",
        _scan(references),
        keyword="must",
    )
    assert (
        code == 2 and report is None and message == "must is not a normative keyword."
    )
    assert statements(section="Reports", keyword="SHOULD", gaps=True) == [
        should.normalized
    ]
    assert statements(section="Commands", gaps=True) == []


def test_duplicate_statement_is_one_requirement_with_every_location() -> None:
    # @req bb7gf3
    # @req 7s532z
    # @req sen3da
    # @req r7seyd
    # @req n6idua
    # @req 5efhjv
    # @req fdrqb6
    text = "# Alpha\n\nThe widget MUST be red.\n\n# Beta\n\nThe widget MUST be red.\n"
    payload = _report(text)
    assert len(payload["requirements"]) == 1
    item = payload["requirements"][0]
    assert set(item) >= {
        "id",
        "status",
        "keywords",
        "section",
        "location",
        "statement",
        "source_references",
        "test_references",
    }
    assert set(item["location"]) == {"role", "path", "line"}
    assert item["location"]["line"] >= 1
    assert item["section"] == "Alpha"
    assert len(item["locations"]) == 2
    assert item["location"] == item["locations"][0]
    assert "derivation_version" not in item
    assert item["keywords"] == ["MUST"]
    code, report, message = build_catalog(
        extract_sentences(text), "SPECIFICATION.md", _scan()
    )
    assert message is None and code == 0 and report is not None
    hidden = Console(width=200, force_terminal=False, highlight=False, record=True)
    render_text(report, hidden)
    hidden_text = hidden.export_text()
    assert "SPECIFICATION.md" not in hidden_text
    shown = Console(width=200, force_terminal=False, highlight=False, record=True)
    render_text(report, shown, show_location=True)
    shown_text = shown.export_text()
    for place in item["locations"]:
        assert f"{place['path']}:{place['line']}" in shown_text


def test_unknown_identifier_names_the_identifier() -> None:
    # @req tcswgz
    from reqchk.catalog import build_catalog

    code, report, message = build_catalog(
        extract_sentences("The tool MUST run.\n"),
        "SPECIFICATION.md",
        _scan(),
        identifier="aaaaaa",
    )
    assert code == 1
    assert report is None
    assert message == "aaaaaa is not a live requirement."


def test_collision_is_reported_and_both_statements_remain(monkeypatch) -> None:
    # @req 65lckr
    # @req naf2di
    # @req hc3vwt
    # @req h65rbu
    def collided(text: str) -> str:
        return "aaaaaa"

    monkeypatch.setattr("reqchk.catalog.requirement_id", collided)
    payload = _report("The alpha tool MUST exist.\n\nThe beta tool MUST exist.\n")
    assert payload["ok"] is True
    assert len(payload["requirements"]) == 2
    assert payload["findings"][0]["category"] == "collision"
    assert payload["findings"][0]["action"] == COLLISION_ACTION
    assert "alpha" in payload["findings"][0]["statement"]
    assert "beta" in payload["findings"][0]["statement"]


def test_text_layout_stacks_sections_and_shortens_reference_paths() -> None:
    # @req gkzghk
    # @req e6iny5
    # @req 6hf6ki
    # @req pswnhh
    # @req z6numh
    # @req tl6tqn
    # @req lfv5fi
    assert _section_cell("Requirements > Commands > req list").plain == (
        "# Requirements\n## Commands\n### req list"
    )
    assert _section_cell("").plain == ""
    assert (
        _link_cell((Location("source", "src/reqchk/catalog.py", 12),), "src").plain
        == "reqchk/catalog.py:12"
    )

    statement = (
        "The widget MUST be checked before the body is read "
        "and again before the body is stored."
    )
    text = f"# Requirements\n\n## Commands\n\n{statement}\n"
    identifier = requirement_id(statement)
    references = [Reference("source", "src/pkg/widget.py", 4, identifier)]
    code, report, message = build_catalog(
        extract_sentences(text), "SPECIFICATION.md", _scan(references)
    )
    assert code == 0 and message is None and report is not None
    console = Console(width=72, force_terminal=False, highlight=False, record=True)
    render_text(report, console, source_root=Path("src"), test_root=Path("tests"))
    rendered = console.export_text()
    assert "# Requirements" in rendered
    assert "## Commands" in rendered
    assert "pkg/widget.py:4" in rendered
    assert "src/pkg/widget.py" not in rendered
    assert any("src" in line and "tests" in line for line in rendered.splitlines())
    assert not any(statement in line for line in rendered.splitlines())

    long_path = "alpha/beta/gamma/delta/epsilon/widget.py"
    long_refs = [Reference("source", f"src/{long_path}", 9, identifier)]
    code, long_report, message = build_catalog(
        extract_sentences(text),
        "SPECIFICATION.md",
        _scan(long_refs),
    )
    assert code == 0 and message is None and long_report is not None
    narrow = Console(width=80, force_terminal=False, highlight=False, record=True)
    render_text(long_report, narrow, source_root=Path("src"), test_root=Path("tests"))
    narrow_text = narrow.export_text()
    assert any(line.endswith("┘") for line in narrow_text.splitlines())
    assert narrow_text.strip().splitlines()[-1].startswith("list  ok=")
    assert "missing" in narrow_text
    assert "alpha/beta" in narrow_text
    assert "t.py:9" in narrow_text


def test_skipped_paths_are_hidden_unless_requested() -> None:
    # @req is6fve
    # @req 62tskb
    # @req d6aror
    # @req 424ule
    text = "The widget MUST be red.\n"
    code, report, message = build_catalog(
        extract_sentences(text),
        "SPECIFICATION.md",
        _scan(skipped=["src/__pycache__/main.cpython-313.pyc"]),
    )
    assert code == 0 and message is None and report is not None
    hidden = Console(width=100, force_terminal=False, highlight=False, record=True)
    render_text(report, hidden)
    assert "main.cpython-313.pyc" not in hidden.export_text()
    shown = Console(width=100, force_terminal=False, highlight=False, record=True)
    render_text(report, shown, show_skipped=True)
    assert "src/__pycache__/main.cpython-313.pyc" in shown.export_text()
    assert report_dict(report)["skipped_file_paths"] == [
        "src/__pycache__/main.cpython-313.pyc"
    ]


def test_text_table_contains_the_identifier_and_statement() -> None:
    # @req ywqwjr
    # @req r7seyd
    # @req mirk2w
    # @req udgnaj
    # @req buhxcv
    # @req uuaozj
    # @req xomxq7
    # @req n3wha5
    # @req 6fivor
    # @req aq4lgb
    # @req gkzghk
    # @req 6hf6ki
    # @req z6numh
    # @req tl6tqn
    # @req lfv5fi
    # @req jjhvfi
    text = "The widget MUST be red.\n"
    sentences = extract_sentences(text)
    code, report, _message = build_catalog(sentences, "SPECIFICATION.md", _scan())
    assert code == 0 and report is not None
    console = Console(width=200, force_terminal=False, highlight=False, record=True)
    render_text(report, console)
    rendered = console.export_text()
    assert report.requirements[0].id in rendered
    assert "The widget MUST be red." in rendered
    assert "ok=true" in rendered
    assert rendered.strip().splitlines()[-1].startswith("list  ok=")
    assert "Version" not in rendered
    assert "Keywords" not in rendered
    assert "Location" not in rendered
    assert "SPECIFICATION.md" not in rendered
    assert "Status" not in rendered
    assert rendered.count("missing") == 2
    empty = _link_cell(())
    assert empty.plain == "missing"
    assert empty.style == "red"
    filled = _link_cell((Location("source", "src/widget.py", 4),))
    assert filled.plain == "src/widget.py:4"
    assert "missing" not in filled.plain
    statement = _statement_cell("The tool MUST NOT wait, and it MUST report.")
    bold = [
        statement.plain[span.start : span.end]
        for span in statement.spans
        if span.style == "bold"
    ]
    assert bold == ["MUST NOT", "MUST"]
    untouched = _statement_cell("The tool must wait. MUSTARD is not a keyword.")
    assert untouched.spans == []


def test_execute_catalog_reads_the_working_copy_and_leaves_files_unchanged(
    project: Path,
) -> None:
    # @req ohc47c
    # @req rhmxro
    # @req 2gavdh
    # @req 6u4orq
    # @req lkscpy
    # @req zwhxb2
    # @req f2ahqd
    # @req 6henpg
    # @req gwmacj
    # @req n6idua
    spec = project / "SPECIFICATION.md"
    spec.write_text("# Tools\n\nThe widget MUST be red.\n", encoding="utf-8")
    identifier = requirement_id("The widget MUST be red.")
    (project / "src" / "widget.py").write_text(
        "# " + "@" + f"req {identifier}\n", encoding="utf-8"
    )
    before = spec.read_bytes()
    output = project / "out.json"
    code = execute_catalog(
        spec=spec,
        src=project / "src",
        tests=project / "tests",
        output_format="json",
        sort="document",
        gaps=False,
        identifier=None,
        stdout=output.open("w", encoding="utf-8"),
    )
    assert code == 0
    assert spec.read_bytes() == before
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["command"] == "list"
    assert payload["requirements"][0]["status"] == "missing-test"
    assert payload["requirements"][0]["source_references"][0]["path"] == "src/widget.py"
    assert payload["summary"] == {"requirements": 1, "skipped_files": 0}


def test_missing_or_unreadable_specification_exits_2(project: Path, capsys) -> None:
    # @req lszufl
    # @req ivmmmh
    # @req ke54ye
    # @req upw474
    # @req bmamm3
    missing = execute_catalog(
        spec=project / "SPECIFICATION.md",
        src=project / "src",
        tests=project / "tests",
        output_format="text",
        sort="document",
        gaps=False,
        identifier=None,
    )
    captured = capsys.readouterr()
    assert missing == 2
    assert captured.out == ""
    assert "SPECIFICATION.md" in captured.err

    bad = project / "SPECIFICATION.md"
    bad.write_bytes(b"\xff")
    again = execute_catalog(
        spec=bad,
        src=project / "src",
        tests=project / "tests",
        output_format="json",
        sort="document",
        gaps=False,
        identifier=None,
    )
    captured = capsys.readouterr()
    assert again == 2
    assert captured.out == ""
    assert "UTF-8" in captured.err

    directory = project / "specdir"
    directory.mkdir()
    as_directory = execute_catalog(
        spec=directory,
        src=project / "src",
        tests=project / "tests",
        output_format="text",
        sort="document",
        gaps=False,
        identifier=None,
    )
    captured = capsys.readouterr()
    assert as_directory == 2
    assert captured.out == ""
    assert "directory" in captured.err


def test_ignored_copy_records_no_specification_location() -> None:
    # @req pcgzq5
    # @req ro6kkt
    text = (
        "The widget MUST be red.\n\n"
        "<!-- reqchk: ignore -->\n\n"
        "The widget MUST be red.\n"
    )
    sentences = extract_sentences(text)
    assert [(sentence.line, sentence.normalized) for sentence in sentences] == [
        (1, "The widget MUST be red.")
    ]
    code, report, message = build_catalog(sentences, "SPECIFICATION.md", _scan())
    assert code == 0 and message is None and report is not None
    assert [
        (location.line, location.path) for location in report.requirements[0].locations
    ] == [(1, "SPECIFICATION.md")]
    assert "reqchk" not in json.dumps(report_dict(report))
