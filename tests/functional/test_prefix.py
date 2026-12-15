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
    # @req 7lasec the id is RQ- plus the hash
    # @req u24rbv that qualified string is the live id
    # @req aoqdqw list JSON shows it
    # @req gpbb2s the hash suffix is still the derived identifier
    assert payload["requirements"][0]["id"] == qualified
    assert payload["requirements"][0]["id"].endswith(derived)
    assert payload["requirements"][0]["id"] != derived

    capsys.readouterr()
    with pytest.raises(SystemExit) as text:
        main(["list"])
    assert text.value.code == 0
    # @req aoqdqw the text list prints the qualified id
    # @req zytt3r the source line cited RQ-hash, so the requirement is addressed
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
    # @req rpbbsq id is the unprefixed identifier from HEAD
    # @req pfmxf3 new_id is RQ-hash from the file on disk
    # @req aoqdqw both forms appear in the JSON finding
    # @req 7lasec new_id is the prefix joined to the same hash
    # @req u24rbv new_id is the live working-copy identifier
    assert changed["id"] == derived
    assert changed["new_id"] == qualified
    # @req shw3rs the new RQ-hash citation is fresh, so the working-copy prefix was used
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
    # @req equod6 the bare hash is not counted as a source reference
    assert "missing-source" not in categories
    # @req sngjgm the bare hash, the wrong prefixes, and the broken tokens are malformed
    # @req rq4lnx rq-hash is a different case from RQ, so it is malformed
    # @req zytt3r only the RQ-hash line with a note counted as a reference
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
    derived = requirement_id(_STATEMENT)
    _write(
        project / "SPECIFICATION.md",
        f'---\nprefix: "Rq2"\n---\n\n{_STATEMENT}\n',
    )
    qualified = qualify(derived, "Rq2")
    # @req 7lasec the id is Rq2- plus the hash
    # @req gpbb2s the hash suffix is unchanged
    assert qualified == f"Rq2-{derived}"
    _write(project / "src" / "widget.py", f"# {_MARK} {qualified}\n")
    _write(project / "tests" / "test_widget.py", f"# {_MARK} RQ2-{derived}\n")
    with pytest.raises(SystemExit) as exited:
        main(["check", "--format", "json"])
    assert exited.value.code == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["summary"]["with_source"] == 1
    # @req rq4lnx RQ2-hash does not match the Rq2 prefix
    assert payload["summary"]["with_tests"] == 0
    assert payload["summary"]["malformed_reference"] == 1
    missing = next(item for item in payload["findings"] if item["id"] == qualified)
    assert missing["category"] == "missing-test"


def test_qualified_token_keeps_the_marker_and_a_custom_marker() -> None:
    qualified = "RQ-abcdef"
    text = f"prefix {_MARK} {qualified} keep {_MARK} {qualified}\n"
    references, malformed = scan_text(text, role="source", path="src/a.py", prefix="RQ")
    # @req zytt3r both RQ-abcdef tokens are references, and the note is ignored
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
    # @req rtp45h with no prefix, the bare hash is the reference and RQ-abcdef is not
    # @req sngjgm that is the no-prefix rule; the qualified form is not required here
    assert [item.requirement_id for item in bare] == ["abcdef"]
    assert len(bare_bad) == 1


