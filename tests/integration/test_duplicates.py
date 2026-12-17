"""Duplicate requirements reported by req check, and ignored copies."""

import json
import subprocess
from pathlib import Path

import pytest

from reqchk.identify import requirement_id
from reqchk.main import main

STATEMENT = "The widget MUST be red."
IDENTIFIER = requirement_id(STATEMENT)


def _cover(project: Path) -> None:
    """Cite the statement from source and from tests so only duplicates remain."""
    (project / "src" / "widget.py").write_text(
        "# @" + f"req {IDENTIFIER} paint the widget red\n", encoding="utf-8"
    )
    (project / "tests" / "test_widget.py").write_text(
        "# @" + f"req {IDENTIFIER} assert the widget is red\n", encoding="utf-8"
    )


def _check(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, dict]:
    with pytest.raises(SystemExit) as exited:
        main(["check", "--format", "json", *args])
    code = exited.value.code
    assert isinstance(code, int)
    return code, json.loads(capsys.readouterr().out)


def test_duplicate_fails_check_and_lists_every_location(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (project / "SPECIFICATION.md").write_text(
        f"{STATEMENT}\n\nOther prose.\n\nThe widget  MUST be red.\n",
        encoding="utf-8",
    )
    _cover(project)

    code, payload = _check(capsys)

    # @req 4whcmc a covered statement repeated elsewhere still fails the check
    # @req kqpizm duplicate-statement is one of the blocking categories
    assert code == 1
    assert payload["ok"] is False
    # @req jgcdbb the whitespace-folded copy is one duplicate-statement finding
    assert [item["category"] for item in payload["findings"]] == ["duplicate-statement"]
    finding = payload["findings"][0]
    assert finding["id"] == IDENTIFIER
    # @req 7s532z both places the statement occurs are listed
    # @req auq3r7 each location carries the spec path and its line
    assert [(place["path"], place["line"]) for place in finding["locations"]] == [
        ("SPECIFICATION.md", 1),
        ("SPECIFICATION.md", 5),
    ]
    assert payload["summary"]["duplicate_statement"] == 1

    with pytest.raises(SystemExit) as text:
        main(["check"])
    out = capsys.readouterr().out
    # @req 3wjfe2 the text finding opens with the first location and the category
    assert f"SPECIFICATION.md:1: duplicate-statement {IDENTIFIER}" in out
    # @req 3y3kcg the later location is indented beneath it
    assert "spec SPECIFICATION.md:5" in out
    assert text.value.code == 1


def test_ignored_copy_is_not_a_duplicate(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (project / "SPECIFICATION.md").write_text(
        f"{STATEMENT}\n\n<!-- reqchk: ignore -->\n\n{STATEMENT}\n",
        encoding="utf-8",
    )
    _cover(project)

    code, payload = _check(capsys)

    # @req ro6kkt the ignored copy is not a requirement
    # @req pcgzq5 the ignored copy records no specification location
    assert payload["summary"]["duplicate_statement"] == 0
    assert payload["findings"] == []
    assert code == 0


def test_diff_ignores_an_added_duplicate(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    spec = project / "SPECIFICATION.md"
    spec.write_text(f"{STATEMENT}\n", encoding="utf-8")
    _cover(project)
    git = ["git", "-c", "user.email=t@example.com", "-c", "user.name=t"]
    subprocess.run(["git", "init", "-q"], check=True)
    subprocess.run(["git", "add", "."], check=True)
    subprocess.run([*git, "commit", "-qm", "base"], check=True)
    spec.write_text(f"{STATEMENT}\n\n{STATEMENT}\n", encoding="utf-8")

    with pytest.raises(SystemExit) as exited:
        main(["diff", "--format", "json"])
    payload = json.loads(capsys.readouterr().out)

    # @req bb7gf3 the repeated copy is the same requirement, so the id set is unchanged
    assert payload["findings"] == []
    assert exited.value.code == 0
    code, checked = _check(capsys)
    # @req 4whcmc req check is where the added copy is reported as a failure
    assert code == 1
    assert checked["summary"]["duplicate_statement"] == 1
