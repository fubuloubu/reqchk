"""Sample projects whose comments and docstrings carry requirement markers.

Try one from its own directory so this repository's `.reqchk.toml` does not ignore it:

    cd tests/integration/comment_forms && req check
    cd tests/integration/natspec && req check
"""

import json
from pathlib import Path

import pytest

from reqchk.extract import extract_sentences, strip_markup
from reqchk.identify import normalize, requirement_id
from reqchk.main import main
from reqchk.refs import load_settings, scan_roots

ROOT = Path(__file__).resolve().parents[2]
FORMS = ROOT / "tests" / "integration" / "comment_forms"
NATSPEC = ROOT / "tests" / "integration" / "natspec"
_DEFAULT = "@" + "req"


def test_comment_and_docstring_forms_are_text_references(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(FORMS)
    code, payload, error = _check(capsys)
    assert error == ""
    assert code == 0
    assert payload["ok"] is True
    assert payload["findings"] == []
    identifiers = _identifiers(FORMS / "SPECIFICATION.md")
    assert payload["summary"]["requirements"] == len(identifiers)
    assert payload["summary"]["with_source"] == len(identifiers)
    assert payload["summary"]["with_tests"] == len(identifiers)
    # @req trdxoe the markers were found by searching file text
    # @req asxnv7 that search did not depend on the language of each file
    _assert_markers_sit_on_their_lines(FORMS, identifiers, _DEFAULT)
    _assert_block_opens_before_the_marker(FORMS / "src" / "block.js", "/*", _DEFAULT)
    _assert_block_opens_before_the_marker(FORMS / "src" / "page.html", "<!--", _DEFAULT)
    _assert_block_opens_before_the_marker(
        FORMS / "src" / "widget.lua", "--[[", _DEFAULT
    )
    _assert_block_opens_before_the_marker(FORMS / "src" / "Widget.hs", "{-", _DEFAULT)
    module = _identifier(
        "A Python module docstring MUST carry a requirement reference."
    )
    function = _identifier(
        "A Python function docstring that uses single quotes "
        "MUST carry a requirement reference."
    )
    docstrings = (FORMS / "src" / "docstrings.py").read_text(encoding="utf-8")
    assert docstrings.splitlines()[0].startswith('"""')
    assert f"{_DEFAULT} {module}" in docstrings
    assert "'''" in docstrings and f"{_DEFAULT} {function}" in docstrings


def test_natspec_project_uses_its_configured_marker(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(NATSPEC)
    code, payload, error = _check(capsys)
    assert error == ""
    assert code == 0
    assert payload["ok"] is True
    assert payload["findings"] == []
    settings, failure = load_settings(NATSPEC, marker=None, ignore=())
    assert failure is None and settings is not None
    # @req sdsrnw this project configures req: instead of the built-in marker
    # @req vtuix6 its file sets req:, which this run did not override
    assert settings.marker == "req:"
    # @req asxnv7 NatSpec comments are scanned as text, not as Solidity
    _assert_markers_sit_on_their_lines(
        NATSPEC, _identifiers(NATSPEC / "SPECIFICATION.md"), settings.marker
    )
    solidity = (NATSPEC / "src" / "Token.sol").read_text(encoding="utf-8")
    assert "@notice" in solidity
    assert settings.marker in solidity
    assert _DEFAULT + " " not in solidity

    overridden, overridden_payload, overridden_error = _check(
        capsys, "--marker", _DEFAULT
    )
    assert overridden_error == ""
    assert overridden == 1
    assert overridden_payload["ok"] is False
    assert overridden_payload["summary"]["with_source"] == 0
    assert overridden_payload["summary"]["with_tests"] == 0
    assert overridden_payload["summary"]["unknown_reference"] == 0
    assert {item["category"] for item in overridden_payload["findings"]} == {
        "missing-source",
        "missing-test",
    }


def test_repository_check_ignores_the_sample_projects(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(ROOT)
    code, payload, _error = _check(capsys)
    assert code == 0
    assert payload["ok"] is True
    paths = [
        location["path"]
        for item in payload["findings"]
        for location in item["locations"]
    ]
    # @req gcpwjx .reqchk.toml in this directory was read
    # @req 5gsiiv the sample projects are ignore paths
    # @req sybahi their markers do not show up as references
    assert not any(path.startswith("tests/integration/comment_forms") for path in paths)
    assert not any(path.startswith("tests/integration/natspec") for path in paths)


def _check(capsys: pytest.CaptureFixture[str], *extra: str) -> tuple[int, dict, str]:
    with pytest.raises(SystemExit) as exited:
        main(["check", "--format", "json", *extra])
    captured = capsys.readouterr()
    code = exited.value.code
    assert code in {0, 1}
    return code, json.loads(captured.out), captured.err


def _identifiers(spec: Path) -> list[str]:
    return [
        requirement_id(sentence.normalized)
        for sentence in extract_sentences(spec.read_text(encoding="utf-8"))
    ]


def _identifier(sentence: str) -> str:
    return requirement_id(normalize(strip_markup(sentence)))


def _assert_markers_sit_on_their_lines(
    root: Path, identifiers: list[str], marker: str
) -> None:
    scan = scan_roots(
        root / "src", root / "tests", root / "SPECIFICATION.md", marker=marker
    )
    assert scan.errors == []
    assert scan.malformed == []
    assert {item.requirement_id for item in scan.references} == set(identifiers)
    for item in scan.references:
        line = (
            (root / item.path).read_text(encoding="utf-8").splitlines()[item.line - 1]
        )
        assert marker in line
        assert item.requirement_id in line


def _assert_block_opens_before_the_marker(path: Path, opener: str, marker: str) -> None:
    lines = path.read_text(encoding="utf-8").splitlines()
    marker_at = next(index for index, line in enumerate(lines) if marker in line)
    opener_at = next(index for index, line in enumerate(lines) if opener in line)
    assert opener_at < marker_at
