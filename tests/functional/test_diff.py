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
    # @req bib6m6 exit 1 still wrote the report read below
    assert exited.value.code == 1
    captured = capsys.readouterr()
    assert captured.err == ""
    payload = json.loads(captured.out)
    # @req zwhxb2 command is diff
    # @req 2jggxm HEAD's sentences were compared with the file now on disk
    assert payload["command"] == "diff"
    # @req ofikzm ok is false because the exit status is 1
    assert payload["ok"] is False
    # @req csxgf4 the summary has changed, added, and removed
    # @req sy7dc7 changed counts the one reworded sentence
    # @req oce4xi added is 0
    # @req 3tudhy removed is 0
    assert payload["summary"] == {
        "changed": 1,
        "added": 0,
        "removed": 0,
        "skipped_files": 0,
    }
    # @req 6e6khj the rewording is one changed finding, not added plus removed
    # @req 6kaukn findings is on the object
    assert [item["category"] for item in payload["findings"]] == ["changed"]
    changed = payload["findings"][0]
    # @req vdikmi category, id, and both reference lists are present
    # @req gjvycp id is the HEAD identifier
    # @req b5kpix new_id and statement are present
    assert changed["id"] == old_id
    # @req lezh7d new_id is the working-copy identifier
    assert changed["new_id"] == new_id
    # @req ihkclv statement is the new normalized sentence
    assert changed["statement"] == new
    # @req mdceft both the old id's citations and the new id's citation are listed
    # @req erjews the paths are sorted, a.py before a_late.py before b.py
    # @req r5o6gr each changed location includes stale
    # @req cxkc7o a citation of the HEAD id is stale
    # @req 6henpg the paths are relative to this working directory
    # @req rscgxv the citations were read from the trees on disk
    assert changed["source_references"] == [
        {"role": "source", "path": "src/a.py", "line": 1, "stale": True},
        {"role": "source", "path": "src/a_late.py", "line": 1, "stale": True},
        {"role": "source", "path": "src/b.py", "line": 1, "stale": True},
    ]
    # @req oxxglo the citation of the new id is not stale
    assert changed["test_references"] == [
        {"role": "test", "path": "tests/test_parse.py", "line": 1, "stale": True},
        {"role": "test", "path": "tests/test_parse.py", "line": 2, "stale": False},
    ]
    # @req vhek3i the unchanged trailer id is omitted
    assert kept_id not in {item["id"] for item in payload["findings"]}
    # @req rhmxro the trees are unchanged by the command
    assert _snapshot(project) == before

    capsys.readouterr()
    with pytest.raises(SystemExit):
        main(["diff"])
    rendered = capsys.readouterr().out
    # @req yc2se7 category, HEAD id, arrow, new id, then the statement
    # @req shltfk the HEAD sentence is the one that was committed
    # @req yzulps the statement is the sentence now on disk
    # @req dmxk2y the two wordings were compared
    # @req 54waew they are close enough to pair
    # @req nnfyh3 the pair happened at or above 0.92
    assert rendered.index(f"changed {old_id} → {new_id}") < rendered.index(f"\n  {new}")
    # @req bf4pgb stale is written before a stale source location
    assert rendered.index(f"\n  {new}") < rendered.index("\n  stale source src/a.py:1")
    # @req mzp5ij every source location comes before the test locations
    assert rendered.index("\n  stale source src/b.py:1") < rendered.index(
        "\n  stale test tests/test_parse.py:1"
    )
    assert rendered.index("\n  stale test tests/test_parse.py:1") < rendered.index(
        "\n  test tests/test_parse.py:2"
    )
    # @req epsgvd the fresh test citation is not prefixed with stale
    assert "\n  stale test tests/test_parse.py:2" not in rendered
    assert f"removed {old_id}" not in rendered
    assert f"added {new_id}" not in rendered
    assert rendered.strip().endswith("skipped_files=0")
    assert (
        rendered.strip().splitlines()[-1]
        == "diff  ok=false  changed=1  added=0  removed=0  skipped_files=0"
    )  # @req bh4632 summary line names ok, changed, added, removed
    assert "src/noise.py" not in rendered


