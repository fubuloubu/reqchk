"""Find `@req` markers in the source tree and the test tree."""

import os
import re
from dataclasses import dataclass
from pathlib import Path

from reqchk.identify import is_identifier

_MARKER = re.compile(r"(?<![\w])@req(?![\w])")
_TOKEN = re.compile(r"[ \t]+([A-Za-z0-9]*)")


@dataclass(frozen=True, slots=True)
class Reference:
    """A well-formed `@req` marker."""

    role: str
    path: str
    line: int
    requirement_id: str


@dataclass(frozen=True, slots=True)
class Malformed:
    """An `@req` marker whose token is missing or not an identifier."""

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


def scan_roots(src: Path, tests: Path, spec_file: Path, cwd: Path | None = None) -> Scan:
    """Scan the source and test roots, skipping the specification file itself."""
    base = cwd or Path.cwd()
    spec_resolved = _resolve(spec_file)
    references: list[Reference] = []
    malformed: list[Malformed] = []
    skipped: list[str] = []
    errors: list[str] = []
    for root, role in ((src, "source"), (tests, "test")):
        part = _scan_root(root, role, spec_resolved, base)
        references.extend(part.references)
        malformed.extend(part.malformed)
        skipped.extend(part.skipped)
        errors.extend(part.errors)
    return Scan(references, malformed, skipped, errors)


def scan_text(text: str, *, role: str, path: str) -> tuple[list[Reference], list[Malformed]]:
    """Return markers in one UTF-8 text."""
    # @req 5b23lt
    # @req zi3jkm
    # @req egzo7y
    # @req evyl2x
    # @req s5nrbx
    # @req ta3s6c
    # @req 5icite
    # @req trdxoe
    # @req asxnv7
    references: list[Reference] = []
    malformed: list[Malformed] = []
    for number, line in enumerate(text.splitlines(), start=1):
        for match in _MARKER.finditer(line):
            token_match = _TOKEN.match(line, match.end())
            token = token_match.group(1) if token_match else ""
            if is_identifier(token):
                references.append(Reference(role, path, number, token))
            else:
                malformed.append(Malformed(role, path, number))
    return references, malformed


def _scan_root(root: Path, role: str, spec_resolved: Path | None, cwd: Path) -> Scan:
    # @req we6rux
    # @req tjaaat
    # @req qbic42
    # @req dbifbf
    # @req d6aror
    # @req q6z5th
    # @req outki6
    # @req 6qx7af
    # @req jpb6ny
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

    for dirpath, dirnames, filenames in os.walk(root, followlinks=False, onerror=on_error):
        directory = Path(dirpath)
        dirnames[:] = sorted(name for name in dirnames if not (directory / name).is_symlink())
        for name in sorted(filenames):
            path = directory / name
            if path.is_symlink() or not path.is_file():
                continue
            if spec_resolved is not None and _resolve(path) == spec_resolved:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                skipped.append(_display(path, cwd))
                continue
            except OSError as exc:
                errors.append(str(exc))
                continue
            found, bad = scan_text(text, role=role, path=_display(path, cwd))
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
