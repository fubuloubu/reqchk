"""Command-line behavior of req list."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from reqchk.extract import extract_sentences
from reqchk.identify import requirement_id
from reqchk.main import main

ROOT = Path(__file__).resolve().parents[2]


def test_help_goes_to_stdout_and_usage_without_a_command_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    # @req zr7smh
    # @req 4v6v5d
    # @req lq63xx
    # @req lxngfm
    # @req nkqerz
    # @req skqhly
    with pytest.raises(SystemExit) as help_exit:
        main(["--help"])
    help_captured = capsys.readouterr()
    assert help_exit.value.code == 0
    assert "list" in help_captured.out
    assert help_captured.err == ""

    with pytest.raises(SystemExit) as bare_exit:
        main([])
    bare_captured = capsys.readouterr()
    assert bare_exit.value.code == 2
    assert bare_captured.out == ""
    assert "list" in bare_captured.err

    with pytest.raises(SystemExit) as unknown_exit:
        main(["missing"])
    unknown_captured = capsys.readouterr()
    assert unknown_exit.value.code == 2
    assert unknown_captured.out == ""
    assert "missing" in unknown_captured.err

    with pytest.raises(SystemExit) as show_help:
        main(["list", "--help"])
    show_captured = capsys.readouterr()
    assert show_help.value.code == 0
    assert "working copy" in show_captured.out.lower()


def test_list_json_on_a_project(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # @req ohc47c
    # @req cxvfdi
    # @req yls2s2
    # @req t4jxae
    # @req tuglvc
    # @req 3hdtcr
    # @req rpbokh
    # @req 3rxsge
    # @req f2ahqd
    # @req n6qsem
    spec = project / "SPECIFICATION.md"
    spec.write_text("The widget MUST be red.\n", encoding="utf-8")
    with pytest.raises(SystemExit) as exited:
        main(["list", "--format", "json", "--sort", "document"])
    assert exited.value.code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["requirements"][0]["id"] == requirement_id("The widget MUST be red.")
    assert payload["requirements"][0]["section"] == ""


def test_positional_identifier_prints_one_requirement(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # @req wfbkbm
    (project / "SPECIFICATION.md").write_text(
        "The widget MUST be red.\n\nThe widget MUST be blue.\n",
        encoding="utf-8",
    )
    red = requirement_id("The widget MUST be red.")
    with pytest.raises(SystemExit) as exited:
        main(["list", red, "--format", "json"])
    assert exited.value.code == 0
    payload = json.loads(capsys.readouterr().out)
    assert [item["id"] for item in payload["requirements"]] == [red]


def test_empty_catalog_exits_0(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # @req ipvyep
    (project / "SPECIFICATION.md").write_text("# Title\n\nNothing normative here.\n", encoding="utf-8")
    with pytest.raises(SystemExit) as exited:
        main(["list", "--format", "json"])
    assert exited.value.code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["requirements"] == []
    assert payload["summary"]["skipped_files"] == 0


def test_location_is_hidden_unless_requested(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # @req gzyyk4
    # @req r7seyd
    # @req sen3da
    (project / "SPECIFICATION.md").write_text("The widget MUST be red.\n", encoding="utf-8")
    with pytest.raises(SystemExit) as plain:
        main(["list"])
    plain_out = capsys.readouterr().out
    assert plain.value.code == 0
    assert "SPECIFICATION.md" not in plain_out

    with pytest.raises(SystemExit) as located:
        main(["list", "--location"])
    located_out = capsys.readouterr().out
    assert located.value.code == 0
    assert "Location" not in plain_out
    assert "Location" in located_out


def test_skipped_paths_stay_hidden_until_requested(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # @req dfnzba
    # @req is6fve
    # @req 62tskb
    (project / "SPECIFICATION.md").write_text("The widget MUST be red.\n", encoding="utf-8")
    (project / "src" / "bad.py").write_bytes(b"\xff")
    with pytest.raises(SystemExit) as plain:
        main(["list"])
    plain_out = capsys.readouterr().out
    assert plain.value.code == 0
    assert "bad.py" not in plain_out

    with pytest.raises(SystemExit) as listed:
        main(["list", "--skipped"])
    assert listed.value.code == 0
    assert "src/bad.py" in capsys.readouterr().out


def test_section_and_keyword_options(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # @req acko4t
    # @req 5yx5xw
    # @req bjub6r
    (project / "SPECIFICATION.md").write_text(
        "# Commands\n\nThe tool MUST run.\n\n# Reports\n\nThe tool SHOULD explain.\n",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as shown:
        main(["list", "--section", "Commands", "--format", "json"])
    assert shown.value.code == 0
    payload = json.loads(capsys.readouterr().out)
    assert [item["statement"] for item in payload["requirements"]] == ["The tool MUST run."]

    with pytest.raises(SystemExit) as rejected:
        main(["list", "--keyword", "must"])
    captured = capsys.readouterr()
    assert rejected.value.code == 2
    assert captured.out == ""
    assert "must" in captured.err


def test_unknown_sort_and_format_exit_2(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # @req i2yk4q
    # @req 5utpbb
    (project / "SPECIFICATION.md").write_text("The widget MUST be red.\n", encoding="utf-8")
    with pytest.raises(SystemExit) as sort_exit:
        main(["list", "--sort", "nope"])
    sort_captured = capsys.readouterr()
    assert sort_exit.value.code == 2
    assert sort_captured.out == ""
    assert sort_captured.err

    with pytest.raises(SystemExit) as format_exit:
        main(["list", "--format", "xml"])
    format_captured = capsys.readouterr()
    assert format_exit.value.code == 2
    assert format_captured.out == ""


def test_repository_list_matches_the_specification(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    # @req 6cm37x
    # @req rpbokh
    # @req fnw6uy
    # @req ugxzd2
    # @req ywqwjr
    monkeypatch.chdir(ROOT)
    sentences = extract_sentences((ROOT / "SPECIFICATION.md").read_text(encoding="utf-8"))
    with pytest.raises(SystemExit) as exited:
        main(["list", "--format", "json"])
    assert exited.value.code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["command"] == "list"
    assert "derivation_version" not in payload
    assert [item["statement"] for item in payload["requirements"]] == [
        sentence.normalized for sentence in _unique(sentences)
    ]
    target = next(sentence for sentence in sentences if sentence.normalized.startswith("The tool MUST be invocable"))
    shown = next(item for item in payload["requirements"] if item["statement"] == target.normalized)
    assert shown["id"] == requirement_id(target.normalized)
    assert shown["section"] == "Requirements > Commands"

    capsys.readouterr()
    with pytest.raises(SystemExit) as text_exit:
        main(["list"])
    assert text_exit.value.code == 0
    rendered = capsys.readouterr().out
    assert shown["id"] in rendered
    assert "Statement" in rendered


def test_python_module_entry_point_prints_help() -> None:
    # @req zr7smh
    # @req lxngfm
    completed = subprocess.run(
        [sys.executable, "-m", "reqchk", "--help"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0
    assert "list" in completed.stdout


def _unique(sentences):
    seen = set()
    ordered = []
    for sentence in sentences:
        if sentence.normalized in seen:
            continue
        seen.add(sentence.normalized)
        ordered.append(sentence)
    return ordered
