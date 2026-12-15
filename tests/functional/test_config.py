"""Project marker and per-file ignore configuration."""

import json
from pathlib import Path

import pytest

from reqchk.identify import requirement_id
from reqchk.main import main
from reqchk.refs import DEFAULT_MARKER, load_settings, scan_roots, scan_text


def test_custom_marker_is_literal_and_bounded() -> None:
    references, malformed = scan_text(
        "\n".join(
            [
                "req: abcdef keep",
                "myreq: 222222",
                "REQ: 333333",
                f"{DEFAULT_MARKER} 444444",
                "prefix req: 555555 req: 666666",
            ]
        ),
        role="source",
        path="src/token.sol",
        marker="req:",
    )
    # @req qerpmi req: plus whitespace plus the id is a reference
    # @req chjpxd myreq: does not match, and a second req: on the line does
    # @req zi3jkm REQ: is a different marker and is ignored
    assert [item.requirement_id for item in references] == [
        "abcdef",
        "555555",
        "666666",
    ]
    assert malformed == []
    default_refs, _ = scan_text(
        f"{DEFAULT_MARKER} abcdef\n", role="source", path="src/a.py"
    )
    # @req sdsrnw omitting the marker argument uses the built-in spelling
    assert [item.requirement_id for item in default_refs] == ["abcdef"]


def test_ignore_skips_a_file_and_a_directory_without_recording_it(
    project: Path,
) -> None:
    marker = "@" + "req"
    (project / "src" / "keep.py").write_text(f"# {marker} abcdef\n", encoding="utf-8")
    (project / "src" / "skip.py").write_text(f"# {marker} 222222\n", encoding="utf-8")
    vendor = project / "src" / "vendor"
    vendor.mkdir()
    (vendor / "lib.js").write_text(f"// {marker} 333333\n", encoding="utf-8")
    (vendor / "bad.bin").write_bytes(b"\xff")
    scan = scan_roots(
        project / "src",
        project / "tests",
        project / "SPECIFICATION.md",
        ignore=("src/skip.py", "src/vendor"),
    )
    # @req 5gsiiv skip.py and everything under vendor are left out
    # @req sybahi 222222 and 333333 are not references
    assert [item.requirement_id for item in scan.references] == ["abcdef"]
    assert scan.malformed == []
    # @req tyxoae the ignored binary is not listed as a skipped file
    assert scan.skipped == []
    assert scan.errors == []


