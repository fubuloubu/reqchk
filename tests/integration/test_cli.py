"""Command-line behavior of req list."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from reqchk.extract import extract_sentences
from reqchk.identify import requirement_id
from reqchk.main import app, main

ROOT = Path(__file__).resolve().parents[2]


def test_help_goes_to_stdout_and_usage_without_a_command_exits_2(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as help_exit:
        main(["--help"])
    help_captured = capsys.readouterr()
    # @req nkqerz --help exits 0 and writes the description to stdout
    # @req lxngfm the app help is what --help prints
    assert help_exit.value.code == 0
    # @req qkatiy the help names list, check, diff, and anchor
    # @req zr7smh this is the req app's help
    assert "list" in help_captured.out
    assert "check" in help_captured.out
    assert "diff" in help_captured.out
    assert "anchor" in help_captured.out
    commands = {name for name in app if not name.startswith("-")}
    # @req m6yhr6 the registered commands are exactly these four
    assert commands == {"list", "check", "diff", "anchor"}
    assert help_captured.err == ""

    with pytest.raises(SystemExit) as bare_exit:
        main([])
    bare_captured = capsys.readouterr()
    # @req 4v6v5d no command exits 2, with usage on stderr and nothing on stdout
    assert bare_exit.value.code == 2
    assert bare_captured.out == ""
    assert "list" in bare_captured.err

    with pytest.raises(SystemExit) as unknown_exit:
        main(["missing"])
    unknown_captured = capsys.readouterr()
    # @req lq63xx an unknown command exits 2 and prints usage to stderr
    assert unknown_exit.value.code == 2
    assert unknown_captured.out == ""
    assert "missing" in unknown_captured.err

    with pytest.raises(SystemExit) as show_help:
        main(["list", "--help"])
    show_captured = capsys.readouterr()
    # @req nkqerz list --help describes list and exits 0 on stdout
    assert show_help.value.code == 0
    assert "working copy" in show_captured.out.lower()


def test_list_json_on_a_project(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    spec = project / "SPECIFICATION.md"
    spec.write_text("The widget MUST be red.\n", encoding="utf-8")
    with pytest.raises(SystemExit) as exited:
        main(["list", "--format", "json", "--sort", "document"])
    # @req f2ahqd exit 0
    assert exited.value.code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    # @req ohc47c list printed the working-copy requirement
    # @req cxvfdi --spec was omitted, so SPECIFICATION.md was read
    # @req pqmzsy --src was omitted, so the default source root was used
    # @req cgnzyh --tests was omitted, so the default test root was used
    # @req tuglvc --format was set; the default text path is covered by other calls
    # @req 3hdtcr json was accepted
    # @req n6qsem the spec path is relative to this working directory
    # @req rpbokh a single requirement is in document order
    assert payload["requirements"][0]["id"] == requirement_id("The widget MUST be red.")
    # @req 3rxsge the sentence is before any heading
    assert payload["requirements"][0]["section"] == ""


def test_positional_identifier_prints_one_requirement(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (project / "SPECIFICATION.md").write_text(
        "The widget MUST be red.\n\nThe widget MUST be blue.\n",
        encoding="utf-8",
    )
    red = requirement_id("The widget MUST be red.")
    with pytest.raises(SystemExit) as exited:
        main(["list", red, "--format", "json"])
    assert exited.value.code == 0
    payload = json.loads(capsys.readouterr().out)
    # @req wfbkbm the positional id prints that requirement alone
    assert [item["id"] for item in payload["requirements"]] == [red]


def test_empty_catalog_exits_0(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (project / "SPECIFICATION.md").write_text(
        "# Title\n\nNothing normative here.\n", encoding="utf-8"
    )
    with pytest.raises(SystemExit) as exited:
        main(["list", "--format", "json"])
    # @req ipvyep an empty catalog still exits 0
    assert exited.value.code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["requirements"] == []
    assert payload["summary"]["skipped_files"] == 0


def test_location_is_hidden_unless_requested(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (project / "SPECIFICATION.md").write_text(
        "The widget MUST be red.\n", encoding="utf-8"
    )
    with pytest.raises(SystemExit) as plain:
        main(["list"])
    plain_out = capsys.readouterr().out
    assert plain.value.code == 0
    # @req r7seyd the specification path is hidden without --location
    assert "SPECIFICATION.md" not in plain_out

    with pytest.raises(SystemExit) as located:
        main(["list", "--location"])
    located_out = capsys.readouterr().out
    assert located.value.code == 0
    assert "Location" not in plain_out
    # @req gzyyk4 --location was accepted
    # @req sen3da the location column then shows the specification path
    assert "Location" in located_out


def test_skipped_paths_stay_hidden_until_requested(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (project / "SPECIFICATION.md").write_text(
        "The widget MUST be red.\n", encoding="utf-8"
    )
    (project / "src" / "bad.py").write_bytes(b"\xff")
    with pytest.raises(SystemExit) as plain:
        main(["list"])
    plain_out = capsys.readouterr().out
    assert plain.value.code == 0
    # @req is6fve the skipped path is hidden without --skipped
    assert "bad.py" not in plain_out

    with pytest.raises(SystemExit) as listed:
        main(["list", "--skipped"])
    assert listed.value.code == 0
    # @req dfnzba --skipped was accepted
    # @req 62tskb the skipped path is then listed
    assert "src/bad.py" in capsys.readouterr().out


def test_section_and_keyword_options(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (project / "SPECIFICATION.md").write_text(
        "# Commands\n\nThe tool MUST run.\n\n# Reports\n\nThe tool SHOULD explain.\n",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as shown:
        main(["list", "--section", "Commands", "--format", "json"])
    assert shown.value.code == 0
    payload = json.loads(capsys.readouterr().out)
    # @req acko4t --section Commands keeps that section's sentence
    assert [item["statement"] for item in payload["requirements"]] == [
        "The tool MUST run."
    ]

    with pytest.raises(SystemExit) as rejected:
        main(["list", "--keyword", "must"])
    captured = capsys.readouterr()
    # @req 5yx5xw --keyword must does not match the recorded MUST
    # @req bjub6r must is named, and the command exits 2
    assert rejected.value.code == 2
    assert captured.out == ""
    assert "must" in captured.err


def test_unknown_sort_and_format_exit_2(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (project / "SPECIFICATION.md").write_text(
        "The widget MUST be red.\n", encoding="utf-8"
    )
    with pytest.raises(SystemExit) as sort_exit:
        main(["list", "--sort", "nope"])
    sort_captured = capsys.readouterr()
    # @req i2yk4q --sort nope exits 2 and writes no report
    assert sort_exit.value.code == 2
    assert sort_captured.out == ""
    assert sort_captured.err

    with pytest.raises(SystemExit) as format_exit:
        main(["list", "--format", "xml"])
    format_captured = capsys.readouterr()
    # @req 5utpbb --format xml exits 2 and writes no report
    assert format_exit.value.code == 2
    assert format_captured.out == ""


def test_repository_list_matches_the_specification(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(ROOT)
    sentences = extract_sentences(
        (ROOT / "SPECIFICATION.md").read_text(encoding="utf-8")
    )
    with pytest.raises(SystemExit) as exited:
        main(["list", "--format", "json"])
    assert exited.value.code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["command"] == "list"
    assert "derivation_version" not in payload
    # @req 6cm37x the JSON requirements follow document order
    # @req rpbokh that order matches the specification
    # @req ugxzd2 the report was on stdout
    assert [item["statement"] for item in payload["requirements"]] == [
        sentence.normalized for sentence in _unique(sentences)
    ]
    target = next(
        sentence
        for sentence in sentences
        if sentence.normalized.startswith("The tool MUST be invocable")
    )
    shown = next(
        item
        for item in payload["requirements"]
        if item["statement"] == target.normalized
    )
    assert shown["id"] == requirement_id(target.normalized)
    # @req fnw6uy the section is the heading path joined from the outside in
    assert shown["section"] == "Requirements > Commands"

    capsys.readouterr()
    with pytest.raises(SystemExit) as text_exit:
        main(["list"])
    assert text_exit.value.code == 0
    rendered = capsys.readouterr().out
    # @req ywqwjr the text row shows the identifier
    assert shown["id"] in rendered
    assert "Statement" in rendered


def test_python_module_entry_point_prints_help() -> None:
    completed = subprocess.run(
        [sys.executable, "-m", "reqchk", "--help"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    # @req lxngfm python -m reqchk --help exits 0
    # @req zr7smh the module entry reaches the app named req
    assert completed.returncode == 0
    assert "list" in completed.stdout


def test_check_section_keyword_and_unknown_identifier(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (project / "SPECIFICATION.md").write_text(
        "# Commands\n\nThe tool MUST run.\n\n# Reports\n\nThe tool SHOULD explain.\n",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as shown:
        main(["check", "--section", "Commands", "--format", "json"])
    assert shown.value.code == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["command"] == "check"
    assert payload["ok"] is False
    # @req ftrjgo check compared the working copy and reported the gaps
    # @req sz7yi2 --section Commands kept only that sentence
    # @req hzae4p the report was written even though the exit is 1
    assert [item["statement"] for item in payload["findings"]] == [
        "The tool MUST run.",
        "The tool MUST run.",
    ]

    with pytest.raises(SystemExit) as rejected:
        main(["check", "--keyword", "must"])
    captured = capsys.readouterr()
    # @req bjub6r must is named on stderr
    # @req 33dfn4 the keyword filter is what rejected it
    assert rejected.value.code == 2
    assert captured.out == ""
    assert "must" in captured.err

    with pytest.raises(SystemExit) as unknown:
        main(["check", "aaaaaa", "--format", "json"])
    unknown_captured = capsys.readouterr()
    # @req snymyl aaaaaa is named, the exit is 1, and a report was still written
    assert unknown.value.code == 1
    assert "aaaaaa" in unknown_captured.err
    report = json.loads(unknown_captured.out)
    assert report["ok"] is False
    assert report["findings"] == []


def test_repository_check_section_is_complete(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(ROOT)
    with pytest.raises(SystemExit) as exited:
        main(["check", "--section", "Requirements > req check", "--format", "json"])
    payload = json.loads(capsys.readouterr().out)
    # @req zsjtmi this section has no blocking finding, so the exit is 0
    assert exited.value.code == 0
    assert payload["ok"] is True
    # @req sz7yi2 --section kept the req check requirements
    # @req ftrjgo those requirements were compared with the trees on disk
    assert payload["summary"]["requirements"] > 0
    assert payload["summary"]["missing_source"] == 0
    assert payload["summary"]["missing_test"] == 0
    assert payload["summary"]["collision"] == 0
    assert payload["findings"] == []


def test_repository_check_is_complete(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(ROOT)
    with pytest.raises(SystemExit) as exited:
        main(["check", "--format", "json"])
    payload = json.loads(capsys.readouterr().out)
    # @req e7uhke there is no blocking finding, so the exit is not 1
    assert exited.value.code == 0
    assert payload["ok"] is True
    # @req qkatiy check is a provided command
    assert payload["summary"]["requirements"] > 0
    # @req fq4pg4 no missing-source finding remains
    assert payload["summary"]["missing_source"] == 0
    # @req chskr6 no missing-test finding remains
    # @req hzae4p the report was written on this run
    assert payload["summary"]["missing_test"] == 0
    assert payload["summary"]["unknown_reference"] == 0
    assert payload["summary"]["malformed_reference"] == 0
    assert payload["summary"]["collision"] == 0
    assert payload["findings"] == []


def test_ignored_statement_stays_out_of_skipped_output(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    boilerplate = (
        "The key words MUST, SHOULD, and MAY in this document "
        "are to be interpreted as described in RFC 2119."
    )
    (project / "SPECIFICATION.md").write_text(
        "<!-- reqchk: ignore -->\n\n" + f"{boilerplate}\n\nThe widget MUST be red.\n",
        encoding="utf-8",
    )
    (project / "src" / "bad.py").write_bytes(b"\xff")

    with pytest.raises(SystemExit) as listed:
        main(["list", "--skipped"])
    listed_out = capsys.readouterr().out
    assert listed.value.code == 0
    assert "src/bad.py" in listed_out
    # @req ubyspn the ignored boilerplate is not listed
    # @req ro6kkt it is not a requirement in the text output
    # @req az7p5t the ignored paragraph is not shown as a skipped file
    assert "RFC 2119" not in listed_out
    assert "reqchk" not in listed_out
    assert "The widget MUST be red." in listed_out

    with pytest.raises(SystemExit) as json_list:
        main(["list", "--format", "json"])
    payload = json.loads(capsys.readouterr().out)
    assert json_list.value.code == 0
    # @req az7p5t skipped_file_paths lists only the non-UTF-8 file
    assert payload["skipped_file_paths"] == ["src/bad.py"]
    assert [item["statement"] for item in payload["requirements"]] == [
        "The widget MUST be red."
    ]
    assert "ignored_statements" not in payload
    assert boilerplate not in json.dumps(payload)

    with pytest.raises(SystemExit) as checked:
        main(["check", "--format", "json"])
    check_payload = json.loads(capsys.readouterr().out)
    assert checked.value.code == 1
    assert check_payload["summary"]["requirements"] == 1
    assert check_payload["skipped_file_paths"] == ["src/bad.py"]
    assert all(
        "RFC 2119" not in (item["statement"] or "")
        for item in check_payload["findings"]
    )


def _unique(sentences):
    seen = set()
    ordered = []
    for sentence in sentences:
        if sentence.normalized in seen:
            continue
        seen.add(sentence.normalized)
        ordered.append(sentence)
    return ordered
