"""Assemble and render the `req list` catalog."""

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TextIO

from rich.console import Console
from rich.table import Table
from rich.text import Text

from reqchk.extract import Sentence, extract_sentences
from reqchk.frontmatter import FrontMatter, load_front_matter
from reqchk.identify import KEYWORDS, keyword_spans, qualify, requirement_id
from reqchk.refs import Reference, Scan, load_settings, scan_roots

COLLISION_ACTION = (
    "Reword one of these statements so each requirement has its own identifier."
)
_STATUS_ORDER = {
    # @req 6ctsdh status sort walks this order: both, source, test, complete
    "missing-both": 0,
    "missing-source": 1,
    "missing-test": 2,
    "complete": 3,
}


@dataclass(frozen=True, slots=True)
class Location:
    """A place a statement or a reference appears."""

    role: str
    path: str
    line: int
    stale: bool | None = None


@dataclass(frozen=True, slots=True)
class Requirement:
    """One live requirement in the catalog."""

    id: str
    status: str
    keywords: tuple[str, ...]
    section: str
    location: Location
    locations: tuple[Location, ...]
    statement: str
    source_references: tuple[Location, ...]
    test_references: tuple[Location, ...]


@dataclass(frozen=True, slots=True)
class Finding:
    """A collision between two live statements."""

    category: str
    id: str | None
    statement: str | None
    locations: tuple[Location, ...]
    action: str


@dataclass(frozen=True, slots=True)
class CatalogReport:
    """The catalog `req list` prints."""

    command: str
    ok: bool
    requirements_count: int
    skipped_files: int
    skipped_file_paths: tuple[str, ...]
    requirements: tuple[Requirement, ...]
    findings: tuple[Finding, ...]


@dataclass(frozen=True, slots=True)
class _Draft:
    document_index: int
    requirement: Requirement


def execute_catalog(
    *,
    spec: Path,
    src: Path | None = None,
    tests: Path | None = None,
    output_format: str,
    sort: str,
    gaps: bool,
    identifier: str | None,
    section: str | None = None,
    keyword: str | None = None,
    location: bool = False,
    skipped: bool = False,
    marker: str | None = None,
    ignore: tuple[Path, ...] = (),
    console: Console | None = None,
    error_console: Console | None = None,
    stdout: TextIO | None = None,
) -> int:
    """Read the working tree, render the catalog, and return the exit status."""
    # @req rhmxro list only reads the spec and the trees, then prints a report
    output = console or Console(highlight=False)
    error = error_console or Console(stderr=True, highlight=False)
    sink = stdout or sys.stdout
    loaded = _read_specification(spec, error)
    if loaded is None:
        # @req upw474 a failing read returns before any report is written
        # @req lszufl _read_specification already explained a missing or directory spec
        return 2
    text, spec_path = loaded
    # @req jtwgck extract_sentences parses that UTF-8 text as markdown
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
        # @req bmamm3 the failure is printed on the error console
        # @req ke54ye the reason is on stderr and the exit status is 2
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
            # @req bmamm3 scan errors go to stderr
            error.print(message, highlight=False)
        return 2
    code, report, message = build_catalog(
        extract_sentences(front.prose),
        spec_path,
        scan,
        identifier=identifier,
        sort=sort,
        gaps=gaps,
        section=section,
        keyword=keyword,
        prefix=front.prefix,
    )
    if message:
        # @req bmamm3 a named failure goes to stderr
        error.print(message, highlight=False)
    if report is None:
        return code
    if output_format == "json":
        # @req ugxzd2 the report is written to stdout
        # @req 6u4orq one UTF-8 JSON object, not a stream of values
        json.dump(report_dict(report), sink, indent=2, ensure_ascii=False)
        sink.write("\n")
    else:
        # @req ohc47c text mode prints the live requirements from the working copy
        # @req ugxzd2 the table goes to the stdout console
        render_text(
            report,
            output,
            show_location=location,
            show_skipped=skipped,
            source_root=settings.source,
            test_root=settings.tests,
        )
    return code