def test_toml_supplies_the_marker_and_ignore_paths(project: Path) -> None:
    (project / "SPECIFICATION.md").write_text(
        "The widget MUST be red.\n", encoding="utf-8"
    )
    identifier = requirement_id("The widget MUST be red.")
    (project / "src" / "token.sol").write_text(
        f"/// req: {identifier}\n", encoding="utf-8"
    )
    (project / "src" / "noise.sol").write_text("/// req: 222222\n", encoding="utf-8")
    (project / "tests" / "test_token.py").write_text(
        f"# req: {identifier}\n", encoding="utf-8"
    )
    (project / ".reqchk.toml").write_text(
        "\n".join(
            [
                '# ignore = ["src/token.sol"]',
                "",
                'marker = "  req:  "',
                'ignore = ["  src/noise.sol  "]',
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    settings, error = load_settings(project, marker=None, ignore=())
    assert error is None and settings is not None
    # @req gcpwjx the file in this working directory was read
    # @req enqp7q the spaces around req: are gone
    assert settings.marker == "req:"
    # @req 2lkevg the spaces around the ignore path are gone
    assert settings.ignore == ("src/noise.sol",)
    # @req 2fl75b source and tests were omitted, so the defaults remain
    # @req pqmzsy the default source root is src
    assert settings.source == Path("src")
    # @req cgnzyh the default test root is tests
    assert settings.tests == Path("tests")
    bare, bare_error = load_settings(project / "src", marker=None, ignore=())
    assert bare_error is None and bare is not None
    # @req dy7frr a directory with no .reqchk.toml keeps every default
    assert bare.marker == DEFAULT_MARKER
    assert bare.ignore == ()
    assert bare.source == Path("src")
    assert bare.tests == Path("tests")


def test_options_replace_the_marker_and_add_ignore_paths(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (project / "SPECIFICATION.md").write_text(
        "The widget MUST be red.\n", encoding="utf-8"
    )
    identifier = requirement_id("The widget MUST be red.")
    marker = "@" + "req"
    (project / "src" / "kept.py").write_text(
        f"# {marker} {identifier}\n", encoding="utf-8"
    )
    (project / "src" / "file_ignored.py").write_text(
        f"# {marker} 222222\n", encoding="utf-8"
    )
    (project / "src" / "cli_ignored.py").write_text(
        f"# {marker} 333333\n", encoding="utf-8"
    )
    (project / "tests" / "test_kept.py").write_text(
        f"# {marker} {identifier}\n", encoding="utf-8"
    )
    (project / ".reqchk.toml").write_text(
        'marker = "req:"\nignore = ["src/file_ignored.py"]\n',
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as exited:
        main(
            [
                "check",
                "--format",
                "json",
                "--marker",
                marker,
                "--ignore",
                "src/cli_ignored.py",
            ]
        )
    assert exited.value.code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    # @req vtuix6 --marker replaced req:, so the built-in spelling counts
    # @req cc3gk2 check accepted that --marker value
    # @req jhshf4 --ignore dropped cli_ignored.py on top of the file's ignore
    # @req 3iydc2 the option was given and the command accepted it
    assert payload["findings"] == []
    assert payload["summary"]["with_source"] == 1
    assert payload["summary"]["with_tests"] == 1


def test_configured_roots_apply_until_flags_replace_them(
    project: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (project / "SPECIFICATION.md").write_text(
        "The widget MUST be red.\n", encoding="utf-8"
    )
    identifier = requirement_id("The widget MUST be red.")
    marker = "@" + "req"
    (project / "src" / "decoy.py").write_text(
        "# " + "@" + "req 222222\n", encoding="utf-8"
    )
    contracts = project / "contracts"
    checks = project / "checks"
    contracts.mkdir()
    checks.mkdir()
    (contracts / "token.sol").write_text(
        f"// {marker} {identifier}\n", encoding="utf-8"
    )
    (checks / "token.py").write_text(f"# {marker} {identifier}\n", encoding="utf-8")
    (project / ".reqchk.toml").write_text(
        'source = " contracts "\ntests = " checks "\n',
        encoding="utf-8",
    )

    with pytest.raises(SystemExit) as listed:
        main(["list", "--format", "json"])
    assert listed.value.code == 0
    payload = json.loads(capsys.readouterr().out)
    # @req mxuic6 source = " contracts " was stripped and used
    assert (
        payload["requirements"][0]["source_references"][0]["path"]
        == "contracts/token.sol"
    )
    # @req penbgy tests = " checks " was stripped and used
    assert payload["requirements"][0]["test_references"][0]["path"] == "checks/token.py"

    with pytest.raises(SystemExit):
        main(["list"])
    rendered = capsys.readouterr().out
    assert "contracts" in rendered
    assert "checks" in rendered

    with pytest.raises(SystemExit) as overridden:
        main(["check", "--format", "json", "--src", "src", "--tests", "tests"])
    assert overridden.value.code == 1
    overridden_payload = json.loads(capsys.readouterr().out)
    # @req xzy4ga --src src replaced the contracts root
    assert overridden_payload["summary"]["with_source"] == 0
    # @req euvr7b --tests tests replaced the checks root
    assert overridden_payload["summary"]["with_tests"] == 0
    assert overridden_payload["summary"]["unknown_reference"] == 1
    paths = [
        location["path"]
        for item in overridden_payload["findings"]
        for location in item["locations"]
    ]
    assert any(path.startswith("src/") for path in paths)
    assert not any(path.startswith("contracts/") for path in paths)


def test_bad_toml_exits_2_without_a_report(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (project / "SPECIFICATION.md").write_text(
        "The widget MUST be red.\n", encoding="utf-8"
    )
    cases = [
        ("dir", None, ".reqchk.toml is a directory."),  # @req u67pwx
        ("bytes", b"\xff", ".reqchk.toml is not valid UTF-8."),  # @req btlhds
        ("text", "marker =\n", "is not valid TOML."),  # @req mtsznv
        ("text", 'marker = "a"\nmarker = "b"\n', "is not valid TOML."),  # @req mtsznv
        (
            "text",
            'please = "src"\n',
            "key please is not a marker, ignore, source, or tests setting.",
        ),  # @req h7n2o2
        ("text", "marker = 1\n", "key marker is not a string."),  # @req 3y5675
        ("text", 'marker = ""\n', "The marker is empty."),  # @req 3obzmw
        ("text", 'marker = "   "\n', "The marker is empty."),  # @req 3obzmw
        # @req mb65vm ignore must be an array of strings
        ("text", 'ignore = "src/a.py"\n', "key ignore is not an array of strings."),
        ("text", "ignore = [1]\n", "key ignore is not an array of strings."),
        ("text", 'ignore = [""]\n', "The ignore path is empty."),  # @req v2bh6y
        ("text", 'ignore = ["   "]\n', "The ignore path is empty."),  # @req v2bh6y
        ("text", "source = 1\n", "key source is not a string."),  # @req eleuif
        ("text", 'source = ""\n', "The source root is empty."),  # @req hsj2hi
        ("text", 'source = "   "\n', "The source root is empty."),  # @req hsj2hi
        ("text", 'tests = ["test"]\n', "key tests is not a string."),  # @req u4gtbd
        ("text", 'tests = ""\n', "The test root is empty."),  # @req olucsl
    ]
    for kind, content, expected in cases:
        path = project / ".reqchk.toml"
        if path.is_symlink() or path.exists():
            if path.is_dir() and not path.is_symlink():
                path.rmdir()
            else:
                path.unlink()
        if kind == "dir":
            path.mkdir()
        elif kind == "bytes":
            assert isinstance(content, bytes)
            path.write_bytes(content)
        else:
            assert isinstance(content, str)
            path.write_text(content, encoding="utf-8")
        with pytest.raises(SystemExit) as exited:
            main(["check", "--format", "json"])
        captured = capsys.readouterr()
        assert exited.value.code == 2
        # @req upw474 a bad config writes no report
        assert captured.out == ""
        assert expected in captured.err

    path = project / ".reqchk.toml"
    if path.exists():
        path.unlink()
    with pytest.raises(SystemExit) as empty_marker:
        main(["list", "--marker", ""])
    captured = capsys.readouterr()
    # @req 3obzmw --marker "" is rejected the same way as an empty file marker
    assert empty_marker.value.code == 2
    assert captured.out == ""
    assert "The marker is empty." in captured.err
