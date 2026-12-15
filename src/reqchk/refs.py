"""Find requirement markers in the source tree and the test tree."""

import os
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from reqchk.identify import is_identifier, is_qualified

DEFAULT_MARKER = "@" + "req"  # @req sdsrnw the built-in marker spelling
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
    # @req gcpwjx this path is .reqchk.toml in the working directory
    config = cwd / _CONFIG_NAME
    chosen = DEFAULT_MARKER
    paths: list[str] = []
    chosen_source = Path("src")  # @req pqmzsy src until the file or --src sets it
    chosen_tests = Path("tests")  # @req cgnzyh tests until the file or --tests sets it
    # @req dy7frr a missing file leaves the defaults assigned above
    if config.exists():
        if config.is_dir():
            # @req u67pwx a directory is an error; the caller exits 2
            return None, f"{_display(config, cwd)} is a directory."
        try:
            text = config.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            # @req btlhds non-UTF-8 is an error; the caller exits 2
            return None, f"{_display(config, cwd)} is not valid UTF-8."
        except OSError as exc:
            return None, str(exc)
        parsed = _parse_toml(text, _display(config, cwd))
        if isinstance(parsed, str):
            return None, parsed
        # @req 2fl75b None means that key was omitted, so the default stands
        if parsed.marker is not None:
            chosen = parsed.marker
        if parsed.ignore is not None:
            paths.extend(_normalize_ignore(Path(item), cwd) for item in parsed.ignore)
        if parsed.source is not None:
            chosen_source = Path(parsed.source)
        if parsed.tests is not None:
            chosen_tests = Path(parsed.tests)
    if marker is not None:
        chosen = marker  # @req vtuix6 --marker replaces the file's marker
    if chosen == "":
        return None, "The marker is empty."  # @req 3obzmw empty marker is an error
    if source is not None:
        chosen_source = source  # @req xzy4ga --src replaces the file's source root
    if tests is not None:
        chosen_tests = tests  # @req euvr7b --tests replaces the file's test root
    # @req jhshf4 each --ignore path is appended after the file's paths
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
    # @req jpb6ny the walk below is limited to the source root and the test root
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
    # @req chjpxd a marker at line start or after a non-word character matches
    # @req zi3jkm the marker is matched in the case it was configured
    pattern = re.compile(rf"(?<![\w]){re.escape(marker)}(?![\w])")
    token_pattern = _TOKEN if prefix is None else _QUALIFIED_TOKEN
    references: list[Reference] = []
    malformed: list[Malformed] = []
    # @req trdxoe the file text is scanned line by line
    # @req asxnv7 the scan does not parse comments, strings, or docstrings
    for number, line in enumerate(text.splitlines(), start=1):
        # @req ta3s6c finditer returns every marker on this line
        for match in pattern.finditer(line):
            # @req qerpmi the token is the word after whitespace following the marker
            # @req egzo7y the regex stops at the id, so a note may follow on the line
            # @req evyl2x only that word is kept; the note is not part of the id
            token_match = token_pattern.match(line, match.end())
            token = token_match.group(1) if token_match else ""
            accepted = (
                is_identifier(token) if prefix is None else is_qualified(token, prefix)
            )
            if accepted:
                references.append(Reference(role, path, number, token))
            else:
                # @req 5icite missing, wrong length, or outside a-z2-7 is malformed
                malformed.append(Malformed(role, path, number))
    return references, malformed


def _parse_toml(text: str, display: str) -> _FileSettings | str:
    """Return file settings, or an error message."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        # @req mtsznv invalid TOML is an error; the caller exits 2
        return f"{display} is not valid TOML. {exc}"
    unknown = next((key for key in data if key not in _KEYS), None)
    if unknown is not None:
        # @req h7n2o2 a key other than marker, ignore, source, or tests fails
        return (
            f"{display} key {unknown} is not a marker, ignore, source, "
            "or tests setting."
        )

    # @req 3y5675 a non-string marker is an error
    # @req 3obzmw an empty marker uses the empty-marker message
    marker, marker_error = _string_key(data, "marker", display, "The marker is empty.")
    if marker_error:
        return marker_error
    # @req eleuif a non-string source root is an error
    # @req hsj2hi an empty source root uses the empty-root message
    source, source_error = _string_key(
        data, "source", display, "The source root is empty."
    )
    if source_error:
        return source_error
    # @req u4gtbd a non-string test root is an error
    # @req olucsl an empty test root uses the empty-root message
    tests, tests_error = _string_key(data, "tests", display, "The test root is empty.")
    if tests_error:
        return tests_error

    ignores: tuple[str, ...] | None = None
    if "ignore" in data:
        value = data["ignore"]
        if not isinstance(value, list) or any(
            not isinstance(item, str) for item in value
        ):
            # @req mb65vm ignore must be an array of strings
            return f"{display} key ignore is not an array of strings."
        paths: list[str] = []
        for item in value:
            # @req 2lkevg each ignore path is stripped of surrounding whitespace
            path = item.strip()
            if path == "":
                return "The ignore path is empty."  # @req v2bh6y empty path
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
        return None, None  # @req 2fl75b an omitted key leaves the setting unset
    value = data[key]
    if not isinstance(value, str):
        return None, f"{display} key {key} is not a string."
    # @req enqp7q a marker string loses surrounding whitespace
    # @req mxuic6 a source string loses surrounding whitespace
    # @req penbgy a tests string loses surrounding whitespace
    text = value.strip()
    if text == "":
        return None, empty_message
    return text, None


def _normalize_ignore(path: Path, cwd: Path) -> str:
    # @req n6qsem a relative ignore path is joined to the working directory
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
    if root.is_symlink():
        return Scan([], [], [], [])  # @req tjaaat a symlink root is not walked
    if not root.exists():
        # @req outki6 a missing source root adds no source references
        # @req 6qx7af a missing test root adds no test references
        return Scan([], [], [], [])
    if not root.is_dir():
        return Scan([], [], [], [f"{_display(root, cwd)} is not a directory."])

    references: list[Reference] = []
    malformed: list[Malformed] = []
    skipped: list[str] = []
    errors: list[str] = []

    def on_error(error: OSError) -> None:
        errors.append(str(error))

    # @req we6rux walk regular files under this root, recursively
    # @req n6qsem a relative root is walked from the process working directory
    for dirpath, dirnames, filenames in os.walk(
        root, followlinks=False, onerror=on_error
    ):
        directory = Path(dirpath)
        # @req tjaaat do not descend into a symlink directory
        dirnames[:] = sorted(
            name for name in dirnames if not (directory / name).is_symlink()
        )
        for name in sorted(filenames):
            path = directory / name
            if path.is_symlink() or not path.is_file():
                continue  # @req tjaaat a symlink file is not read
            if spec_resolved is not None and _resolve(path) == spec_resolved:
                continue  # @req qbic42 the specification file is not searched
            displayed = _display(path, cwd)
            if _is_ignored(displayed, ignore):
                # @req 5gsiiv this path is an ignore path or lies inside one
                # @req sybahi it is not read, so it contributes no references
                # @req tyxoae it is not appended to the skipped-file list
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                # @req dbifbf a non-UTF-8 file is skipped
                # @req d6aror its path is recorded
                # @req q6z5th scan_text is not called, so it adds no references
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
