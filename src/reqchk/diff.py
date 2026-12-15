"""Compare the specification at HEAD with the copy on disk."""

import difflib
import json
import subprocess
import sys
import textwrap
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any, TextIO

from rich.console import Console
from rich.text import Text

from reqchk.catalog import (
    Location,
    _accept_front_matter,
    _display_path,
    _read_specification,
)
from reqchk.extract import extract_sentences
from reqchk.frontmatter import load_front_matter
from reqchk.identify import keyword_spans, qualify, requirement_id
from reqchk.refs import Reference, Scan, load_settings, scan_roots

# A nearby replacement can be a smaller edit. Anywhere else the edit must be tiny.
_NEAR_EDIT = Fraction(75, 100)
_SMALL_EDIT = Fraction(92, 100)
_CATEGORY_STYLE = {
    "changed": "bold cyan",
    "removed": "bold yellow",
    "added": "bold green",
}


@dataclass(frozen=True, slots=True)
class Change:
    """One added, removed, or reworded requirement since HEAD."""

    category: str
    id: str
    source_references: tuple[Location, ...]
    test_references: tuple[Location, ...]
    new_id: str = ""
    statement: str = ""


@dataclass(frozen=True, slots=True)
class DiffReport:
    """A diff between HEAD and the working copy."""

    command: str
    ok: bool
    changed: int
    added: int
    removed: int
    skipped_files: int
    skipped_file_paths: tuple[str, ...]
    findings: tuple[Change, ...]


@dataclass(frozen=True, slots=True)
class _Requirement:
    id: str
    statement: str
    line: int


def execute_diff(
    *,
    spec: Path,
    src: Path | None = None,
    tests: Path | None = None,
    output_format: str,
    marker: str | None = None,
    ignore: tuple[Path, ...] = (),
    console: Console | None = None,
    error_console: Console | None = None,
    stdout: TextIO | None = None,
) -> int:
    """Read HEAD and the working tree, render the diff, and return the exit status."""
    # @req 2jggxm
    # @req shltfk
    # @req yzulps
    # @req wvidty
    # @req rscgxv
    # @req bib6m6
    # @req chg6gn
    # @req qhudgk
    # @req ki3c4x
    # @req rhmxro
    # @req 26uqkb
    # @req byys3e
    # @req w6lnof
    # @req nvxoip
    # @req xwhbaq
    # @req 3rudtb
    # @req wjt2qm
    output = console or Console(highlight=False)
    error = error_console or Console(stderr=True, highlight=False)
    sink = stdout or sys.stdout
    if spec.exists() and spec.is_dir():
        error.print(f"{spec} is a directory.", highlight=False, soft_wrap=True)
        return 2
    baseline, failure = _read_baseline(spec, Path.cwd())
    if failure is not None:
        error.print(failure, highlight=False, soft_wrap=True)
        return 2
    if spec.exists():
        loaded = _read_specification(spec, error)
        if loaded is None:
            return 2
        working, label = loaded
    elif baseline is None:
        error.print(f"{spec} does not exist.", highlight=False, soft_wrap=True)
        return 2
    else:
        working = ""
        label = _display_path(spec)
    working_front = _accept_front_matter(working, label, error)
    if working_front is None:
        return 2
    # @req shw3rs
    scan_prefix = working_front.prefix
    if baseline is not None:
        baseline_front = _accept_front_matter(baseline, label, error)
        if baseline_front is None:
            return 2
        if not spec.exists():
            # @req ytt5v5
            scan_prefix = baseline_front.prefix
    settings, settings_error = load_settings(
        Path.cwd(),
        marker=marker,
        ignore=ignore,
        source=src,
        tests=tests,
    )
    if settings_error or settings is None:
        error.print(settings_error, highlight=False, soft_wrap=True)
        return 2
    scan = scan_roots(
        settings.source,
        settings.tests,
        spec,
        marker=settings.marker,
        ignore=settings.ignore,
        prefix=scan_prefix,
    )
    if scan.errors:
        for message in scan.errors:
            error.print(message, highlight=False, soft_wrap=True)
        return 2
    code, report = build_diff(baseline or "", working, scan)
    if output_format == "json":
        json.dump(report_dict(report), sink, indent=2, ensure_ascii=False)
        sink.write("\n")
    else:
        render_text(report, output)
    return code