def test_invalid_front_matter_exits_2_without_a_report(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cases = [
        ("---\nprefix: [\n---\n", "is not valid YAML."),  # @req mlkbir
        # @req 25sbcn a repeated prefix key is rejected
        ("---\nprefix: RQ\nprefix: API\n---\n", "key prefix is repeated."),
        ("---\nThe widget MUST be red.\n---\n", "is not a mapping."),  # @req j2t4lm
        ("---\n- RQ\n---\n", "is not a mapping."),  # @req j2t4lm
        # @req 25sbcn a repeated id key is rejected too
        ("---\nid: one\nid: two\nprefix: RQ\n---\n", "key id is repeated."),
        ("---\nprefix: 1\n---\n", "key prefix is not a string."),  # @req jkhaml
        ("---\nprefix: true\n---\n", "key prefix is not a string."),  # @req jkhaml
        ("---\nprefix: NO\n---\n", "key prefix is not a string."),  # @req jkhaml
        ("---\nprefix: [RQ]\n---\n", "key prefix is not a string."),  # @req jkhaml
        ("---\nprefix:\n---\n", "key prefix is not a string."),  # @req jkhaml
        ('---\nprefix: ""\n---\n', "The prefix is empty."),  # @req cheyhh
        ('---\nprefix: "   "\n---\n', "The prefix is empty."),  # @req cheyhh
        ("---\nprefix: RQ-1\n---\n", "start with a letter"),  # @req zohum4
        ("---\nprefix: 2RQ\n---\n", "start with a letter"),  # @req zohum4
        ("---\nprefix: R_Q\n---\n", "start with a letter"),  # @req zohum4
        ('---\nprefix: "R Q"\n---\n', "start with a letter"),  # @req zohum4
    ]
    for text, expected in cases:
        _write(project / "SPECIFICATION.md", text)
        with pytest.raises(SystemExit) as exited:
            main(["check", "--format", "json"])
        captured = capsys.readouterr()
        # @req ecojwc the --- fences were read as front matter, then rejected
        assert exited.value.code == 2
        assert captured.out == ""
        assert expected in captured.err


def test_other_front_matter_keys_are_ignored(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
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
    # @req dhlowa id and title are ignored and the id is still RQ-hash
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
    derived = requirement_id(_STATEMENT)
    _write(project / "SPECIFICATION.md", f"{_STATEMENT}\n")
    _write(project / "src" / "widget.py", f"# {_MARK} {derived}\n")
    _write(project / "tests" / "test_widget.py", f"# {_MARK} {derived}\n")
    with pytest.raises(SystemExit) as bare:
        main(["check", "--format", "json"])
    assert bare.value.code == 0
    # @req cejgsm a file with no front matter keeps the bare identifier
    # @req rtp45h the bare hash is still a valid reference
    assert json.loads(capsys.readouterr().out)["ok"] is True

    _write(
        project / "SPECIFICATION.md",
        f"---\n# comment only\n---\n\n{_STATEMENT}\n",
    )
    capsys.readouterr()
    with pytest.raises(SystemExit) as commented:
        main(["list", "--format", "json"])
    assert commented.value.code == 0
    # @req ecojwc a comment-only body between fences is front matter and adds no prefix
    assert json.loads(capsys.readouterr().out)["requirements"][0]["id"] == derived

    _write(project / "SPECIFICATION.md", f"---\n\n{_STATEMENT}\n")
    capsys.readouterr()
    with pytest.raises(SystemExit) as unclosed:
        main(["list", "--format", "json"])
    # @req ecojwc one --- with no closing fence is ordinary text, and the id stays bare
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
    # @req 5oszg5 the spaces around RQ are stripped before it is joined
    assert json.loads(capsys.readouterr().out)["requirements"][0]["id"] == qualify(
        derived, "RQ"
    )


def test_front_matter_is_not_prose_and_keeps_file_lines() -> None:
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
    # @req ecojwc the two --- lines were taken as front matter
    # @req pdqrh2 the hidden MUST sentence is blanked out of the prose
    assert "hidden tool" not in loaded.prose
    assert "prefix:" not in loaded.prose
    sentences = extract_sentences(loaded.prose)
    assert [sentence.normalized for sentence in sentences] == [_STATEMENT]
    # @req r3ctr4 the statement stays on file line 5, not line 1 of the prose
    assert sentences[0].line == 5


def test_deleted_specification_keeps_the_baseline_prefix(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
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
    # @req rpbbsq the removed id is still RQ-hash from the HEAD blob
    # @req ytt5v5 leftover RQ-hash citations used the HEAD prefix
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