def test_covered_blocks_until_links_match_the_new_wording(
    project: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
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
    # @req f3xz7t stale links leave the finding uncovered, so the exit is 1
    assert blocked.value.code == 1
    blocked_payload = json.loads(capsys.readouterr().out)
    assert blocked_payload["ok"] is False
    # @req plvc6q the old citation is still stale
    assert blocked_payload["findings"][0]["source_references"][0]["stale"] is True

    _write(project / "src" / "widget.py", f"# {_MARK} {green_id}\n")
    _write(project / "tests" / "test_widget.py", f"# {_MARK} {green_id}\n")
    with pytest.raises(SystemExit) as allowed:
        main(["diff", "--format", "json"])
    # @req js6qxl once every finding is covered the exit is 0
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
    red = "The widget MUST be red."
    blue = "The widget MUST be blue."
    red_id = requirement_id(red)
    blue_id = requirement_id(blue)
    empty = Scan(references=[], malformed=[], skipped=[], errors=[])

    code, removed = build_diff(f"{red}\n", "", empty)
    # @req dyucyk a removed finding with no citations is covered
    # @req js6qxl that covered finding exits 0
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
    # @req f3xz7t a leftover source citation makes the removed finding uncovered
    assert code == 1 and still_linked.ok is False

    code, added = build_diff("", f"{blue}\n", empty)
    # @req t6edtz an added finding with no citations is not covered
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
    # @req t6edtz a source citation and a test citation cover the added finding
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
    # @req zgo2p7 removed red comes before the added sentences, in their own order
    # @req atibvv red was only at HEAD and was not paired, so it is removed
    # @req 6ls53t green and yellow are only in the working copy, so they are added
    # @req nnfyh3 blue was not paired away; it is simply unchanged and omitted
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
    # @req ff4gvi restoring the same sentences reports nothing
    # @req js6qxl that empty report exits 0
    assert same.value.code == 0
    same_payload = json.loads(capsys.readouterr().out)
    # @req f2ahqd ok is true on that exit
    assert same_payload["ok"] is True
    assert same_payload["findings"] == []
    assert same_payload["summary"]["changed"] == 0
    assert same_payload["summary"]["added"] == 0
    assert same_payload["summary"]["removed"] == 0


def test_pairing_prefers_the_closer_edit_and_breaks_ties_in_document_order() -> None:
    stem = "The pump MUST run"
    old = f"{stem}."
    early = f"{stem} QQ."
    late = f"{stem} ZZ."
    closer = f"{stem}!"
    empty = Scan(references=[], malformed=[], skipped=[], errors=[])

    _code, preferred = build_diff(f"{old}\n", f"{early}\n\n{closer}\n", empty)
    # @req dmxk2y the HEAD-only sentence is compared with each working-copy-only one
    # @req 54waew the closer punctuation edit wins on similarity
    # @req ldkmu5 that higher similarity is considered first
    # @req 6e6khj the winner is one changed finding
    assert [(item.category, item.id, item.new_id) for item in preferred.findings] == [
        ("changed", requirement_id(old), requirement_id(closer)),
        ("added", requirement_id(early), ""),
    ]

    _code, tied = build_diff(f"{old}\n", f"{early}\n\n{late}\n", empty)
    # @req 2bca2f equal similarity keeps the earlier working-copy sentence
    assert [(item.category, item.id, item.new_id) for item in tied.findings] == [
        ("changed", requirement_id(old), requirement_id(early)),
        ("added", requirement_id(late), ""),
    ]

    _code, head_tie = build_diff(f"{early}\n\n{late}\n", f"{old}\n", empty)
    # @req 2bca2f equal similarity keeps the earlier HEAD sentence
    # @req nnfyh3 the later HEAD sentence is not also paired
    assert [(item.category, item.id, item.new_id) for item in head_tie.findings] == [
        ("changed", requirement_id(early), requirement_id(old)),
        ("removed", requirement_id(late), ""),
    ]


def test_a_nearby_rewrite_uses_a_lower_threshold_than_a_moved_sentence() -> None:
    empty = Scan(references=[], malformed=[], skipped=[], errors=[])
    nearby_old = "The baseline MUST be the blob of the specification path at HEAD."
    nearby_new = (
        "req diff MUST read the baseline from the git blob "
        "of the specification path at HEAD."
    )
    _code, nearby = build_diff(f"{nearby_old}\n", f"{nearby_new}\n", empty)
    # @req ih47fx the two lines are aligned
    # @req ey224e they occupy the same replaced span, so they are near
    # @req qbqq4f near and at least 0.75, so they pair
    assert [(item.category, item.id, item.new_id) for item in nearby.findings] == [
        ("changed", requirement_id(nearby_old), requirement_id(nearby_new)),
    ]

    different_old = "unaddressed MUST count the findings that are not addressed."
    different_new = "added MUST count the findings whose category is added."
    _code, different = build_diff(f"{different_old}\n", f"{different_new}\n", empty)
    # @req c4cqfm these sentences are below 0.75, so they stay removed and added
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
    # @req 7fqdyh blank lines do not keep the moved sentence in a different span
    # @req kfqryv a sentence that is not near still pairs once it reaches 0.92
    # @req nnfyh3 that 0.92 pair is one changed finding
    assert [(item.category, item.id, item.new_id) for item in moved.findings] == [
        ("changed", requirement_id(moved_old), requirement_id(moved_new)),
    ]


def test_working_copy_includes_staged_and_unstaged_edits(
    project: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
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
    # @req wvidty the working copy is the unstaged text, not the staged blob
    assert finding["statement"] == unstaged


def test_absent_baseline_adds_every_working_identifier(
    project: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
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
    # @req chg6gn no blob at HEAD, so the working sentence is added
    # @req ksrqva the added finding includes statement
    # @req chsqbe that statement is the normalized working-copy sentence
    # @req nrafi7 the location has no stale field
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
    # @req qhudgk deleting the file reports the baseline sentence as removed
    assert [item["category"] for item in payload["findings"]] == ["removed"]
    removed = payload["findings"][0]
    assert removed["id"] == requirement_id(sentence)
    # @req p7mhfe the removed location has no stale field
    assert removed["source_references"] == [
        {"role": "source", "path": "src/widget.py", "line": 1}
    ]
    assert removed["test_references"] == []


def test_spec_option_selects_the_compared_path(
    project: Path,
    capsys: pytest.CaptureFixture[str],
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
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
        # @req ki3c4x --spec OTHER.md is the path read at HEAD and on disk
        # @req n6qsem OTHER.md is resolved from this working directory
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
    # @req xwhbaq a spec outside the work tree exits 2
    assert rejected.value.code == 2
    assert captured.out == ""
    assert "outside the git working tree" in captured.err


def test_diff_exits_2_when_git_or_the_baseline_cannot_be_read(
    project: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as outside:
        main(["diff"])
    captured = capsys.readouterr()
    # @req 26uqkb outside a git work tree exits 2 with no report
    assert outside.value.code == 2
    assert captured.out == ""
    assert "not inside a git working tree" in captured.err

    _git(project, "init", "-b", "main")
    with pytest.raises(SystemExit) as no_head:
        main(["diff"])
    captured = capsys.readouterr()
    # @req byys3e a repository with no HEAD exits 2
    assert no_head.value.code == 2
    assert captured.out == ""
    assert "HEAD does not exist." in captured.err

    _write(project / "README.md", "notes\n")
    _commit(project)
    with pytest.raises(SystemExit) as missing:
        main(["diff"])
    captured = capsys.readouterr()
    # @req nvxoip missing from HEAD and from disk exits 2
    assert missing.value.code == 2
    assert captured.out == ""
    assert "does not exist" in captured.err

    spec = project / "SPECIFICATION.md"
    spec.mkdir()
    with pytest.raises(SystemExit) as directory:
        main(["diff"])
    captured = capsys.readouterr()
    # @req w6lnof a specification path that is a directory exits 2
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
    # @req 3rudtb a HEAD entry that is not a file exits 2
    assert not_file.value.code == 2
    assert captured.out == ""
    assert "is not a file" in captured.err

    spec.write_bytes(b"\xff")
    _commit(project)
    _write(spec, "The widget MUST be red.\n")
    with pytest.raises(SystemExit) as bad_blob:
        main(["diff"])
    captured = capsys.readouterr()
    # @req wjt2qm a baseline blob that is not UTF-8 exits 2
    assert bad_blob.value.code == 2
    assert captured.out == ""
    assert "not valid UTF-8" in captured.err


def test_shared_options_are_accepted(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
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
        # @req xrsens --spec was accepted
        # @req f7c424 --src was accepted
        # @req 7zcbmy --tests was accepted
        # @req v3ybpq --format json was accepted
        # @req ldxrq4 --ignore was accepted
        # @req 6xzp7r --marker was accepted
        assert json.loads(captured.out)["command"] == command[0]


def test_color_does_not_change_diff_report_characters() -> None:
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
    # @req nofiot forcing color does not change the characters
    assert plain == colored
    assert "\x1b[" not in plain
    assert _capture(report, force=False, width=40) == _capture(
        report, force=True, width=40
    )
    ansi = _capture(report, force=True, styles=True)
    assert "\x1b[" in ansi
    assert re.sub(r"\x1b\[[0-9;]*m", "", ansi) == plain
    # @req wfz46f a removed finding is its category and id, then its locations
    # @req 6fivor the removed block comes before the added block
    assert plain.index(f"removed {old_id}") < plain.index(f"added {new_id}")
    # @req ubt2aa the added finding shows its statement before its locations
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
    # @req bh4632 the line begins with diff and names ok, changed, added, removed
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
    # @req yc2se7 category, HEAD id, arrow, and the new id are on the first line
    # @req gwmacj skipped_files in the summary above counted the one skipped path
    # @req 424ule that path is why skipped_files is 1
    assert f"changed {changed_old_id} → {changed_new_id}" in changed_plain
    assert "The length field MUST be validated" in changed_plain
    assert "before the body is parsed." in changed_plain
    assert "\n  stale source src/parse.py:10" in changed_plain
    assert "\n  test tests/test_parse.py:4" in changed_plain
    assert "\n  stale test tests/test_parse.py:4" not in changed_plain


def test_build_diff_orders_locations_by_path_and_line() -> None:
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
    # @req erjews source locations are ordered by path, then by line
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
    # @req ubyspn the marker skipped the boilerplate paragraph
    # @req ro6kkt that sentence is gone, so diff reports it removed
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
