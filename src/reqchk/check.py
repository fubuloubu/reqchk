"""Compare the working copy with source and test references."""

import json
import sys
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TextIO

from rich.console import Console
from rich.text import Text

from reqchk.catalog import (
    COLLISION_ACTION,
    Finding,
    Location,
    Requirement,
    _accept_front_matter,
    _drafts,
    _read_specification,
    _section_matches,
)
from reqchk.extract import Sentence, extract_sentences
from reqchk.identify import KEYWORDS, keyword_spans
from reqchk.refs import Reference, Scan, load_settings, scan_roots

_MISSING_SOURCE = (  # @req oo34ji missing-source action
    "Add a source reference for this requirement, or implement it first."
)
# @req ufmhyk missing-test action
_MISSING_TEST = "Add a test reference for this requirement."
_UNKNOWN = (  # @req ob2orf unknown-reference action
    "Remove this reference or correct the identifier, "
    "because it is not a live requirement."
)
# @req b74z3k malformed-reference action
_MALFORMED = "Fix this reference so it contains a valid identifier."
_DUPLICATE = (  # @req uypdo6 duplicate-statement action
    "Make each copy of this statement more specific, or remove the extra copy."
)
_CATEGORY_ORDER = {
    "missing-source": 0,
    "missing-test": 1,
    "unknown-reference": 2,
    "malformed-reference": 3,
    "collision": 4,
    "duplicate-statement": 5,
}
_BLOCKING = frozenset(
    {
        # @req kqpizm every check category makes req check fail, this one included
        "missing-source",
        "missing-test",
        "unknown-reference",
        "malformed-reference",
        "collision",
        "duplicate-statement",  # @req 4whcmc a repeated statement now fails the run
    }
)


@dataclass(frozen=True, slots=True)
class CheckReport:
    """The report `req check` prints."""

    command: str
    ok: bool
    requirements_count: int
    with_source: int
    with_tests: int
    skipped_files: int
    skipped_file_paths: tuple[str, ...]
    findings: tuple[Finding, ...]


def execute_check(
    *,
    spec: Path,
    src: Path | None = None,
    tests: Path | None = None,
    output_format: str,
    identifier: str | None,
    section: str | None = None,
    keyword: str | None = None,
    marker: str | None = None,
    ignore: tuple[Path, ...] = (),
    console: Console | None = None,
    error_console: Console | None = None,
    stdout: TextIO | None = None,
) -> int:
    """Read the working tree, render the check report, and return the exit status."""
    # @req rhmxro check only reads the spec and the trees, then prints a report
    output = console or Console(highlight=False)
    error = error_console or Console(stderr=True, highlight=False)
    sink = stdout or sys.stdout
    loaded = _read_specification(spec, error)
    if loaded is None:
        # @req lszufl a missing, directory, or unreadable spec exits 2
        # @req upw474 this return happens before any report is written
        return 2
    text, spec_path = loaded
    front = _accept_front_matter(text, spec_path, error)
    if front is None:
        return 2
    settings, failure = load_settings(
        Path.cwd(),
        marker=marker,
        ignore=ignore,
        source=src,
        tests=tests,
    )
    if failure or settings is None:
        error.print(failure, highlight=False)
        return 2
    scan = scan_roots(
        settings.source,
        settings.tests,
        spec,
        marker=settings.marker,
        ignore=settings.ignore,
        prefix=front.prefix,
    )
    if scan.errors:
        for message in scan.errors:
            error.print(message, highlight=False)
        return 2
    # @req ftrjgo the working-copy sentences are compared with the on-disk scan
    code, report, message = build_check_report(
        extract_sentences(front.prose),
        spec_path,
        scan,
        identifier=identifier,
        section=section,
        keyword=keyword,
        prefix=front.prefix,
    )
    if message:
        error.print(message, highlight=False)  # @req snymyl the missing id is named
    if report is None:
        return code
    if output_format == "json":
        # @req hzae4p the report is written even when the exit status is 1
        json.dump(report_dict(report), sink, indent=2, ensure_ascii=False)
        sink.write("\n")
    else:
        # @req hzae4p text output is written on the same path, before the return
        render_text(report, output)
    return code


