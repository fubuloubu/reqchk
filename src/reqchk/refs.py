"""Find requirement markers in the source tree and the test tree."""

import os
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from reqchk.identify import is_identifier, is_qualified

DEFAULT_MARKER = "@" + "req"
_TOKEN = re.compile(r"[ \t]+([A-Za-z0-9]*)")
_QUALIFIED_TOKEN = re.compile(r"[ \t]+([A-Za-z0-9-]*)")
_CONFIG_NAME = ".reqchk.toml"
_KEYS = frozenset({"marker", "ignore", "source", "tests"})


@dataclass(frozen=True, slots=True)
class Reference:
    """A well-formed requirement marker."""

    role: str
    path: str
    line: int
    requirement_id: str


@dataclass(frozen=True, slots=True)
class Malformed:
    """A requirement marker whose token is missing or not an identifier."""

    role: str
    path: str
    line: int


@dataclass(frozen=True, slots=True)
class Scan:
    """References found under one or both roots."""

    references: list[Reference]
    malformed: list[Malformed]
    skipped: list[str]
    errors: list[str]


@dataclass(frozen=True, slots=True)
class Settings:
    """The marker, ignore paths, and roots for one run."""

    marker: str
    ignore: tuple[str, ...]
    source: Path
    tests: Path


@dataclass(frozen=True, slots=True)
class _FileSettings:
    """Values present in `.reqchk.toml`. Omitted keys stay `None`."""

    marker: str | None
    ignore: tuple[str, ...] | None
    source: str | None
    tests: str | None


def load_settings(
    cwd: Path,
    *,
    marker: str | None,
    ignore: tuple[Path, ...],
    source: Path | None = None,
    tests: Path | None = None,
) -> tuple[Settings | None, str | None]:
    """Read `.reqchk.toml` and apply command options. Return `(settings, error)`."""
    # @req gcpwjx
    # @req dy7frr
    # @req u67pwx
    # @req btlhds
    # @req sdsrnw
    # @req 2fl75b
    # @req pqmzsy
    # @req cgnzyh
    # @req vtuix6
    # @req jhshf4
    # @req xzy4ga
    # @req euvr7b
    # @req 3obzmw
    config = cwd / _CONFIG_NAME
    chosen = DEFAULT_MARKER
    paths: list[str] = []
    chosen_source = Path("src")
    chosen_tests = Path("tests")
    if config.exists():
        if config.is_dir():
            return None, f"{_display(config, cwd)} is a directory."
        try:
            text = config.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return None, f"{_display(config, cwd)} is not valid UTF-8."
        except OSError as exc:
            return None, str(exc)
        parsed = _parse_toml(text, _display(config, cwd))
        if isinstance(parsed, str):
            return None, parsed
        if parsed.marker is not None:
            chosen = parsed.marker
        if parsed.ignore is not None:
            paths.extend(_normalize_ignore(Path(item), cwd) for item in parsed.ignore)
        if parsed.source is not None:
            chosen_source = Path(parsed.source)
        if parsed.tests is not None:
            chosen_tests = Path(parsed.tests)
    if marker is not None:
        chosen = marker
    if chosen == "":
        return None, "The marker is empty."
    if source is not None:
        chosen_source = source
    if tests is not None:
        chosen_tests = tests
    paths.extend(_normalize_ignore(item, cwd) for item in ignore)
    return Settings(chosen, tuple(paths), chosen_source, chosen_tests), None


def scan_roots(
    src: Path,
    tests: Path,
    spec_file: Path,
    cwd: Path | None = None,
    *,
    marker: str = DEFAULT_MARKER,
    ignore: tuple[str, ...] = (),
    prefix: str | None = None,
) -> Scan:
    """Scan the source and test roots, skipping the specification file itself."""
    base = cwd or Path.cwd()
    spec_resolved = _resolve(spec_file)
    references: list[Reference] = []
    malformed: list[Malformed] = []
    skipped: list[str] = []
    errors: list[str] = []
    for root, role in ((src, "source"), (tests, "test")):
        part = _scan_root(root, role, spec_resolved, base, marker, ignore, prefix)
        references.extend(part.references)
        malformed.extend(part.malformed)
        skipped.extend(part.skipped)
        errors.extend(part.errors)
    return Scan(references, malformed, skipped, errors)


def scan_text(
    text: str,
    *,
    role: str,
    path: str,
    marker: str = DEFAULT_MARKER,
    prefix: str | None = None,
) -> tuple[list[Reference], list[Malformed]]:
    """Return markers in one UTF-8 text."""
    # @req qerpmi
    # @req zi3jkm
    # @req egzo7y
    # @req evyl2x
    # @req chjpxd
    # @req ta3s6c
    # @req 5icite
    # @req trdxoe
    # @req asxnv7
    # @req zytt3r
    # @req sngjgm
    # @req equod6
    # @req rtp45h
    pattern = re.compile(rf"(?<![\w]){re.escape(marker)}(?![\w])")
    token_pattern = _TOKEN if prefix is None else _QUALIFIED_TOKEN
    references: list[Reference] = []
    malformed: list[Malformed] = []
    for number, line in enumerate(text.splitlines(), start=1):
        for match in pattern.finditer(line):
            token_match = token_pattern.match(line, match.end())
            token = token_match.group(1) if token_match else ""
            accepted = (
                is_identifier(token) if prefix is None else is_qualified(token, prefix)
            )
            if accepted:
                references.append(Reference(role, path, number, token))
            else:
                malformed.append(Malformed(role, path, number))
    return references, malformed


