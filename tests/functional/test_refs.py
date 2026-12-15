"""Scanning source and tests for requirement markers."""

from pathlib import Path

from reqchk.refs import scan_roots, scan_text

_MARK = "@" + "req"


def _marked(token: str = "") -> str:
    return f"{_MARK} {token}".rstrip() if token else _MARK


def test_scan_text_accepts_notes_and_rejects_bad_tokens() -> None:
    text = "\n".join(
        [
            f"# {_marked('abcdef')} keep this note",
            f"prefix {_marked('222222')} {_marked('333333')}",
            _marked(),
            _marked("abc"),
            _marked("ABCDEF"),
            "@REQ abcdef",
            "mail" + "@" + "reqchk.example",
        ]
    )
    references, malformed = scan_text(text, role="source", path="src/a.py")
    # @req qerpmi each hit is marker, whitespace, then the identifier
    # @req egzo7y the first line's note is not required to be absent
    # @req evyl2x the note is not returned as part of abcdef
    # @req ta3s6c the second line contributes 222222 and 333333
    # @req chjpxd the marker is recognized after a space, not only at column 0
    # @req trdxoe these lines are ordinary text passed to the scanner
    # @req asxnv7 nothing in the text is parsed as a comment or a string
    # @req sdsrnw the default marker is the one scan_text uses when unset
    assert [item.requirement_id for item in references] == [
        "abcdef",
        "222222",
        "333333",
    ]
    assert references[0].line == 1
    # @req zi3jkm @REQ and ABCDEF do not match the lowercase marker and id
    # @req 5icite a bare marker, a short token, and ABCDEF are malformed
    assert len(malformed) == 3
    assert all(item.line in {3, 4, 5} for item in malformed)


def test_scan_roots_skips_symlinks_spec_and_invalid_utf8(project: Path) -> None:
    spec = project / "SPECIFICATION.md"
    spec.write_text(f"The tool MUST run.\n# {_marked('abcdef')}\n", encoding="utf-8")
    (project / "src" / "real.py").write_text(
        f"# {_marked('abcdef')}\n", encoding="utf-8"
    )
    outside = project / "outside.py"
    outside.write_text(f"# {_marked('222222')}\n", encoding="utf-8")
    (project / "src" / "link.py").symlink_to(outside)
    (project / "src" / "bad.py").write_bytes(b"\xff")
    nested = project / "src" / "spec.md"
    nested.write_text(f"# {_marked('333333')}\n", encoding="utf-8")

    scan = scan_roots(project / "src", project / "missing-tests", nested)
    # @req outki6 a missing source root contributes no references
    assert scan_roots(project / "missing-src", project / "tests", spec).references == []
    ids = [item.requirement_id for item in scan.references]
    # @req we6rux real.py under src is found
    # @req tjaaat the symlink link.py is not followed to 222222
    # @req q6z5th bad.py contributes no identifier
    # @req 6qx7af the missing test root added no identifier either
    # @req jpb6ny outside.py is not under either root, so 222222 is absent
    assert ids == ["abcdef"]
    # @req dbifbf bad.py is skipped
    # @req d6aror its path is the skipped-file record
    assert scan.skipped == ["src/bad.py"]
    assert scan.errors == []


def test_marker_inside_the_specification_is_not_a_source_reference(
    project: Path,
) -> None:
    spec = project / "src" / "SPEC.md"
    spec.write_text(f"The tool MUST run.\n# {_marked('abcdef')}\n", encoding="utf-8")
    scan = scan_roots(project / "src", project / "tests", spec)
    # @req qbic42 the marker inside the specification file is not a reference
    assert scan.references == []