def build_check_report(
    sentences: list[Sentence],
    spec_path: str,
    scan: Scan,
    *,
    identifier: str | None = None,
    section: str | None = None,
    keyword: str | None = None,
    prefix: str | None = None,
) -> tuple[int, CheckReport | None, str | None]:
    """Build the check report. Return `(code, report, error message)`."""
    if keyword is not None and keyword not in KEYWORDS:
        # @req bjub6r the message names the value and the caller exits 2
        return 2, None, f"{keyword} is not a normative keyword."
    drafts = _drafts(sentences, spec_path, scan.references, prefix)
    live = {draft.requirement.id for draft in drafts}
    selected = [
        draft
        for draft in drafts
        if _selected(draft.requirement, identifier, section, keyword)
    ]
    findings = _findings(drafts, selected, scan, identifier, section, keyword, live)
    unknown = identifier is not None and identifier not in live
    # @req e7uhke a blocking finding, or an unknown id, sets the exit to 1
    # @req zsjtmi otherwise the exit is 0; a repeated statement is blocking now
    code = 1 if unknown or any(item.category in _BLOCKING for item in findings) else 0
    # @req snymyl the message names the identifier; the report below is still built
    message = f"{identifier} is not a live requirement." if unknown else None
    report = CheckReport(
        command="check",
        ok=code == 0,  # @req ofikzm ok is false whenever this exit status is not 0
        requirements_count=len(selected),  # @req kjpwek selected live requirements
        with_source=sum(  # @req od2umy how many of those have a source reference
            1 for draft in selected if draft.requirement.source_references
        ),
        with_tests=sum(  # @req 4l4iej how many of those have a test reference
            1 for draft in selected if draft.requirement.test_references
        ),
        skipped_files=len(scan.skipped),
        skipped_file_paths=tuple(scan.skipped),
        findings=tuple(findings),
    )
    return code, report, message


def report_dict(report: CheckReport) -> dict[str, Any]:
    """Return the JSON object for a check report."""
    counts = _category_counts(report.findings)
    return {
        "command": report.command,  # @req zwhxb2 check's command field is "check"
        "ok": report.ok,
        "summary": {
            # @req tfdz66 the summary carries every check counter, including skips
            "requirements": report.requirements_count,
            "with_source": report.with_source,
            "with_tests": report.with_tests,
            # @req nqlcac each category counter is the number of findings of that kind
            "missing_source": counts["missing-source"],
            "missing_test": counts["missing-test"],
            "unknown_reference": counts["unknown-reference"],
            "malformed_reference": counts["malformed-reference"],
            "collision": counts["collision"],
            "duplicate_statement": counts["duplicate-statement"],
            "skipped_files": report.skipped_files,
        },
        "skipped_file_paths": list(report.skipped_file_paths),
        # @req 6kaukn the check object includes findings
        "findings": [_finding_dict(item) for item in report.findings],
    }


def render_text(report: CheckReport, console: Console | None = None) -> None:
    """Print findings anchored to a file and line, then the summary."""
    output = console or Console(highlight=False)
    previous_path: str | None = None
    # @req 3wjfe2 findings are ordered by the first location's path and line
    # @req 6fivor one block per finding, then the summary after the loop
    for finding in sorted(report.findings, key=_finding_order):
        path = _anchor_path(finding)
        if previous_path is not None and path != previous_path:
            output.print()
        previous_path = path
        output.print(_finding_renderable(finding, output.size.width))
    if report.findings:
        output.print()
    output.print(_summary_line(report), highlight=False)


def _selected(
    requirement: Requirement,
    identifier: str | None,
    section: str | None,
    keyword: str | None,
) -> bool:
    """Return whether a live requirement passes every set filter."""
    if identifier is not None and requirement.id != identifier:
        return False  # @req imcp3t a positional id drops every other requirement
    if section is not None and not _section_matches(requirement.section, section):
        return False  # @req sz7yi2 the section filter uses the recorded section
    if keyword is not None and keyword not in requirement.keywords:
        # @req 33dfn4 TEXT must be one of the recorded keywords
        # @req keipmk the comparison keeps the keyword's case
        return False
    return True  # @req zpewr7 every filter that was set has passed