def _parse_toml(text: str, display: str) -> _FileSettings | str:
    """Return file settings, or an error message."""
    # @req mtsznv
    # @req h7n2o2
    # @req 2fl75b
    # @req enqp7q
    # @req 3y5675
    # @req 3obzmw
    # @req 2lkevg
    # @req mb65vm
    # @req v2bh6y
    # @req mxuic6
    # @req eleuif
    # @req hsj2hi
    # @req penbgy
    # @req u4gtbd
    # @req olucsl
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        return f"{display} is not valid TOML. {exc}"
    unknown = next((key for key in data if key not in _KEYS), None)
    if unknown is not None:
        return (
            f"{display} key {unknown} is not a marker, ignore, source, "
            "or tests setting."
        )

    marker, marker_error = _string_key(data, "marker", display, "The marker is empty.")
    if marker_error:
        return marker_error
    source, source_error = _string_key(
        data, "source", display, "The source root is empty."
    )
    if source_error:
        return source_error
    tests, tests_error = _string_key(data, "tests", display, "The test root is empty.")
    if tests_error:
        return tests_error

    ignores: tuple[str, ...] | None = None
    if "ignore" in data:
        value = data["ignore"]
        if not isinstance(value, list) or any(
            not isinstance(item, str) for item in value
        ):
            return f"{display} key ignore is not an array of strings."
        paths: list[str] = []
        for item in value:
            path = item.strip()
            if path == "":
                return "The ignore path is empty."
            paths.append(path)
        ignores = tuple(paths)
    return _FileSettings(marker, ignores, source, tests)


def _string_key(
    data: dict[str, object],
    key: str,
    display: str,
    empty_message: str,
) -> tuple[str | None, str | None]:
    """Return `(value, error)`. A missing key is `(None, None)`."""
    if key not in data:
        return None, None
    value = data[key]
    if not isinstance(value, str):
        return None, f"{display} key {key} is not a string."
    text = value.strip()
    if text == "":
        return None, empty_message
    return text, None


def _normalize_ignore(path: Path, cwd: Path) -> str:
    candidate = path if path.is_absolute() else cwd / path
    try:
        relative = candidate.resolve().relative_to(cwd.resolve())
    except (ValueError, OSError):
        text = candidate.as_posix()
    else:
        text = relative.as_posix()
    return text.rstrip("/")


def _is_ignored(relative: str, ignore: tuple[str, ...]) -> bool:
    return any(
        relative == entry or relative.startswith(f"{entry}/") for entry in ignore
    )


def _scan_root(
    root: Path,
    role: str,
    spec_resolved: Path | None,
    cwd: Path,
    marker: str,
    ignore: tuple[str, ...],
    prefix: str | None,
) -> Scan:
    # @req we6rux
    # @req tjaaat
    # @req qbic42
    # @req dbifbf
    # @req d6aror
    # @req q6z5th
    # @req outki6
    # @req 6qx7af
    # @req jpb6ny
    # @req 5gsiiv
    # @req sybahi
    # @req tyxoae
    if root.is_symlink():
        return Scan([], [], [], [])
    if not root.exists():
        return Scan([], [], [], [])
    if not root.is_dir():
        return Scan([], [], [], [f"{_display(root, cwd)} is not a directory."])

    references: list[Reference] = []
    malformed: list[Malformed] = []
    skipped: list[str] = []
    errors: list[str] = []

    def on_error(error: OSError) -> None:
        errors.append(str(error))

    for dirpath, dirnames, filenames in os.walk(
        root, followlinks=False, onerror=on_error
    ):
        directory = Path(dirpath)
        dirnames[:] = sorted(
            name for name in dirnames if not (directory / name).is_symlink()
        )
        for name in sorted(filenames):
            path = directory / name
            if path.is_symlink() or not path.is_file():
                continue
            if spec_resolved is not None and _resolve(path) == spec_resolved:
                continue
            displayed = _display(path, cwd)
            if _is_ignored(displayed, ignore):
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                skipped.append(displayed)
                continue
            except OSError as exc:
                errors.append(str(exc))
                continue
            found, bad = scan_text(
                text, role=role, path=displayed, marker=marker, prefix=prefix
            )
            references.extend(found)
            malformed.extend(bad)
    skipped.sort()
    return Scan(references, malformed, skipped, errors)


def _display(path: Path, cwd: Path) -> str:
    try:
        return path.resolve().relative_to(cwd.resolve()).as_posix()
    except ValueError:
        return Path(os.path.relpath(path.resolve(), cwd.resolve())).as_posix()


def _resolve(path: Path) -> Path | None:
    try:
        return path.resolve()
    except OSError:
        return None