def build_catalog(
    sentences: list[Sentence],
    spec_path: str,
    scan: Scan,
    *,
    identifier: str | None = None,
    sort: str = "document",
    gaps: bool = False,
    section: str | None = None,
    keyword: str | None = None,
    prefix: str | None = None,
) -> tuple[int, CatalogReport | None, str | None]:
    """Build the list report. Return `(code, report, error message)`."""
    if keyword is not None and keyword not in KEYWORDS:
        # @req bjub6r the message names the rejected value and the caller exits 2
        return 2, None, f"{keyword} is not a normative keyword."
    drafts = _drafts(sentences, spec_path, scan.references, prefix)
    selected = [draft.requirement for draft in drafts]
    if identifier is not None:
        # @req wfbkbm only the requirement with this identifier stays
        selected = [item for item in selected if item.id == identifier]
        if not selected:
            # @req tcswgz exit 1 and the message names the missing identifier
            return 1, None, f"{identifier} is not a live requirement."
    if gaps:
        # @req 2jruf3 complete requirements are dropped
        selected = [item for item in selected if item.status != "complete"]
    if section is not None:
        # @req acko4t keep a requirement only when its section matches TEXT
        selected = [
            item for item in selected if _section_matches(item.section, section)
        ]
    if keyword is not None:
        # @req 5yx5xw keep a requirement only when TEXT is one of its keywords
        # @req keipmk membership uses the recorded spelling, so case matters
        selected = [item for item in selected if keyword in item.keywords]
    # @req buyzhp each filter above narrows the same list, so all of them must pass
    findings = _collisions(drafts)
    selected_ids = {item.id for item in selected}
    findings = tuple(item for item in findings if item.id in selected_ids)
    report = CatalogReport(
        command="list",
        ok=True,  # @req f2ahqd this report is built only on the exit-0 path
        requirements_count=len(selected),
        skipped_files=len(scan.skipped),  # @req gwmacj count of the skipped paths
        skipped_file_paths=tuple(scan.skipped),
        requirements=tuple(_sorted(selected, drafts, sort)),
        findings=findings,
    )
    # @req ipvyep exit 0 after the catalog, including gaps and an empty catalog
    # @req hc3vwt collisions are findings on this report and do not change the 0
    return 0, report, None


def report_dict(report: CatalogReport) -> dict[str, Any]:
    """Return the JSON object for a list report."""
    return {
        "command": report.command,  # @req zwhxb2 list's command field is "list"
        "ok": report.ok,
        "summary": {
            "requirements": report.requirements_count,
            "skipped_files": report.skipped_files,
        },
        # @req lkscpy command, ok, summary, and skipped_file_paths are all present
        # @req 424ule these are the paths skipped because they are not valid UTF-8
        "skipped_file_paths": list(report.skipped_file_paths),
        # @req 6cm37x requirements stay in the order the report already selected
        "requirements": [_requirement_dict(item) for item in report.requirements],
        "findings": [_finding_dict(item) for item in report.findings],
    }


def render_text(
    report: CatalogReport,
    console: Console | None = None,
    *,
    show_location: bool = False,
    show_skipped: bool = False,
    source_root: Path = Path("src"),
    test_root: Path = Path("tests"),
) -> None:
    """Print the summary and a table with one row per requirement."""
    output = console or Console(highlight=False)
    source_header = _display_path(source_root)  # @req z6numh source column header
    test_header = _display_path(test_root)  # @req tl6tqn test column header
    for finding in report.findings:
        output.print(_finding_text(finding), highlight=False)
    # @req jjhvfi show_lines draws each requirement as its own block
    # @req 6fivor findings, then one row per requirement, then the summary below
    table = Table(expand=True, show_lines=True)
    widths = _column_widths(
        output.size.width,
        show_location=show_location,
        id_lines=[item.id for item in report.requirements],
        section_lines=_section_lines(report),
        location_lines=_location_lines(report) if show_location else [],
        source_lines=_reference_lines(report, "source", source_header),
        test_lines=_reference_lines(report, "test", test_header),
        source_header=source_header,
        test_header=test_header,
    )
    # @req ywqwjr the row shows id, section, statement, source refs, and test refs
    # @req udgnaj status is not a column
    # @req aq4lgb keywords stay in the statement; location is gated below
    table.add_column("ID", width=widths["id"], no_wrap=True, overflow="fold")
    table.add_column("Section", width=widths["section"], overflow="fold")
    # @req r7seyd the specification path and line are omitted unless --location
    if show_location:
        table.add_column("Location", width=widths["location"], overflow="fold")
    # @req 6hf6ki the statement column is the one that gives up width and wraps
    table.add_column("Statement", width=widths["statement"], overflow="fold")
    # @req pswnhh a reference wider than its column wraps and is not truncated
    table.add_column(source_header, width=widths["source"], overflow="fold")
    table.add_column(test_header, width=widths["test"], overflow="fold")
    for item in report.requirements:
        row: list[Text] = [Text(item.id), _section_cell(item.section)]
        if show_location:
            # @req sen3da every recorded specification location is in this cell
            row.append(Text(_format_locations(item.locations)))
        row.extend(
            [
                _statement_cell(item.statement),
                _link_cell(item.source_references, source_header),
                _link_cell(item.test_references, test_header),
            ]
        )
        table.add_row(*row)
    output.print(table, highlight=False)
    # @req is6fve skipped paths are printed only when --skipped is set
    if show_skipped:
        for path in report.skipped_file_paths:
            output.print(path, highlight=False)  # @req 62tskb one path per line
    output.print(_summary_line(report), highlight=False)


