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
    # @req ohc47c
    # @req jtwgck
    # @req ugxzd2
    # @req bmamm3
    # @req ke54ye
    # @req upw474
    # @req lszufl
    # @req ivmmmh
    # @req rhmxro
    # @req n6qsem
    # @req 6u4orq
    output = console or Console(highlight=False)
    error = error_console or Console(stderr=True, highlight=False)
    sink = stdout or sys.stdout
    loaded = _read_specification(spec, error)
    if loaded is None:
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
        error.print(message, highlight=False)
    if report is None:
        return code
    if output_format == "json":
        json.dump(report_dict(report), sink, indent=2, ensure_ascii=False)
        sink.write("\n")
    else:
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
    # @req rpbokh
    # @req vpicck
    # @req 6ctsdh
    # @req 7nrtkl
    # @req 2jruf3
    # @req wfbkbm
    # @req tcswgz
    # @req ipvyep
    # @req 6cm37x
    # @req f2ahqd
    # @req acko4t
    # @req 5yx5xw
    # @req bjub6r
    # @req keipmk
    # @req buyzhp
    if keyword is not None and keyword not in KEYWORDS:
        return 2, None, f"{keyword} is not a normative keyword."
    drafts = _drafts(sentences, spec_path, scan.references, prefix)
    selected = [draft.requirement for draft in drafts]
    if identifier is not None:
        selected = [item for item in selected if item.id == identifier]
        if not selected:
            return 1, None, f"{identifier} is not a live requirement."
    if gaps:
        selected = [item for item in selected if item.status != "complete"]
    if section is not None:
        selected = [
            item for item in selected if _section_matches(item.section, section)
        ]
    if keyword is not None:
        selected = [item for item in selected if keyword in item.keywords]
    findings = _collisions(drafts)
    selected_ids = {item.id for item in selected}
    findings = tuple(item for item in findings if item.id in selected_ids)
    report = CatalogReport(
        command="list",
        ok=True,
        requirements_count=len(selected),
        skipped_files=len(scan.skipped),
        skipped_file_paths=tuple(scan.skipped),
        requirements=tuple(_sorted(selected, drafts, sort)),
        findings=findings,
    )
    return 0, report, None