def build_diff(baseline: str, working: str, scan: Scan) -> tuple[int, DiffReport]:
    """Return `(code, report)` for one baseline and one working copy."""
    # @req vhek3i
    # @req 6e6khj
    # @req atibvv
    # @req 6ls53t
    # @req zgo2p7
    # @req mdceft
    # @req vdikmi
    # @req erjews
    # @req csxgf4
    # @req sy7dc7
    # @req oce4xi
    # @req 3tudhy
    # @req chsqbe
    # @req ff4gvi
    # @req 6kaukn
    # @req zwhxb2
    # @req f2ahqd
    # @req ofikzm
    # @req gwmacj
    # @req lkscpy
    # @req 6henpg
    base = _requirements(baseline)
    work = _requirements(working)
    base_ids = {item.id for item in base}
    work_ids = {item.id for item in work}
    removed = [item for item in base if item.id not in work_ids]
    added = [item for item in work if item.id not in base_ids]
    paired = _pairs(removed, added, _replaced_spans(baseline, working))
    paired_old = {old.id for old, _new in paired}
    paired_new = {new.id for _old, new in paired}
    by_id: dict[str, list[Reference]] = {}
    for reference in scan.references:
        by_id.setdefault(reference.requirement_id, []).append(reference)
    findings: list[Change] = []
    for old, new in paired:
        findings.append(
            _change(
                "changed",
                old.id,
                [*by_id.get(old.id, []), *by_id.get(new.id, [])],
                new_id=new.id,
                statement=new.statement,
            )
        )
    for item in removed:
        if item.id not in paired_old:
            findings.append(_change("removed", item.id, by_id.get(item.id, [])))
    for item in added:
        if item.id not in paired_new:
            findings.append(
                _change(
                    "added", item.id, by_id.get(item.id, []), statement=item.statement
                )
            )
    code = _exit_code(findings)
    report = DiffReport(
        command="diff",
        ok=code == 0,
        changed=sum(1 for item in findings if item.category == "changed"),
        added=sum(1 for item in findings if item.category == "added"),
        removed=sum(1 for item in findings if item.category == "removed"),
        skipped_files=len(scan.skipped),
        skipped_file_paths=tuple(scan.skipped),
        findings=tuple(findings),
    )
    return code, report


def _exit_code(findings: list[Change]) -> int:
    """Return 1 when a finding is not covered, and 0 when every finding is covered."""
    # @req f3xz7t
    # @req js6qxl
    return 1 if any(not _is_covered(item) for item in findings) else 0


def _is_covered(change: Change) -> bool:
    """Return whether one finding's links are ready to commit."""
    # @req plvc6q
    # @req t6edtz
    # @req dyucyk
    if change.category == "changed":
        fresh_source = any(item.stale is False for item in change.source_references)
        fresh_test = any(item.stale is False for item in change.test_references)
        stale = any(
            item.stale for item in (*change.source_references, *change.test_references)
        )
        return fresh_source and fresh_test and not stale
    if change.category == "added":
        return bool(change.source_references) and bool(change.test_references)
    return not change.source_references and not change.test_references


def report_dict(report: DiffReport) -> dict[str, Any]:
    """Return the JSON object for a diff report."""
    # @req lkscpy
    # @req zwhxb2
    # @req 6kaukn
    # @req vdikmi
    # @req b5kpix
    # @req csxgf4
    # @req gwmacj
    # @req 424ule
    return {
        "command": report.command,
        "ok": report.ok,
        "summary": {
            "changed": report.changed,
            "added": report.added,
            "removed": report.removed,
            "skipped_files": report.skipped_files,
        },
        "skipped_file_paths": list(report.skipped_file_paths),
        "findings": [_change_dict(item) for item in report.findings],
    }


def render_text(report: DiffReport, console: Console | None = None) -> None:
    """Print one block per change, then the summary."""
    # @req 6fivor
    # @req wfz46f
    # @req ubt2aa
    # @req yc2se7
    # @req mzp5ij
    # @req bh4632
    # @req nofiot
    output = console or Console(highlight=False)
    for index, finding in enumerate(report.findings):
        if index:
            output.print()
        output.print(
            _finding_text(finding, output.size.width),
            highlight=False,
            overflow="ignore",
        )
    if report.findings:
        output.print()
    output.print(_summary_line(report), highlight=False, overflow="ignore")


def _read_baseline(spec: Path, cwd: Path) -> tuple[str | None, str | None]:
    """Return `(blob text, error)`. Absent from HEAD is `(None, None)`."""
    # @req shltfk
    # @req 26uqkb
    # @req byys3e
    # @req xwhbaq
    # @req 3rudtb
    # @req wjt2qm
    inside = _git(cwd, "rev-parse", "--is-inside-work-tree")
    if inside.returncode != 0 or inside.stdout.strip() != b"true":
        return None, "The current directory is not inside a git working tree."
    head = _git(cwd, "rev-parse", "--verify", "--quiet", "HEAD")
    if head.returncode != 0:
        return None, "HEAD does not exist."
    top = _git(cwd, "rev-parse", "--show-toplevel")
    if top.returncode != 0:
        return None, _git_error(top)
    try:
        relative = spec.resolve().relative_to(
            Path(top.stdout.decode().strip()).resolve()
        )
    except ValueError:
        return None, f"{spec} is outside the git working tree."
    git_path = relative.as_posix()
    kind = _git(cwd, "cat-file", "-t", f"HEAD:{git_path}")
    if kind.returncode != 0:
        return None, None
    if kind.stdout.strip() != b"blob":
        return None, f"{spec} at HEAD is not a file."
    blob = _git(cwd, "cat-file", "blob", f"HEAD:{git_path}")
    if blob.returncode != 0:
        return None, _git_error(blob)
    try:
        return blob.stdout.decode("utf-8"), None
    except UnicodeDecodeError:
        return None, f"{spec} at HEAD is not valid UTF-8."