def _read_specification(spec: Path, error: Console) -> tuple[str, str] | None:
    if not spec.exists():
        # @req lszufl a missing specification is explained on stderr
        # @req bmamm3 the explanation is a failure message
        error.print(f"{spec} does not exist.", highlight=False)
        return None
    if spec.is_dir():
        # @req lszufl a specification that is a directory is rejected the same way
        error.print(f"{spec} is a directory.", highlight=False)
        return None
    try:
        # @req jtwgck the file is decoded as UTF-8 before markdown parsing
        # @req n6qsem a relative spec path opens from the process working directory
        text = spec.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        # @req ivmmmh a spec that is not UTF-8 is an error on stderr
        error.print(f"{spec} is not valid UTF-8.", highlight=False)
        return None
    except OSError as exc:
        error.print(str(exc), highlight=False)
        return None
    return text, _display_path(spec)


def _display_path(path: Path) -> str:
    try:
        # @req 6henpg report paths are relative to the current working directory
        return path.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _accept_front_matter(text: str, display: str, error: Console) -> FrontMatter | None:
    """Return front matter, or print the reason and stop the command."""
    front = load_front_matter(text, display)
    if front.error is not None:
        # @req mlkbir the YAML, key, mapping, and prefix errors exit 2 from here
        error.print(front.error, highlight=False)
        return None
    return front


def _drafts(
    sentences: list[Sentence],
    spec_path: str,
    references: list[Reference],
    prefix: str | None = None,
) -> list[_Draft]:
    grouped: dict[str, list[tuple[int, Sentence]]] = {}
    for index, sentence in enumerate(sentences):
        # @req bb7gf3 the same normalized text is one group, not two requirements
        grouped.setdefault(sentence.normalized, []).append((index, sentence))
    by_id: dict[str, list[Reference]] = {}
    for reference in references:
        by_id.setdefault(reference.requirement_id, []).append(reference)
    drafts: list[_Draft] = []
    for items in grouped.values():
        document_index, first = items[0]
        # @req gpbb2s the hash is still taken only from the normalized sentence
        # @req 7lasec a prefix is joined as prefix-hash
        # @req u24rbv this string is the id list and check display
        # @req aoqdqw the qualified id is what the report shows
        identifier = qualify(requirement_id(first.normalized), prefix)
        matched = by_id.get(identifier, [])
        source = tuple(
            Location(item.role, item.path, item.line)
            for item in matched
            if item.role == "source"  # @req icdkon these are the source references
        )
        tests = tuple(
            Location(item.role, item.path, item.line)
            for item in matched
            if item.role == "test"  # @req o4rfts these are the test references
        )
        # @req 7s532z every place the duplicated statement occurs is recorded
        locations = tuple(
            Location("spec", spec_path, sentence.line) for _, sentence in items
        )
        drafts.append(
            _Draft(
                document_index,
                Requirement(
                    id=identifier,
                    # @req icdkon bool(source) is "at least one source reference"
                    # @req o4rfts bool(tests) is "at least one test reference"
                    status=_status(bool(source), bool(tests)),
                    keywords=first.keywords,
                    section=first.section,
                    location=locations[0],
                    locations=locations,
                    statement=first.normalized,
                    source_references=source,
                    test_references=tests,
                ),
            )
        )
    return drafts