def report_dict(report: CatalogReport) -> dict[str, Any]:
    """Return the JSON object for a list report."""
    # @req lkscpy
    # @req zwhxb2
    # @req 424ule
    # @req gwmacj
    # @req n6idua
    return {
        "command": report.command,
        "ok": report.ok,
        "summary": {
            "requirements": report.requirements_count,
            "skipped_files": report.skipped_files,
        },
        "skipped_file_paths": list(report.skipped_file_paths),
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
    # @req 6fivor
    # @req aq4lgb
    # @req jjhvfi
    # @req ywqwjr
    # @req r7seyd
    # @req sen3da
    # @req udgnaj
    # @req gkzghk
    # @req e6iny5
    # @req 6hf6ki
    # @req pswnhh
    # @req z6numh
    # @req tl6tqn
    # @req lfv5fi
    # @req is6fve
    # @req 62tskb
    output = console or Console(highlight=False)
    source_header = _display_path(source_root)
    test_header = _display_path(test_root)
    for finding in report.findings:
        output.print(_finding_text(finding), highlight=False)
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
    table.add_column("ID", width=widths["id"], no_wrap=True, overflow="fold")
    table.add_column("Section", width=widths["section"], overflow="fold")
    if show_location:
        table.add_column("Location", width=widths["location"], overflow="fold")
    table.add_column("Statement", width=widths["statement"], overflow="fold")
    table.add_column(source_header, width=widths["source"], overflow="fold")
    table.add_column(test_header, width=widths["test"], overflow="fold")
    for item in report.requirements:
        row: list[Text] = [Text(item.id), _section_cell(item.section)]
        if show_location:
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
    if show_skipped:
        for path in report.skipped_file_paths:
            output.print(path, highlight=False)
    output.print(_summary_line(report), highlight=False)


def _read_specification(spec: Path, error: Console) -> tuple[str, str] | None:
    if not spec.exists():
        error.print(f"{spec} does not exist.", highlight=False)
        return None
    if spec.is_dir():
        error.print(f"{spec} is a directory.", highlight=False)
        return None
    try:
        text = spec.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        error.print(f"{spec} is not valid UTF-8.", highlight=False)
        return None
    except OSError as exc:
        error.print(str(exc), highlight=False)
        return None
    return text, _display_path(spec)


def _display_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _accept_front_matter(text: str, display: str, error: Console) -> FrontMatter | None:
    """Return front matter, or print the reason and stop the command."""
    # @req mlkbir
    # @req 25sbcn
    # @req j2t4lm
    # @req vhaeil
    # @req jkhaml
    # @req cheyhh
    # @req zohum4
    # @req lszufl
    # @req rhmxro
    front = load_front_matter(text, display)
    if front.error is not None:
        error.print(front.error, highlight=False)
        return None
    return front


def _drafts(
    sentences: list[Sentence],
    spec_path: str,
    references: list[Reference],
    prefix: str | None = None,
) -> list[_Draft]:
    # @req bb7gf3
    # @req 7s532z
    # @req icdkon
    # @req o4rfts
    # @req 7lasec
    # @req u24rbv
    # @req aoqdqw
    # @req gpbb2s
    grouped: dict[str, list[tuple[int, Sentence]]] = {}
    for index, sentence in enumerate(sentences):
        grouped.setdefault(sentence.normalized, []).append((index, sentence))
    by_id: dict[str, list[Reference]] = {}
    for reference in references:
        by_id.setdefault(reference.requirement_id, []).append(reference)
    drafts: list[_Draft] = []
    for items in grouped.values():
        document_index, first = items[0]
        identifier = qualify(requirement_id(first.normalized), prefix)
        matched = by_id.get(identifier, [])
        source = tuple(
            Location(item.role, item.path, item.line)
            for item in matched
            if item.role == "source"
        )
        tests = tuple(
            Location(item.role, item.path, item.line)
            for item in matched
            if item.role == "test"
        )
        locations = tuple(
            Location("spec", spec_path, sentence.line) for _, sentence in items
        )
        drafts.append(
            _Draft(
                document_index,
                Requirement(
                    id=identifier,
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
    # @req 65lckr
    # @req naf2di
    # @req hc3vwt
    # @req h65rbu
    grouped: dict[str, list[Requirement]] = {}
    for draft in drafts:
        grouped.setdefault(draft.requirement.id, []).append(draft.requirement)
    findings: list[Finding] = []
    for identifier, items in grouped.items():
        if len(items) < 2:
            continue
        locations = tuple(location for item in items for location in item.locations)
        findings.append(
            Finding(
                category="collision",
                id=identifier,
                statement="\n".join(item.statement for item in items),
                locations=locations,
                action=COLLISION_ACTION,
            )
        )
    return tuple(findings)


def _sorted(
    selected: list[Requirement], drafts: list[_Draft], sort: str
) -> list[Requirement]:
    order = {id(draft.requirement): draft.document_index for draft in drafts}
    if sort == "id":
        return sorted(selected, key=lambda item: (item.id, order[id(item)]))
    if sort == "status":
        return sorted(
            selected, key=lambda item: (_STATUS_ORDER[item.status], order[id(item)])
        )
    return sorted(selected, key=lambda item: order[id(item)])


def _status(has_source: bool, has_tests: bool) -> str:
    # @req ucpiqs
    # @req wqmccx
    # @req 2gavdh
    # @req yratdu
    if has_source and has_tests:
        return "complete"
    if has_tests:
        return "missing-source"
    if has_source:
        return "missing-test"
    return "missing-both"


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
    # @req mirk2w
    cell = Text(statement)
    for start, end in keyword_spans(statement):
        cell.stylize("bold", start, end)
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
    # @req 6hf6ki
    # @req pswnhh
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
    # @req acko4t
    # @req keipmk
    if section == wanted or section.startswith(f"{wanted} > "):
        return True
    return wanted in section.split(" > ")


def _section_cell(section: str) -> Text:
    """Render a heading path as one Markdown heading per line."""
    # @req gkzghk
    # @req e6iny5
    if not section:
        return Text("")
    lines = [
        f"{'#' * (depth + 1)} {heading}"
        for depth, heading in enumerate(section.split(" > "))
    ]
    return Text("\n".join(lines))


def _link_cell(locations: tuple[Location, ...], root: str = "") -> Text:
    """Render reference locations, or a red missing marker when there are none."""
    # @req buhxcv
    # @req uuaozj
    # @req xomxq7
    # @req n3wha5
    # @req lfv5fi
    if not locations:
        return Text("missing", style="red")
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
    # @req 5efhjv
    # @req fdrqb6
    # @req 6henpg
    return {"role": location.role, "path": location.path, "line": location.line}