def _requirements(text: str) -> list[_Requirement]:
    # @req rpbbsq
    # @req pfmxf3
    # @req 7lasec
    # @req u24rbv
    # @req aoqdqw
    # @req gpbb2s
    front = load_front_matter(text, "SPECIFICATION.md")
    if front.error is not None:
        raise ValueError(front.error)
    ordered: list[_Requirement] = []
    seen: set[str] = set()
    for sentence in extract_sentences(front.prose):
        identifier = qualify(requirement_id(sentence.normalized), front.prefix)
        if identifier in seen:
            continue
        seen.add(identifier)
        ordered.append(_Requirement(identifier, sentence.normalized, sentence.line))
    return ordered


def _replaced_spans(baseline: str, working: str) -> tuple[tuple[range, range], ...]:
    """Return the 1-based line spans where a run of lines was replaced."""
    # @req ih47fx
    # @req 7fqdyh
    # @req ey224e
    matcher = difflib.SequenceMatcher(
        lambda line: not line.strip(),
        baseline.splitlines(),
        working.splitlines(),
        autojunk=False,
    )
    spans: list[tuple[range, range]] = []
    for tag, old_start, old_end, new_start, new_end in matcher.get_opcodes():
        if tag != "replace":
            continue
        spans.append(
            (range(old_start + 1, old_end + 1), range(new_start + 1, new_end + 1))
        )
    return tuple(spans)


def _near(
    old: _Requirement, new: _Requirement, spans: tuple[tuple[range, range], ...]
) -> bool:
    return any(
        old.line in old_span and new.line in new_span for old_span, new_span in spans
    )


def _pairs(
    removed: list[_Requirement],
    added: list[_Requirement],
    spans: tuple[tuple[range, range], ...],
) -> list[tuple[_Requirement, _Requirement]]:
    """Pair a small rewording once, highest similarity first."""
    # @req dmxk2y
    # @req 54waew
    # @req nnfyh3
    # @req qbqq4f
    # @req c4cqfm
    # @req kfqryv
    # @req ldkmu5
    # @req 2bca2f
    candidates: list[tuple[Fraction, int, int]] = []
    for old_index, old in enumerate(removed):
        for new_index, new in enumerate(added):
            score = _similarity(old.statement, new.statement)
            nearby = _near(old, new, spans)
            if score < _NEAR_EDIT or (score < _SMALL_EDIT and not nearby):
                continue
            candidates.append((score, old_index, new_index))
    candidates.sort(key=lambda item: (-item[0], item[1], item[2]))
    used_old: set[int] = set()
    used_new: set[int] = set()
    chosen: list[tuple[int, int]] = []
    for _score, old_index, new_index in candidates:
        if old_index in used_old or new_index in used_new:
            continue
        used_old.add(old_index)
        used_new.add(new_index)
        chosen.append((old_index, new_index))
    chosen.sort()
    return [(removed[old_index], added[new_index]) for old_index, new_index in chosen]


def _similarity(left: str, right: str) -> Fraction:
    """Return twice the common subsequence divided by the combined lengths."""
    # @req 54waew
    total = len(left) + len(right)
    if total == 0:
        return Fraction(0)
    return Fraction(2 * _lcs_length(left, right), total)


def _lcs_length(left: str, right: str) -> int:
    if len(left) < len(right):
        left, right = right, left
    previous = [0] * (len(right) + 1)
    for char in left:
        current = [0]
        for index, other in enumerate(right, start=1):
            if char == other:
                current.append(previous[index - 1] + 1)
            else:
                current.append(max(previous[index], current[-1]))
        previous = current
    return previous[-1]


def _change(
    category: str,
    identifier: str,
    references: list[Reference],
    *,
    new_id: str = "",
    statement: str = "",
) -> Change:
    # @req cxkc7o
    # @req oxxglo
    def locations(role: str) -> tuple[Location, ...]:
        found: list[Location] = []
        for item in references:
            if item.role != role:
                continue
            stale = item.requirement_id == identifier if category == "changed" else None
            found.append(Location(role, item.path, item.line, stale))
        return tuple(sorted(found, key=lambda item: (item.path, item.line)))

    return Change(
        category,
        identifier,
        locations("source"),
        locations("test"),
        new_id,
        statement,
    )