def _collisions(drafts: list[_Draft]) -> tuple[Finding, ...]:
    grouped: dict[str, list[Requirement]] = {}
    for draft in drafts:
        # @req 65lckr distinct statements that hashed to one id share this list
        grouped.setdefault(draft.requirement.id, []).append(draft.requirement)
    findings: list[Finding] = []
    for identifier, items in grouped.items():
        if len(items) < 2:
            continue
        locations = tuple(location for item in items for location in item.locations)
        findings.append(
            Finding(
                category="collision",  # @req naf2di a collision is a finding
                id=identifier,
                statement="\n".join(item.statement for item in items),
                locations=locations,
                action=COLLISION_ACTION,  # @req h65rbu the reword action
            )
        )
    return tuple(findings)


def _sorted(
    selected: list[Requirement], drafts: list[_Draft], sort: str
) -> list[Requirement]:
    order = {id(draft.requirement): draft.document_index for draft in drafts}
    if sort == "id":
        # @req vpicck identifier ascending, document order breaks ties
        return sorted(selected, key=lambda item: (item.id, order[id(item)]))
    if sort == "status":
        # @req 7nrtkl the document index keeps one status in document order
        return sorted(
            selected, key=lambda item: (_STATUS_ORDER[item.status], order[id(item)])
        )
    # @req rpbokh the default sort is document order
    return sorted(selected, key=lambda item: order[id(item)])


def _status(has_source: bool, has_tests: bool) -> str:
    if has_source and has_tests:
        return "complete"  # @req ucpiqs addressed in source and covered by tests
    if has_tests:
        return "missing-source"  # @req wqmccx tests exist and source does not
    if has_source:
        return "missing-test"  # @req 2gavdh source exists and tests do not
    return "missing-both"  # @req yratdu neither source nor tests cite it


def _summary_line(report: CatalogReport) -> str:
    ok = "true" if report.ok else "false"
    return (
        f"{report.command}  ok={ok}  requirements={report.requirements_count}  "
        f"skipped_files={report.skipped_files}"
    )


def _finding_text(finding: Finding) -> str:
    places = _format_locations(finding.locations)
    statement = finding.statement or ""
    header = f"{finding.category} {finding.id or ''}".rstrip()
    return f"{header}\n{statement}\n{places}\n{finding.action}"


def _statement_cell(statement: str) -> Text:
    """Render a statement with each recorded normative keyword in bold."""
    cell = Text(statement)
    for start, end in keyword_spans(statement):
        cell.stylize("bold", start, end)  # @req mirk2w bold on each keyword span
    return cell


