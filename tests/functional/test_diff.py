"""Git diff of requirement identifiers and the locations that reference them."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from rich.console import Console
from rich.text import Text

from reqchk.diff import DiffReport, _summary_line, build_diff, render_text, report_dict
from reqchk.identify import requirement_id
from reqchk.main import main
from reqchk.refs import Reference, Scan

_MARK = "@" + "req"


def test_small_wording_change_is_one_changed_finding(
    project: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # @req 2jggxm
    # @req shltfk
    # @req yzulps
    # @req rscgxv
    # @req vhek3i
    # @req dmxk2y
    # @req 54waew
    # @req nnfyh3
    # @req 6e6khj
    # @req vdikmi
    # @req b5kpix
    # @req gjvycp
    # @req lezh7d
    # @req ihkclv
    # @req mdceft
    # @req r5o6gr
    # @req cxkc7o
    # @req oxxglo
    # @req bf4pgb
    # @req epsgvd
    # @req erjews
    # @req csxgf4
    # @req sy7dc7
    # @req oce4xi
    # @req 3tudhy
    # @req bib6m6
    # @req 6kaukn
    # @req zwhxb2
    # @req ofikzm
    # @req 6henpg
    # @req yc2se7
    # @req mzp5ij
    # @req bh4632
    # @req rhmxro
    _git_init(project)
    old = "The length field MUST be validated before the body is read."
    kept = "The trailer MUST be ignored."
    new = "The length field MUST be validated before the body is parsed."
    old_id = requirement_id(old)
    kept_id = requirement_id(kept)
    new_id = requirement_id(new)
    _write(
        project / "SPECIFICATION.md",
        f"{old}\n\n{kept}\n",
    )
    _write(project / "src" / "b.py", f"# {_MARK} {old_id}\n")
    _write(project / "src" / "a.py", f"# {_MARK} {old_id}\n# {_MARK} {kept_id}\n")
    _write(project / "src" / "a_late.py", f"# {_MARK} {old_id} note\n")
    _write(
        project / "tests" / "test_parse.py", f"# {_MARK} {old_id}\n# {_MARK} {new_id}\n"
    )
    _write(project / "src" / "noise.py", f"# {_MARK} {old_id}\n")
    _write(project / ".reqchk.toml", 'ignore = ["src/noise.py"]\n')
    _commit(project)
    _write(project / "SPECIFICATION.md", f"{kept}\n\n{new}\n")
    before = _snapshot(project)
    with pytest.raises(SystemExit) as exited:
        main(["diff", "--format", "json"])
    assert exited.value.code == 1
    captured = capsys.readouterr()
    assert captured.err == ""
    payload = json.loads(captured.out)
    assert payload["command"] == "diff"
    assert payload["ok"] is False
    assert payload["summary"] == {
        "changed": 1,
        "added": 0,
        "removed": 0,
        "skipped_files": 0,
    }
    assert [item["category"] for item in payload["findings"]] == ["changed"]
    changed = payload["findings"][0]
    assert changed["id"] == old_id
    assert changed["new_id"] == new_id
    assert changed["statement"] == new
    assert changed["source_references"] == [
        {"role": "source", "path": "src/a.py", "line": 1, "stale": True},
        {"role": "source", "path": "src/a_late.py", "line": 1, "stale": True},
        {"role": "source", "path": "src/b.py", "line": 1, "stale": True},
    ]
    assert changed["test_references"] == [
        {"role": "test", "path": "tests/test_parse.py", "line": 1, "stale": True},
        {"role": "test", "path": "tests/test_parse.py", "line": 2, "stale": False},
    ]
    assert kept_id not in {item["id"] for item in payload["findings"]}
    assert _snapshot(project) == before

    capsys.readouterr()
    with pytest.raises(SystemExit):
        main(["diff"])
    rendered = capsys.readouterr().out
    assert rendered.index(f"changed {old_id} → {new_id}") < rendered.index(f"\n  {new}")
    assert rendered.index(f"\n  {new}") < rendered.index("\n  stale source src/a.py:1")
    assert rendered.index("\n  stale source src/b.py:1") < rendered.index(
        "\n  stale test tests/test_parse.py:1"
    )
    assert rendered.index("\n  stale test tests/test_parse.py:1") < rendered.index(
        "\n  test tests/test_parse.py:2"
    )
    assert "\n  stale test tests/test_parse.py:2" not in rendered
    assert f"removed {old_id}" not in rendered
    assert f"added {new_id}" not in rendered
    assert rendered.strip().endswith("skipped_files=0")
    assert (
        rendered.strip().splitlines()[-1]
        == "diff  ok=false  changed=1  added=0  removed=0  skipped_files=0"
    )
    assert "src/noise.py" not in rendered


def test_covered_blocks_until_links_match_the_new_wording(
    project: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # @req plvc6q
    # @req f3xz7t
    # @req js6qxl
    red = "The widget MUST be red."
    green = "The widget MUST be green."
    red_id = requirement_id(red)
    green_id = requirement_id(green)
    _git_init(project)
    _write(project / "SPECIFICATION.md", f"{red}\n")
    _write(project / "src" / "widget.py", f"# {_MARK} {red_id}\n")
    _write(project / "tests" / "test_widget.py", f"# {_MARK} {red_id}\n")
    _commit(project)
    _write(project / "SPECIFICATION.md", f"{green}\n")

    with pytest.raises(SystemExit) as blocked:
        main(["diff", "--format", "json"])
    assert blocked.value.code == 1
    blocked_payload = json.loads(capsys.readouterr().out)
    assert blocked_payload["ok"] is False
    assert blocked_payload["findings"][0]["source_references"][0]["stale"] is True

    _write(project / "src" / "widget.py", f"# {_MARK} {green_id}\n")
    _write(project / "tests" / "test_widget.py", f"# {_MARK} {green_id}\n")
    with pytest.raises(SystemExit) as allowed:
        main(["diff", "--format", "json"])
    assert allowed.value.code == 0
    allowed_payload = json.loads(capsys.readouterr().out)
    assert allowed_payload["ok"] is True
    assert allowed_payload["summary"]["changed"] == 1
    assert allowed_payload["findings"][0]["new_id"] == green_id
    assert allowed_payload["findings"][0]["source_references"][0]["stale"] is False
    assert allowed_payload["findings"][0]["test_references"][0]["stale"] is False

    _write(project / "SPECIFICATION.md", f"{red}\n")
    _write(project / "src" / "widget.py", f"# {_MARK} {red_id}\n")
    _write(project / "tests" / "test_widget.py", f"# {_MARK} {red_id}\n")
    with pytest.raises(SystemExit) as unchanged:
        main(["diff", "--format", "json"])
    assert unchanged.value.code == 0
    assert json.loads(capsys.readouterr().out)["findings"] == []


def test_covered_requires_links_for_added_and_none_for_removed() -> None:
    # @req t6edtz
    # @req dyucyk
    # @req f3xz7t
    # @req js6qxl
    red = "The widget MUST be red."
    blue = "The widget MUST be blue."
    red_id = requirement_id(red)
    blue_id = requirement_id(blue)
    empty = Scan(references=[], malformed=[], skipped=[], errors=[])

    code, removed = build_diff(f"{red}\n", "", empty)
    assert (
        code == 0 and removed.ok is True and removed.findings[0].category == "removed"
    )

    leftover = Scan(
        references=[Reference("source", "src/a.py", 1, red_id)],
        malformed=[],
        skipped=[],
        errors=[],
    )
    code, still_linked = build_diff(f"{red}\n", "", leftover)
    assert code == 1 and still_linked.ok is False

    code, added = build_diff("", f"{blue}\n", empty)
    assert code == 1
    assert added.findings[0].statement == blue
    assert report_dict(added)["findings"][0]["statement"] == blue

    linked = Scan(
        references=[
            Reference("source", "src/a.py", 1, blue_id),
            Reference("test", "tests/test_widget.py", 2, blue_id),
        ],
        malformed=[],
        skipped=[],
        errors=[],
    )
    code, ready = build_diff("", f"{blue}\n", linked)
    assert code == 0 and ready.ok is True

    old = "The length field MUST be validated before the body is read."
    new = "The length field MUST be validated before the body is parsed."
    source_only = Scan(
        references=[Reference("source", "src/a.py", 1, requirement_id(new))],
        malformed=[],
        skipped=[],
        errors=[],
    )
    code, missing_test = build_diff(f"{old}\n", f"{new}\n", source_only)
    assert code == 1 and missing_test.findings[0].category == "changed"

    code, same = build_diff(f"{red}\n", f"{red}\n", empty)
    assert code == 0 and same.findings == ()


def test_document_order_and_an_unchanged_identifier_set(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # @req zgo2p7
    # @req atibvv
    # @req 6ls53t
    # @req nnfyh3
    # @req ff4gvi
    # @req js6qxl
    # @req f2ahqd
    red = "The widget MUST be red."
    blue = "The widget MUST be blue."
    green = "The widget MUST be green."
    yellow = "The widget MUST be yellow."
    _git_init(project)
    _write(project / "SPECIFICATION.md", f"{red}\n\n{blue}\n")
    _commit(project)
    _write(project / "SPECIFICATION.md", f"{blue}\n\n{green}\n\n{yellow}\n")
    with pytest.raises(SystemExit) as changed:
        main(["diff", "--format", "json"])
    assert changed.value.code == 1
    payload = json.loads(capsys.readouterr().out)
    assert [item["id"] for item in payload["findings"]] == [
        requirement_id(red),
        requirement_id(green),
        requirement_id(yellow),
    ]
    assert [item["category"] for item in payload["findings"]] == [
        "removed",
        "added",
        "added",
    ]

    _write(project / "SPECIFICATION.md", f"{red}\n\n{blue}\n")
    with pytest.raises(SystemExit) as same:
        main(["diff", "--format", "json"])
    assert same.value.code == 0
    same_payload = json.loads(capsys.readouterr().out)
    assert same_payload["ok"] is True
    assert same_payload["findings"] == []
    assert same_payload["summary"]["changed"] == 0
    assert same_payload["summary"]["added"] == 0
    assert same_payload["summary"]["removed"] == 0


def test_pairing_prefers_the_closer_edit_and_breaks_ties_in_document_order() -> None:
    # @req dmxk2y
    # @req 54waew
    # @req ldkmu5
    # @req 2bca2f
    # @req nnfyh3
    # @req 6e6khj
    stem = "The pump MUST run"
    old = f"{stem}."
    early = f"{stem} QQ."
    late = f"{stem} ZZ."
    closer = f"{stem}!"
    empty = Scan(references=[], malformed=[], skipped=[], errors=[])

    _code, preferred = build_diff(f"{old}\n", f"{early}\n\n{closer}\n", empty)
    assert [(item.category, item.id, item.new_id) for item in preferred.findings] == [
        ("changed", requirement_id(old), requirement_id(closer)),
        ("added", requirement_id(early), ""),
    ]

    _code, tied = build_diff(f"{old}\n", f"{early}\n\n{late}\n", empty)
    assert [(item.category, item.id, item.new_id) for item in tied.findings] == [
        ("changed", requirement_id(old), requirement_id(early)),
        ("added", requirement_id(late), ""),
    ]

    _code, head_tie = build_diff(f"{early}\n\n{late}\n", f"{old}\n", empty)
    assert [(item.category, item.id, item.new_id) for item in head_tie.findings] == [
        ("changed", requirement_id(early), requirement_id(old)),
        ("removed", requirement_id(late), ""),
    ]


def test_a_nearby_rewrite_uses_a_lower_threshold_than_a_moved_sentence() -> None:
    # @req ih47fx
    # @req 7fqdyh
    # @req ey224e
    # @req qbqq4f
    # @req c4cqfm
    # @req kfqryv
    # @req nnfyh3
    empty = Scan(references=[], malformed=[], skipped=[], errors=[])
    nearby_old = "The baseline MUST be the blob of the specification path at HEAD."
    nearby_new = (
        "req diff MUST read the baseline from the git blob "
        "of the specification path at HEAD."
    )
    _code, nearby = build_diff(f"{nearby_old}\n", f"{nearby_new}\n", empty)
    assert [(item.category, item.id, item.new_id) for item in nearby.findings] == [
        ("changed", requirement_id(nearby_old), requirement_id(nearby_new)),
    ]

    different_old = "unaddressed MUST count the findings that are not addressed."
    different_new = "added MUST count the findings whose category is added."
    _code, different = build_diff(f"{different_old}\n", f"{different_new}\n", empty)
    assert [(item.category, item.id) for item in different.findings] == [
        ("removed", requirement_id(different_old)),
        ("added", requirement_id(different_new)),
    ]

    moved_old = "The length field MUST be validated before the body is read."
    kept = "The trailer MUST be ignored."
    moved_new = "The length field MUST be validated before the body is parsed."
    _code, moved = build_diff(
        f"{moved_old}\n\n{kept}\n", f"{kept}\n\n{moved_new}\n", empty
    )
    assert [(item.category, item.id, item.new_id) for item in moved.findings] == [
        ("changed", requirement_id(moved_old), requirement_id(moved_new)),
    ]


def test_working_copy_includes_staged_and_unstaged_edits(
    project: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # @req wvidty
    committed = "The widget MUST be red."
    staged = "The widget MUST be blue."
    unstaged = "The widget MUST be green."
    _git_init(project)
    _write(project / "SPECIFICATION.md", f"{committed}\n")
    _commit(project)
    _write(project / "SPECIFICATION.md", f"{staged}\n")
    _git(project, "add", "SPECIFICATION.md")
    _write(project / "SPECIFICATION.md", f"{unstaged}\n")
    with pytest.raises(SystemExit) as exited:
        main(["diff", "--format", "json"])
    assert exited.value.code == 1
    payload = json.loads(capsys.readouterr().out)
    assert len(payload["findings"]) == 1
    finding = payload["findings"][0]
    assert finding["category"] == "changed"
    assert finding["id"] == requirement_id(committed)
    assert finding["new_id"] == requirement_id(unstaged)
    assert finding["statement"] == unstaged


def test_absent_baseline_adds_every_working_identifier(
    project: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # @req chg6gn
    # @req nrafi7
    # @req ksrqva
    # @req chsqbe
    # @req ubt2aa
    _git_init(project)
    _write(project / "README.md", "notes\n")
    _commit(project)
    sentence = "The widget MUST be red."
    _write(project / "SPECIFICATION.md", f"{sentence}\n")
    _write(project / "src" / "widget.py", f"# {_MARK} {requirement_id(sentence)}\n")
    with pytest.raises(SystemExit) as exited:
        main(["diff", "--format", "json"])
    assert exited.value.code == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["findings"] == [
        {
            "category": "added",
            "id": requirement_id(sentence),
            "statement": sentence,
            "source_references": [
                {"role": "source", "path": "src/widget.py", "line": 1}
            ],
            "test_references": [],
        }
    ]


def test_deleted_working_copy_removes_every_baseline_identifier(
    project: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # @req qhudgk
    # @req p7mhfe
    sentence = "The widget MUST be red."
    _git_init(project)
    _write(project / "SPECIFICATION.md", f"{sentence}\n")
    _write(project / "src" / "widget.py", f"# {_MARK} {requirement_id(sentence)}\n")
    _commit(project)
    (project / "SPECIFICATION.md").unlink()
    with pytest.raises(SystemExit) as exited:
        main(["diff", "--format", "json"])
    assert exited.value.code == 1
    payload = json.loads(capsys.readouterr().out)
    assert [item["category"] for item in payload["findings"]] == ["removed"]
    removed = payload["findings"][0]
    assert removed["id"] == requirement_id(sentence)
    assert removed["source_references"] == [
        {"role": "source", "path": "src/widget.py", "line": 1}
    ]
    assert removed["test_references"] == []


def test_spec_option_selects_the_compared_path(
    project: Path,
    capsys: pytest.CaptureFixture[str],
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    # @req ki3c4x
    # @req n6qsem
    # @req xwhbaq
    kept = "The widget MUST be red."
    old = "The widget MUST be blue."
    new = "Skipped files MUST appear in the summary."
    _git_init(project)
    _write(project / "SPECIFICATION.md", f"{kept}\n")
    _write(project / "OTHER.md", f"{old}\n")
    _commit(project)
    _write(project / "OTHER.md", f"{new}\n")
    with pytest.raises(SystemExit) as default:
        main(["diff", "--format", "json"])
    assert default.value.code == 0
    assert json.loads(capsys.readouterr().out)["findings"] == []
    with pytest.raises(SystemExit) as selected:
        main(["diff", "--format", "json", "--spec", "OTHER.md"])
    assert selected.value.code == 1
    payload = json.loads(capsys.readouterr().out)
    assert [item["id"] for item in payload["findings"]] == [
        requirement_id(old),
        requirement_id(new),
    ]

    outside = tmp_path_factory.mktemp("outside-repo") / "outside.md"
    _write(outside, f"{new}\n")
    with pytest.raises(SystemExit) as rejected:
        main(["diff", "--spec", str(outside)])
    captured = capsys.readouterr()
    assert rejected.value.code == 2
    assert captured.out == ""
    assert "outside the git working tree" in captured.err


def test_diff_exits_2_when_git_or_the_baseline_cannot_be_read(
    project: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # @req 26uqkb
    # @req byys3e
    # @req w6lnof
    # @req nvxoip
    # @req 3rudtb
    # @req wjt2qm
    with pytest.raises(SystemExit) as outside:
        main(["diff"])
    captured = capsys.readouterr()
    assert outside.value.code == 2
    assert captured.out == ""
    assert "not inside a git working tree" in captured.err

    _git(project, "init", "-b", "main")
    with pytest.raises(SystemExit) as no_head:
        main(["diff"])
    captured = capsys.readouterr()
    assert no_head.value.code == 2
    assert captured.out == ""
    assert "HEAD does not exist." in captured.err

    _write(project / "README.md", "notes\n")
    _commit(project)
    with pytest.raises(SystemExit) as missing:
        main(["diff"])
    captured = capsys.readouterr()
    assert missing.value.code == 2
    assert captured.out == ""
    assert "does not exist" in captured.err

    spec = project / "SPECIFICATION.md"
    spec.mkdir()
    with pytest.raises(SystemExit) as directory:
        main(["diff"])
    captured = capsys.readouterr()
    assert directory.value.code == 2
    assert captured.out == ""
    assert "is a directory" in captured.err
    spec.rmdir()

    nested = spec
    nested.mkdir()
    _write(nested / "inside.md", "The widget MUST be red.\n")
    _commit(project)
    shutil.rmtree(nested)
    _write(spec, "The widget MUST be blue.\n")
    with pytest.raises(SystemExit) as not_file:
        main(["diff"])
    captured = capsys.readouterr()
    assert not_file.value.code == 2
    assert captured.out == ""
    assert "is not a file" in captured.err

    spec.write_bytes(b"\xff")
    _commit(project)
    _write(spec, "The widget MUST be red.\n")
    with pytest.raises(SystemExit) as bad_blob:
        main(["diff"])
    captured = capsys.readouterr()
    assert bad_blob.value.code == 2
    assert captured.out == ""
    assert "not valid UTF-8" in captured.err


def test_shared_options_are_accepted(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # @req xrsens
    # @req gquynu
    # @req qduh22
    # @req v3ybpq
    # @req 3iydc2
    # @req cc3gk2
    sentence = "The widget MUST be red."
    _git_init(project)
    _write(project / "SPECIFICATION.md", f"{sentence}\n")
    _commit(project)
    marker = _MARK
    for command in (["list"], ["check"], ["diff"]):
        with pytest.raises(SystemExit) as exited:
            main(
                [
                    *command,
                    "--spec",
                    "SPECIFICATION.md",
                    "--src",
                    "src",
                    "--tests",
                    "tests",
                    "--format",
                    "json",
                    "--ignore",
                    "src/missing.py",
                    "--marker",
                    marker,
                ]
            )
        captured = capsys.readouterr()
        assert exited.value.code in {0, 1}
        assert captured.err == ""
        assert json.loads(captured.out)["command"] == command[0]


def test_color_does_not_change_diff_report_characters() -> None:
    # @req nofiot
    # @req bh4632
    # @req wfz46f
    # @req ubt2aa
    # @req yc2se7
    # @req 6fivor
    # @req gwmacj
    # @req 424ule
    old = "The widget MUST be red."
    new = "Skipped files MUST appear in the summary."
    old_id = requirement_id(old)
    new_id = requirement_id(new)
    code, report = build_diff(
        f"{old}\n",
        f"{new}\n",
        Scan(
            references=[
                Reference("source", "src/b.py", 3, old_id),
                Reference("test", "tests/test_b.py", 4, old_id),
                Reference("source", "src/a.py", 9, new_id),
            ],
            malformed=[],
            skipped=["src/skip.py"],
            errors=[],
        ),
    )
    assert code == 1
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
    assert plain.index(f"removed {old_id}") < plain.index(f"added {new_id}")
    assert plain.index(f"added {new_id}") < plain.index(f"\n  {new}")
    assert plain.index(f"\n  {new}") < plain.index("\n  source src/a.py:9")
    assert "→" not in plain
    assert "stale" not in plain
    assert "\n  source src/b.py:3" in plain
    assert plain.index("\n  source src/b.py:3") < plain.index(
        "\n  test tests/test_b.py:4"
    )
    assert (
        plain.strip().splitlines()[-1]
        == "diff  ok=false  changed=0  added=1  removed=1  skipped_files=1"
    )
    summary = _summary_line(report)
    assert (
        summary.plain
        == "diff  ok=false  changed=0  added=1  removed=1  skipped_files=1"
    )
    assert ("bold red", "false") in _pieces(summary)
    assert ("bold green", "1") in _pieces(summary)
    assert ("bold yellow", "1") in _pieces(summary)
    changed_old = "The length field MUST be validated before the body is read."
    changed_new = "The length field MUST be validated before the body is parsed."
    changed_old_id = requirement_id(changed_old)
    changed_new_id = requirement_id(changed_new)
    _changed_code, changed_report = build_diff(
        f"{changed_old}\n",
        f"{changed_new}\n",
        Scan(
            references=[
                Reference("source", "src/parse.py", 10, changed_old_id),
                Reference("test", "tests/test_parse.py", 4, changed_new_id),
            ],
            malformed=[],
            skipped=[],
            errors=[],
        ),
    )
    changed_plain = _capture(changed_report, force=False, width=40)
    changed_colored = _capture(changed_report, force=True, width=40)
    assert changed_plain == changed_colored
    assert f"changed {changed_old_id} → {changed_new_id}" in changed_plain
    assert "The length field MUST be validated" in changed_plain
    assert "before the body is parsed." in changed_plain
    assert "\n  stale source src/parse.py:10" in changed_plain
    assert "\n  test tests/test_parse.py:4" in changed_plain
    assert "\n  stale test tests/test_parse.py:4" not in changed_plain


def test_build_diff_orders_locations_by_path_and_line() -> None:
    # @req erjews
    _code, report = build_diff(
        "",
        "The widget MUST be red.\n",
        Scan(
            references=[
                Reference(
                    "source", "src/b.py", 1, requirement_id("The widget MUST be red.")
                ),
                Reference(
                    "source", "src/a.py", 5, requirement_id("The widget MUST be red.")
                ),
                Reference(
                    "test", "tests/b.py", 2, requirement_id("The widget MUST be red.")
                ),
                Reference(
                    "source", "src/a.py", 2, requirement_id("The widget MUST be red.")
                ),
                Reference(
                    "test", "tests/a.py", 8, requirement_id("The widget MUST be red.")
                ),
            ],
            malformed=[],
            skipped=[],
            errors=[],
        ),
    )
    finding = report.findings[0]
    assert finding.category == "added"
    assert [(item.path, item.line) for item in finding.source_references] == [
        ("src/a.py", 2),
        ("src/a.py", 5),
        ("src/b.py", 1),
    ]
    assert [(item.path, item.line) for item in finding.test_references] == [
        ("tests/a.py", 8),
        ("tests/b.py", 2),
    ]


def test_ignoring_a_statement_reports_it_removed(
    project: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # @req ro6kkt
    # @req ubyspn
    boilerplate = (
        "The key words MUST, SHOULD, and MAY in this document "
        "are to be interpreted as described in RFC 2119."
    )
    kept = "The widget MUST be red."
    _git_init(project)
    _write(project / "SPECIFICATION.md", f"{boilerplate}\n\n{kept}\n")
    _commit(project)
    _write(
        project / "SPECIFICATION.md",
        f"<!-- reqchk: ignore -->\n\n{boilerplate}\n\n{kept}\n",
    )
    with pytest.raises(SystemExit) as exited:
        main(["diff", "--format", "json"])
    assert exited.value.code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["summary"]["changed"] == 0
    assert payload["summary"]["added"] == 0
    assert payload["summary"]["removed"] == 1
    assert payload["findings"] == [
        {
            "category": "removed",
            "id": requirement_id(boilerplate),
            "source_references": [],
            "test_references": [],
        }
    ]


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _git_init(cwd: Path) -> None:
    _git(cwd, "init", "-b", "main")


def _commit(cwd: Path) -> None:
    _git(cwd, "add", "-A")
    _git(
        cwd,
        "-c",
        "user.name=req",
        "-c",
        "user.email=req@example.com",
        "commit",
        "-m",
        "snapshot",
    )


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise AssertionError(result.stderr or result.stdout)
    return result


def _snapshot(cwd: Path) -> tuple[str, str]:
    head = _git(cwd, "rev-parse", "HEAD").stdout
    status = _git(cwd, "status", "--porcelain").stdout
    return head, status


def _capture(
    report: DiffReport, force: bool, width: int = 80, styles: bool = False
) -> str:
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


def _pieces(text: Text) -> list[tuple[str, str]]:
    return [
        (
            span.style if isinstance(span.style, str) else str(span.style),
            text.plain[span.start : span.end],
        )
        for span in text.spans
    ]
