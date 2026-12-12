"""Scanning source and tests for requirement markers."""

from pathlib import Path

from reqchk.refs import scan_roots, scan_text


def test_scan_text_accepts_notes_and_rejects_bad_tokens() -> None:
    # @req 5b23lt
    # @req zi3jkm
    # @req egzo7y
    # @req evyl2x
    # @req s5nrbx
    # @req ta3s6c
    # @req 5icite
    # @req trdxoe
    # @req asxnv7
    text = "\n".join(
        [
            "# @req abcdef keep this note",
            "prefix @req 222222 @req 333333",
            "@req",
            "@req abc",
            "@req ABCDEF",
            "@REQ abcdef",
            "mail@reqchk.example",
        ]
    )
    references, malformed = scan_text(text, role="source", path="src/a.py")
    assert [item.requirement_id for item in references] == ["abcdef", "222222", "333333"]
    assert references[0].line == 1
    assert len(malformed) == 3
    assert all(item.line in {3, 4, 5} for item in malformed)


def test_scan_roots_skips_symlinks_spec_and_invalid_utf8(project: Path) -> None:
    # @req we6rux
    # @req tjaaat
    # @req dbifbf
    # @req d6aror
    # @req q6z5th
    # @req outki6
    # @req 6qx7af
    # @req jpb6ny
    spec = project / "SPECIFICATION.md"
    spec.write_text("The tool MUST run.\n# @req abcdef\n", encoding="utf-8")
    (project / "src" / "real.py").write_text("# @req abcdef\n", encoding="utf-8")
    outside = project / "outside.py"
    outside.write_text("# @req 222222\n", encoding="utf-8")
    (project / "src" / "link.py").symlink_to(outside)
    (project / "src" / "bad.py").write_bytes(b"\xff")
    nested = project / "src" / "spec.md"
    nested.write_text("# @req 333333\n", encoding="utf-8")

    scan = scan_roots(project / "src", project / "missing-tests", nested)
    assert scan_roots(project / "missing-src", project / "tests", spec).references == []
    ids = [item.requirement_id for item in scan.references]
    assert ids == ["abcdef"]
    assert scan.skipped == ["src/bad.py"]
    assert scan.errors == []


def test_marker_inside_the_specification_is_not_a_source_reference(project: Path) -> None:
    # @req qbic42
    spec = project / "src" / "SPEC.md"
    spec.write_text("The tool MUST run.\n# @req abcdef\n", encoding="utf-8")
    scan = scan_roots(project / "src", project / "tests", spec)
    assert scan.references == []