def _column_widths(
    console_width: int,
    *,
    show_location: bool,
    id_lines: list[str],
    section_lines: list[str],
    location_lines: list[str],
    source_lines: list[str],
    test_lines: list[str],
    source_header: str,
    test_header: str,
) -> dict[str, int]:
    """Give references their lines, then let the statement use what remains."""
    # @req 6hf6ki reference columns take the width they need so the statement wraps
    # @req pswnhh a reference wider than the room still gets a share of it
    columns = 5 + int(show_location)
    budget = max(console_width - 2 * columns - (columns + 1), columns * 3)
    id_width = max(6, _widest(["ID", *id_lines]))
    section_width = min(_widest(["Section", *section_lines]), 28)
    location_width = (
        min(_widest(["Location", *location_lines]), 28) if show_location else 0
    )
    source_need = _widest([source_header, *source_lines])
    test_need = _widest([test_header, *test_lines])
    statement_floor = 20
    fixed = id_width + section_width + location_width
    remaining = max(budget - fixed, 8)
    if source_need + test_need + statement_floor <= remaining:
        source_width = source_need
        test_width = test_need
    else:
        statement_floor = min(statement_floor, max(12, remaining // 3))
        room = max(remaining - statement_floor, 8)
        source_width = _reference_floor(source_need, source_header)
        test_width = _reference_floor(test_need, test_header)
        if source_width + test_width > room:
            source_width = max(4, room // 2)
            test_width = max(4, room - source_width)
        extra = room - source_width - test_width
        source_gap = source_need - source_width
        test_gap = test_need - test_width
        if extra > 0 and source_gap + test_gap > 0:
            source_share = min(
                source_gap, round(extra * source_gap / (source_gap + test_gap))
            )
            source_width += source_share
            extra -= source_share
            test_width += min(test_gap, extra)
    statement_width = max(8, remaining - source_width - test_width)
    return {
        "id": id_width,
        "section": section_width,
        "location": location_width,
        "statement": statement_width,
        "source": source_width,
        "test": test_width,
    }


def _widest(lines: list[str]) -> int:
    return max((len(line) for line in lines if line), default=1)


def _reference_floor(need: int, header: str) -> int:
    """Keep a short root and the word missing intact before a long path wraps."""
    return min(need, max(7, min(len(header), 16)))


def _section_lines(report: CatalogReport) -> list[str]:
    lines: list[str] = []
    for item in report.requirements:
        lines.extend(_section_cell(item.section).plain.split("\n"))
    return lines


def _location_lines(report: CatalogReport) -> list[str]:
    lines: list[str] = []
    for item in report.requirements:
        lines.extend(_format_locations(item.locations).split("\n"))
    return lines


def _reference_lines(report: CatalogReport, role: str, root: str) -> list[str]:
    lines: list[str] = []
    for item in report.requirements:
        references = (
            item.source_references if role == "source" else item.test_references
        )
        lines.extend(_link_cell(references, root).plain.split("\n"))
    return lines


def _section_matches(section: str, wanted: str) -> bool:
    """Return whether a recorded section path matches a section filter."""
    # @req keipmk equality and the heading split keep the original case
    if section == wanted or section.startswith(f"{wanted} > "):
        # @req acko4t exact section, or TEXT as a prefix before " > "
        return True
    # @req acko4t TEXT equal to one heading in the path
    return wanted in section.split(" > ")


def _section_cell(section: str) -> Text:
    """Render a heading path as one Markdown heading per line."""
    if not section:
        return Text("")
    lines = [
        # @req e6iny5 depth 0 is one hash, and each deeper heading adds one
        # @req gkzghk one heading per line, outermost first
        f"{'#' * (depth + 1)} {heading}"
        for depth, heading in enumerate(section.split(" > "))
    ]
    return Text("\n".join(lines))


def _link_cell(locations: tuple[Location, ...], root: str = "") -> Text:
    """Render reference locations, or a red missing marker when there are none."""
    if not locations:
        # @req buhxcv an empty source list is the red word missing
        # @req uuaozj an empty test list is the red word missing
        return Text("missing", style="red")
    # @req xomxq7 a non-empty list is rendered as its locations
    # @req n3wha5 this branch does not substitute the word missing
    # @req lfv5fi each location is a root-relative path, a colon, and its line
    return Text(_format_locations(locations, root))


def _format_locations(locations: tuple[Location, ...], root: str = "") -> str:
    return "\n".join(
        f"{_path_under_root(location.path, root)}:{location.line}"
        for location in locations
    )


def _path_under_root(path: str, root: str) -> str:
    """Drop a column-header root from a cwd-relative path."""
    if root in ("", "."):
        return path
    prefix = root.rstrip("/") + "/"
    if path.startswith(prefix):
        return path[len(prefix) :]
    return path


def _requirement_dict(item: Requirement) -> dict[str, Any]:
    # @req n6idua id, status, keywords, section, location, statement, and both refs
    return {
        "id": item.id,
        "status": item.status,
        "keywords": list(item.keywords),
        "section": item.section,
        "location": _location_dict(item.location),
        "locations": [_location_dict(location) for location in item.locations],
        "statement": item.statement,
        "source_references": [
            _location_dict(location) for location in item.source_references
        ],
        "test_references": [
            _location_dict(location) for location in item.test_references
        ],
    }


def _finding_dict(finding: Finding) -> dict[str, Any]:
    return {
        "category": finding.category,
        "id": finding.id,
        "statement": finding.statement,
        "locations": [_location_dict(location) for location in finding.locations],
        "action": finding.action,
    }


def _location_dict(location: Location) -> dict[str, Any]:
    # @req 5efhjv the object has role, path, and line
    # @req fdrqb6 line is the 1-based number recorded by the scan or extractor
    return {"role": location.role, "path": location.path, "line": location.line}