def _change_dict(change: Change) -> dict[str, Any]:
    # @req vdikmi
    # @req b5kpix
    # @req gjvycp
    # @req lezh7d
    # @req ihkclv
    payload: dict[str, Any] = {"category": change.category, "id": change.id}
    if change.category == "changed":
        payload["new_id"] = change.new_id
        payload["statement"] = change.statement
    elif change.category == "added":
        # @req ksrqva
        payload["statement"] = change.statement
    payload["source_references"] = [
        _location_dict(item) for item in change.source_references
    ]
    payload["test_references"] = [
        _location_dict(item) for item in change.test_references
    ]
    return payload


def _location_dict(location: Location) -> dict[str, Any]:
    # @req r5o6gr
    # @req nrafi7
    # @req p7mhfe
    payload: dict[str, Any] = {
        "role": location.role,
        "path": location.path,
        "line": location.line,
    }
    if location.stale is not None:
        payload["stale"] = location.stale
    return payload


def _finding_text(change: Change, width: int) -> Text:
    # @req wfz46f
    # @req ubt2aa
    # @req yc2se7
    # @req bf4pgb
    # @req epsgvd
    # @req mzp5ij
    header = Text()
    header.append(change.category, style=_CATEGORY_STYLE[change.category])
    header.append(" ")
    header.append(change.id, style="bold")
    if change.category == "changed":
        header.append(" → ", style="cyan")
        header.append(change.new_id, style="bold")
    block = _fit(header, width, prefix="", prefix_first=False)
    if change.statement and change.category in {"changed", "added"}:
        block.append("\n")
        block.append_text(
            _fit(
                _statement_text(change.statement), width, prefix="  ", prefix_first=True
            )
        )
    for location in (*change.source_references, *change.test_references):
        line = Text()
        if location.stale:
            line.append("stale", style="bold yellow")
            line.append(" ")
        line.append(location.role, style="dim")
        line.append(" ")
        line.append(f"{location.path}:{location.line}", style="cyan")
        block.append("\n")
        block.append_text(_fit(line, width, prefix="  ", prefix_first=True))
    return block


def _statement_text(statement: str) -> Text:
    text = Text(statement)
    for start, end in keyword_spans(statement):
        text.stylize("bold", start, end)
    return text


def _summary_line(report: DiffReport) -> Text:
    """Return the summary line.

    Styles mark the outcome and leave the words unchanged.
    """
    # @req nofiot
    # @req bh4632
    line = Text()
    line.append("diff  ok=")
    line.append(
        "true" if report.ok else "false",
        style="bold green" if report.ok else "bold red",
    )
    line.append("  changed=")
    line.append(str(report.changed), style="bold cyan" if report.changed else None)
    line.append("  added=")
    line.append(str(report.added), style="bold green" if report.added else None)
    line.append("  removed=")
    line.append(str(report.removed), style="bold yellow" if report.removed else None)
    line.append(f"  skipped_files={report.skipped_files}")
    return line


def _fit(content: Text, width: int, *, prefix: str, prefix_first: bool) -> Text:
    """Wrap one line. A prefix claims space, and later lines keep that indent."""
    spans = [(span.start, span.end, span.style) for span in content.spans]
    first_budget = max(width - (len(prefix) if prefix_first else 0), 1)
    later_budget = max(width - len(prefix), 1)
    chunks: list[str] = []
    remaining = content.plain
    budget = first_budget
    while remaining:
        if len(remaining) <= budget:
            chunks.append(remaining)
            break
        wrapped = textwrap.wrap(
            remaining,
            width=budget,
            break_long_words=True,
            break_on_hyphens=False,
        )
        if not wrapped:
            chunks.append(remaining[:budget])
            remaining = remaining[budget:]
        else:
            chunks.append(wrapped[0])
            remaining = remaining[len(wrapped[0]) :].lstrip()
        budget = later_budget
    if not chunks:
        chunks = [""]
    result = Text()
    cursor = 0
    for index, chunk in enumerate(chunks):
        if index:
            result.append("\n")
        if prefix and (index or prefix_first):
            result.append(prefix)
        at = content.plain.find(chunk, cursor)
        if at < 0:
            at = cursor
        cursor = at + len(chunk)
        start = len(result)
        result.append(chunk)
        for span_start, span_end, style in spans:
            local_start = max(span_start, at) - at
            local_end = min(span_end, at + len(chunk)) - at
            if local_start < local_end:
                result.stylize(style, start + local_start, start + local_end)
    return result


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        check=False,
        capture_output=True,
    )


def _git_error(proc: subprocess.CompletedProcess[bytes]) -> str:
    text = proc.stderr.decode("utf-8", errors="replace").strip()
    return text or "Git could not read the baseline."