def _findings(
    drafts: list[Any],
    selected: list[Any],
    scan: Scan,
    identifier: str | None,
    section: str | None,
    keyword: str | None,
    live: set[str],
) -> list[Finding]:
    findings: list[Finding] = []
    for draft in sorted(selected, key=lambda item: item.document_index):
        requirement = draft.requirement
        if not requirement.source_references:
            # @req fq4pg4 one missing-source finding per uncovered requirement
            findings.append(
                _requirement_finding(requirement, "missing-source", _MISSING_SOURCE)
            )
        if not requirement.test_references:
            # @req chskr6 one missing-test finding per requirement with no test
            findings.append(
                _requirement_finding(requirement, "missing-test", _MISSING_TEST)
            )
        if len(requirement.locations) > 1:
            # @req jgcdbb one duplicate-statement finding per repeated statement
            # @req auq3r7 the finding lists every location of the repeated statement
            findings.append(
                _requirement_finding(requirement, "duplicate-statement", _DUPLICATE)
            )
    positions = {id(draft.requirement): draft.document_index for draft in drafts}
    seen: set[str] = set()
    for draft in sorted(drafts, key=lambda item: item.document_index):
        grouped = [
            item.requirement
            for item in drafts
            if item.requirement.id == draft.requirement.id
        ]
        if len(grouped) < 2 or draft.requirement.id in seen:
            continue
        seen.add(draft.requirement.id)
        if not any(_selected(item, identifier, section, keyword) for item in grouped):
            continue
        ordered = sorted(grouped, key=lambda item: positions[id(item)])
        findings.append(
            Finding(
                category="collision",  # @req b2krrm one collision finding per shared id
                id=draft.requirement.id,
                statement="\n".join(item.statement for item in ordered),
                locations=tuple(
                    location for item in ordered for location in item.locations
                ),
                action=COLLISION_ACTION,  # @req h65rbu the reword action
            )
        )
    if section is None and keyword is None:
        for reference in scan.references:
            if reference.requirement_id in live:
                continue
            if identifier is not None and reference.requirement_id != identifier:
                continue  # @req imcp3t an id filter drops other unknown references
            # @req ku4qqp one unknown-reference finding per citation of a dead id
            findings.append(
                _reference_finding(reference, "unknown-reference", _UNKNOWN)
            )
        if identifier is None:
            for malformed in scan.malformed:
                findings.append(
                    Finding(
                        # @req z57qxk one finding per malformed marker
                        category="malformed-reference",
                        id=None,  # @req 4cm3tr a malformed reference has no identifier
                        statement=None,  # @req 6ngnap and no statement text
                        locations=(
                            Location(malformed.role, malformed.path, malformed.line),
                        ),
                        action=_MALFORMED,
                    )
                )
    return findings


def _requirement_finding(
    requirement: Requirement, category: str, action: str
) -> Finding:
    return Finding(
        category=category,
        id=requirement.id,
        statement=requirement.statement,
        locations=requirement.locations,
        action=action,
    )


def _reference_finding(reference: Reference, category: str, action: str) -> Finding:
    # @req 7ff2kc the location role is the scan role, source or test
    return Finding(
        category=category,
        id=reference.requirement_id,
        statement=None,
        locations=(Location(reference.role, reference.path, reference.line),),
        action=action,
    )


def _category_counts(findings: tuple[Finding, ...] | list[Finding]) -> dict[str, int]:
    names = (
        "missing-source",
        "missing-test",
        "unknown-reference",
        "malformed-reference",
        "collision",
        "duplicate-statement",
    )
    return {
        name: sum(1 for item in findings if item.category == name) for name in names
    }


def _summary_line(report: CheckReport) -> Text:
    """Return the summary line.

    Styles mark the outcome and leave the words unchanged.
    """
    # @req h7pii6 color styles the same words; the characters stay put
    counts = _category_counts(report.findings)
    ok = "true" if report.ok else "false"
    fields = (
        ("requirements", report.requirements_count, None),
        ("with_source", report.with_source, None),
        ("with_tests", report.with_tests, None),
        ("missing_source", counts["missing-source"], "bold red"),
        ("missing_test", counts["missing-test"], "bold red"),
        ("unknown_reference", counts["unknown-reference"], "bold red"),
        ("malformed_reference", counts["malformed-reference"], "bold red"),
        ("collision", counts["collision"], "bold red"),
        (
            "duplicate_statement",
            counts["duplicate-statement"],
            "bold red",
        ),  # @req 4whcmc blocking, so red
        ("skipped_files", report.skipped_files, None),
    )
    line = Text()
    line.append("check  ok=")
    line.append(ok, style="bold green" if report.ok else "bold red")
    for name, value, style in fields:
        line.append(f"  {name}=")
        line.append(str(value), style=style if style and value else None)
    return line


def _finding_order(finding: Finding) -> tuple[str, int, int, str]:
    """Sort findings by the file and line a person would open."""
    # @req 3wjfe2 path, then line, is the order the text display uses
    if not finding.locations:
        return ("", 0, _CATEGORY_ORDER.get(finding.category, 99), finding.id or "")
    first = finding.locations[0]
    return (
        first.path,
        first.line,
        _CATEGORY_ORDER.get(finding.category, 99),
        finding.id or "",
    )


