"""Requirement prefixes declared in specification front matter."""

import json
import subprocess
from pathlib import Path

import pytest

from reqchk.extract import extract_sentences
from reqchk.frontmatter import load_front_matter
from reqchk.identify import qualify, requirement_id
from reqchk.main import main
from reqchk.refs import scan_text

_MARK = "@" + "req"
_STATEMENT = "The widget MUST be red."


def test_reports_show_the_qualified_identifier(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # @req 7lasec
    # @req u24rbv
    # @req aoqdqw
    # @req gpbb2s
    # @req zytt3r
    derived = requirement_id(_STATEMENT)
    qualified = qualify(derived, "RQ")
    _write(
        project / "SPECIFICATION.md",
        f"---\nprefix: RQ\n---\n\n{_STATEMENT}\n",
    )
    _write(project / "src" / "widget.py", f"# {_MARK} {qualified} keep this note\n")
    with pytest.raises(SystemExit) as listed:
        main(["list", "--format", "json"])
    assert listed.value.code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["requirements"][0]["id"] == qualified
    assert payload["requirements"][0]["id"].endswith(derived)
    assert payload["requirements"][0]["id"] != derived

    capsys.readouterr()
    with pytest.raises(SystemExit) as text:
        main(["list"])
    assert text.value.code == 0
    assert qualified in capsys.readouterr().out

    capsys.readouterr()
    with pytest.raises(SystemExit) as checked:
        main(["check", "--format", "json"])
    assert checked.value.code == 1
    check_payload = json.loads(capsys.readouterr().out)
    assert check_payload["findings"][0]["id"] == qualified
    assert check_payload["findings"][0]["category"] == "missing-test"

    capsys.readouterr()
    with pytest.raises(SystemExit):
        main(["check"])
    assert f"missing-test {qualified}" in capsys.readouterr().out

    capsys.readouterr()
    with pytest.raises(SystemExit) as chosen:
        main(["list", qualified, "--format", "json"])
    assert chosen.value.code == 0
    chosen_payload = json.loads(capsys.readouterr().out)
    assert [item["id"] for item in chosen_payload["requirements"]] == [qualified]

    capsys.readouterr()
    with pytest.raises(SystemExit) as bare:
        main(["list", derived, "--format", "json"])
    bare_captured = capsys.readouterr()
    assert bare.value.code == 1
    assert bare_captured.out == ""
    assert derived in bare_captured.err


def test_diff_shows_each_copy_prefix(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # @req aoqdqw
    # @req rpbbsq
    # @req pfmxf3
    # @req shw3rs
    # @req 7lasec
    # @req u24rbv
    _git_init(project)
    derived = requirement_id(_STATEMENT)
    _write(project / "SPECIFICATION.md", f"{_STATEMENT}\n")
    _write(project / "src" / "widget.py", f"# {_MARK} {derived}\n")
    _write(project / "tests" / "test_widget.py", f"# {_MARK} {derived}\n")
    _commit(project)

    qualified = qualify(derived, "RQ")
    _write(
        project / "SPECIFICATION.md",
        f"---\nprefix: RQ\n---\n\n{_STATEMENT}\n",
    )
    _write(project / "src" / "widget.py", f"# {_MARK} {qualified}\n")
    _write(project / "tests" / "test_widget.py", f"# {_MARK} {qualified}\n")
    with pytest.raises(SystemExit) as exited:
        main(["diff", "--format", "json"])
    assert exited.value.code == 0
    payload = json.loads(capsys.readouterr().out)
    changed = payload["findings"][0]
    assert changed["category"] == "changed"
    assert changed["id"] == derived
    assert changed["new_id"] == qualified
    assert changed["source_references"][0]["stale"] is False
    assert changed["test_references"][0]["stale"] is False

    capsys.readouterr()
    with pytest.raises(SystemExit):
        main(["diff"])
    rendered = capsys.readouterr().out
    assert f"changed {derived} → {qualified}" in rendered

    _write(
        project / "SPECIFICATION.md",
        f"---\nprefix: API\n---\n\n{_STATEMENT}\n",
    )
    api = qualify(derived, "API")
    _write(project / "src" / "widget.py", f"# {_MARK} {api}\n")
    _write(project / "tests" / "test_widget.py", f"# {_MARK} {api}\n")
    capsys.readouterr()
    with pytest.raises(SystemExit) as renamed:
        main(["diff", "--format", "json"])
    assert renamed.value.code == 0
    renamed_payload = json.loads(capsys.readouterr().out)
    assert renamed_payload["findings"][0]["id"] == derived
    assert renamed_payload["findings"][0]["new_id"] == api


def test_bare_token_is_malformed_and_is_not_a_reference(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # @req sngjgm
    # @req equod6
    # @req zytt3r
    # @req rq4lnx
    derived = requirement_id(_STATEMENT)
    qualified = qualify(derived, "RQ")
    _write(
        project / "SPECIFICATION.md",
        f"---\nprefix: RQ\n---\n\n{_STATEMENT}\n",
    )
    _write(
        project / "src" / "widget.py",
        "\n".join(
            [
                f"# {_MARK} {derived}",
                f"# {_MARK} API-{derived}",
                f"# {_MARK} rq-{derived}",
                f"# {_MARK} RQ-abc",
                f"# {_MARK} RQ-{derived}-extra",
                f"# {_MARK}",
                f"# {_MARK} RQ-zzzzzz",
                f"# {_MARK} {qualified} noted",
            ]
        )
        + "\n",
    )
    _write(project / "tests" / "test_widget.py", f"# {_MARK} {qualified}\n")
    with pytest.raises(SystemExit) as exited:
        main(["check", "--format", "json"])
    assert exited.value.code == 1
    payload = json.loads(capsys.readouterr().out)
    categories = [item["category"] for item in payload["findings"]]
    assert "missing-source" not in categories
    assert categories.count("malformed-reference") == 6
    unknown = [
        item for item in payload["findings"] if item["category"] == "unknown-reference"
    ]
    assert [item["id"] for item in unknown] == ["RQ-zzzzzz"]
    assert payload["summary"]["with_source"] == 1
    assert payload["summary"]["with_tests"] == 1


def test_prefix_match_is_case_sensitive_and_allows_digits(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # @req rq4lnx
    # @req gpbb2s
    # @req 7lasec
    # @req zohum4
    derived = requirement_id(_STATEMENT)
    _write(
        project / "SPECIFICATION.md",
        f'---\nprefix: "Rq2"\n---\n\n{_STATEMENT}\n',
    )
    qualified = qualify(derived, "Rq2")
    assert qualified == f"Rq2-{derived}"
    _write(project / "src" / "widget.py", f"# {_MARK} {qualified}\n")
    _write(project / "tests" / "test_widget.py", f"# {_MARK} RQ2-{derived}\n")
    with pytest.raises(SystemExit) as exited:
        main(["check", "--format", "json"])
    assert exited.value.code == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["summary"]["with_source"] == 1
    assert payload["summary"]["with_tests"] == 0
    assert payload["summary"]["malformed_reference"] == 1
    missing = next(item for item in payload["findings"] if item["id"] == qualified)
    assert missing["category"] == "missing-test"


def test_qualified_token_keeps_the_marker_and_a_custom_marker() -> None:
    # @req zytt3r
    # @req sngjgm
    # @req rtp45h
    qualified = "RQ-abcdef"
    text = f"prefix {_MARK} {qualified} keep {_MARK} {qualified}\n"
    references, malformed = scan_text(text, role="source", path="src/a.py", prefix="RQ")
    assert [item.requirement_id for item in references] == [qualified, qualified]
    assert malformed == []
    custom, custom_bad = scan_text(
        f"/// req: {qualified} note\n",
        role="source",
        path="src/a.sol",
        marker="req:",
        prefix="RQ",
    )
    assert [item.requirement_id for item in custom] == [qualified]
    assert custom_bad == []
    bare, bare_bad = scan_text(
        f"{_MARK} {qualified}\n{_MARK} abcdef\n",
        role="source",
        path="src/a.py",
    )
    assert [item.requirement_id for item in bare] == ["abcdef"]
    assert len(bare_bad) == 1


def test_invalid_front_matter_exits_2_without_a_report(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # @req mlkbir
    # @req 25sbcn
    # @req j2t4lm
    # @req jkhaml
    # @req cheyhh
    # @req zohum4
    # @req ecojwc
    # @req lszufl
    # @req rhmxro
    cases = [
        ("---\nprefix: [\n---\n", "is not valid YAML."),
        ("---\nprefix: RQ\nprefix: API\n---\n", "key prefix is repeated."),
        ("---\nThe widget MUST be red.\n---\n", "is not a mapping."),
        ("---\n- RQ\n---\n", "is not a mapping."),
        ("---\nid: one\nid: two\nprefix: RQ\n---\n", "key id is repeated."),
        ("---\nprefix: 1\n---\n", "key prefix is not a string."),
        ("---\nprefix: true\n---\n", "key prefix is not a string."),
        ("---\nprefix: NO\n---\n", "key prefix is not a string."),
        ("---\nprefix: [RQ]\n---\n", "key prefix is not a string."),
        ("---\nprefix:\n---\n", "key prefix is not a string."),
        ('---\nprefix: ""\n---\n', "The prefix is empty."),
        ('---\nprefix: "   "\n---\n', "The prefix is empty."),
        ("---\nprefix: RQ-1\n---\n", "start with a letter"),
        ("---\nprefix: 2RQ\n---\n", "start with a letter"),
        ("---\nprefix: R_Q\n---\n", "start with a letter"),
        ('---\nprefix: "R Q"\n---\n', "start with a letter"),
    ]
    for text, expected in cases:
        _write(project / "SPECIFICATION.md", text)
        with pytest.raises(SystemExit) as exited:
            main(["check", "--format", "json"])
        captured = capsys.readouterr()
        assert exited.value.code == 2
        assert captured.out == ""
        assert expected in captured.err


def test_other_front_matter_keys_are_ignored(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # @req dhlowa
    # @req cejgsm
    derived = requirement_id(_STATEMENT)
    qualified = qualify(derived, "RQ")
    _write(
        project / "SPECIFICATION.md",
        "---\nid: doc\ntitle: Widget\nprefix: RQ\n---\n\n" + _STATEMENT + "\n",
    )
    _write(project / "src" / "widget.py", f"# {_MARK} {qualified}\n")
    _write(project / "tests" / "test_widget.py", f"# {_MARK} {qualified}\n")
    with pytest.raises(SystemExit) as prefixed:
        main(["list", "--format", "json"])
    assert prefixed.value.code == 0
    assert json.loads(capsys.readouterr().out)["requirements"][0]["id"] == qualified

    _write(
        project / "SPECIFICATION.md",
        "---\nid: doc\ntitle: Widget\n---\n\n" + _STATEMENT + "\n",
    )
    _write(project / "src" / "widget.py", f"# {_MARK} {derived}\n")
    _write(project / "tests" / "test_widget.py", f"# {_MARK} {derived}\n")
    capsys.readouterr()
    with pytest.raises(SystemExit) as bare:
        main(["check", "--format", "json"])
    assert bare.value.code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["summary"]["with_source"] == 1


def test_omitted_prefix_leaves_bare_identifiers(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # @req cejgsm
    # @req ecojwc
    # @req rtp45h
    # @req 5oszg5
    derived = requirement_id(_STATEMENT)
    _write(project / "SPECIFICATION.md", f"{_STATEMENT}\n")
    _write(project / "src" / "widget.py", f"# {_MARK} {derived}\n")
    _write(project / "tests" / "test_widget.py", f"# {_MARK} {derived}\n")
    with pytest.raises(SystemExit) as bare:
        main(["check", "--format", "json"])
    assert bare.value.code == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True

    _write(
        project / "SPECIFICATION.md",
        f"---\n# comment only\n---\n\n{_STATEMENT}\n",
    )
    capsys.readouterr()
    with pytest.raises(SystemExit) as commented:
        main(["list", "--format", "json"])
    assert commented.value.code == 0
    assert json.loads(capsys.readouterr().out)["requirements"][0]["id"] == derived

    _write(project / "SPECIFICATION.md", f"---\n\n{_STATEMENT}\n")
    capsys.readouterr()
    with pytest.raises(SystemExit) as unclosed:
        main(["list", "--format", "json"])
    assert unclosed.value.code == 0
    assert json.loads(capsys.readouterr().out)["requirements"][0]["id"] == derived

    _write(
        project / "SPECIFICATION.md",
        f'---\nprefix: "  RQ  "\n---\n\n{_STATEMENT}\n',
    )
    _write(project / "src" / "widget.py", f"# {_MARK} {qualify(derived, 'RQ')}\n")
    _write(
        project / "tests" / "test_widget.py",
        f"# {_MARK} {qualify(derived, 'RQ')}\n",
    )
    capsys.readouterr()
    with pytest.raises(SystemExit) as stripped:
        main(["list", "--format", "json"])
    assert stripped.value.code == 0
    assert json.loads(capsys.readouterr().out)["requirements"][0]["id"] == qualify(
        derived, "RQ"
    )


def test_front_matter_is_not_prose_and_keeps_file_lines() -> None:
    # @req pdqrh2
    # @req r3ctr4
    # @req ecojwc
    text = (
        "---\n"
        "prefix: RQ  # The hidden tool MUST stay.\n"
        "---\n"
        "\n"
        "The widget MUST be red.\n"
    )
    loaded = load_front_matter(text, "SPECIFICATION.md")
    assert loaded.error is None
    assert loaded.prefix == "RQ"
    assert "hidden tool" not in loaded.prose
    assert "prefix:" not in loaded.prose
    sentences = extract_sentences(loaded.prose)
    assert [sentence.normalized for sentence in sentences] == [_STATEMENT]
    assert sentences[0].line == 5


def test_deleted_specification_keeps_the_baseline_prefix(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # @req ytt5v5
    # @req rpbbsq
    _git_init(project)
    derived = requirement_id(_STATEMENT)
    qualified = qualify(derived, "RQ")
    _write(
        project / "SPECIFICATION.md",
        f"---\nprefix: RQ\n---\n\n{_STATEMENT}\n",
    )
    _write(project / "src" / "widget.py", f"# {_MARK} {qualified}\n")
    _write(project / "tests" / "test_widget.py", f"# {_MARK} {qualified}\n")
    _commit(project)
    (project / "SPECIFICATION.md").unlink()
    with pytest.raises(SystemExit) as exited:
        main(["diff", "--format", "json"])
    assert exited.value.code == 1
    payload = json.loads(capsys.readouterr().out)
    removed = payload["findings"][0]
    assert removed["category"] == "removed"
    assert removed["id"] == qualified
    assert removed["source_references"][0]["path"] == "src/widget.py"
    assert removed["test_references"][0]["path"] == "tests/test_widget.py"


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