def _anchor_path(finding: Finding) -> str:
    if not finding.locations:
        return ""
    return finding.locations[0].path


def _finding_renderable(finding: Finding, width: int) -> Text:
    """Render one finding as a path, a line, and the indented detail."""
    header = Text()
    if finding.locations:
        first = finding.locations[0]
        # @req 3wjfe2 the first line is path:line: category and the id when present
        # @req h7pii6 the styles color that line and do not add or drop characters
        header.append(f"{first.path}:{first.line}:", style="bold cyan")
        header.append(" ")
    accent = "bold yellow" if finding.category not in _BLOCKING else "bold red"
    header.append(finding.category, style=accent)
    if finding.id:
        header.append(" ")
        header.append(finding.id, style="bold")
    rendered = _hanging_indent(_wrap_text(header, max(width, 1)))
    detail = Text()
    if finding.statement:
        # @req yw3o74 the statement is included when the finding has one
        detail.append_text(_statement_text(finding.statement))
    for location in finding.locations[1:]:
        # @req 3y3kcg later locations are indented under the first line
        if detail.plain:
            detail.append("\n")
        detail.append(location.role, style="dim")
        detail.append(" ")
        detail.append(f"{location.path}:{location.line}", style="cyan")
    if detail.plain:
        detail.append("\n")
    detail.append(finding.action)  # @req yw3o74 the action closes the finding
    if detail.plain:
        wrapped = _wrap_text(detail, max(width - 2, 1))
        rendered.append("\n")
        # @req 3y3kcg the statement, later locations, and action stay indented
        rendered.append_text(_prefix_lines(wrapped))
    return rendered


def _wrap_text(content: Text, width: int) -> Text:
    """Wrap styled text to a width without padding the short lines."""
    spans = [(span.start, span.end, span.style) for span in content.spans]
    result = Text()
    base = 0
    first = True
    for line in content.plain.split("\n"):
        chunks = textwrap.wrap(
            line,
            width=width,
            break_long_words=True,
            break_on_hyphens=False,
        ) or [""]
        cursor = 0
        for chunk in chunks:
            if not first:
                result.append("\n")
            first = False
            at = line.find(chunk, cursor)
            if at < 0:
                at = cursor
            cursor = at + len(chunk)
            while cursor < len(line) and line[cursor] == " ":
                cursor += 1
            start = len(result)
            result.append(chunk)
            absolute_start = base + at
            absolute_end = absolute_start + len(chunk)
            for span_start, span_end, style in spans:
                local_start = max(span_start, absolute_start) - absolute_start
                local_end = min(span_end, absolute_end) - absolute_start
                if local_start < local_end:
                    result.stylize(style, start + local_start, start + local_end)
        base += len(line) + 1
    return result


def _hanging_indent(content: Text) -> Text:
    """Indent every line after the first so a wrapped header stays with its finding."""
    return _prefix_lines(content, first="")


def _prefix_lines(content: Text, prefix: str = "  ", first: str | None = None) -> Text:
    """Put a prefix on each line and keep the styles on the text that follows it."""
    spans = [(span.start, span.end, span.style) for span in content.spans]
    result = Text()
    base = 0
    for index, line in enumerate(content.plain.split("\n")):
        if index:
            result.append("\n")
        result.append(prefix if index or first is None else first)
        start = len(result)
        result.append(line)
        absolute_end = base + len(line)
        for span_start, span_end, style in spans:
            local_start = max(span_start, base) - base
            local_end = min(span_end, absolute_end) - base
            if local_start < local_end:
                result.stylize(style, start + local_start, start + local_end)
        base = absolute_end + 1
    return result


def _statement_text(statement: str) -> Text:
    """Render a statement with each recorded normative keyword in bold."""
    text = Text(statement)
    for start, end in keyword_spans(statement):
        text.stylize("bold", start, end)  # @req mirk2w bold on each keyword span
    return text


def _finding_dict(finding: Finding) -> dict[str, Any]:
    # @req fe3pvy category, id, statement, locations, and action
    # @req yw3o74 the same fields, with nulls where the text finding has nothing
    return {
        "category": finding.category,
        "id": finding.id,
        "statement": finding.statement,
        "locations": [_location_dict(location) for location in finding.locations],
        "action": finding.action,
    }


def _location_dict(location: Location) -> dict[str, Any]:
    # @req mg2ciy role, path, and line
    # @req 7ff2kc role is spec, source, or test, as recorded on the location
    return {"role": location.role, "path": location.path, "line": location.line}
