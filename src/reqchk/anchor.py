"""Inject requirement anchors into built HTML pages."""

import html
import json
import re
import sys
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, TextIO

from rich.console import Console

from reqchk.catalog import _accept_front_matter, _read_specification
from reqchk.extract import _split_sentences, extract_sentences
from reqchk.identify import _QUOTE_FOLDS, normalize, qualify, requirement_id

ANCHOR_CLASS = "reqchk-req"
STYLE_ID = "reqchk-anchor-style"
# @req egme5k :target colors the span the URL fragment names
STYLE = (
    f'<style id="{STYLE_ID}">'
    f".{ANCHOR_CLASS}{{scroll-margin-top:4rem}}"
    f".{ANCHOR_CLASS}:target{{"
    "background-color:var(--md-typeset-mark-color,rgba(255,235,59,.5));"
    "border-radius:.1rem;"
    "box-decoration-break:clone;-webkit-box-decoration-break:clone}"
    "</style>"
)

# Elements whose start or end separates one run of prose from the next.
# @req pi7rhx p, li, and blockquote each start a new run of visible text
# @req mmwwtt code, a, em, and strong are not listed, so their text joins the run
_BLOCKS = frozenset(
    {
        "address",
        "article",
        "aside",
        "blockquote",
        "body",
        "dd",
        "details",
        "div",
        "dl",
        "dt",
        "fieldset",
        "figcaption",
        "figure",
        "footer",
        "form",
        "header",
        "hr",
        "html",
        "li",
        "main",
        "ol",
        "p",
        "section",
        "summary",
        "ul",
    }
)
# Elements whose text is never a requirement sentence.
# @req loywhn headings, pre, table, nav, head, script, and style are listed here
_SKIP = frozenset(
    {
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "head",
        "nav",
        "noscript",
        "pre",
        "script",
        "style",
        "svg",
        "table",
        "template",
        "textarea",
        "title",
    }
)
# Classes Python-Markdown and Material give to markup that is not prose.
_SKIP_CLASSES = frozenset({"footnote-ref", "footnote-backref", "headerlink"})
_VOID = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "source",
        "track",
        "wbr",
    }
)
_NEWLINE = re.compile("\n")
_WHITESPACE = re.compile(r"\s+")


@dataclass(slots=True)
class _Element:
    tag: str
    start: int
    skip: bool
    end: int | None = None


@dataclass(slots=True)
class _Run:
    """Contiguous visible text inside one block, mapped back to the source."""

    chars: list[str] = field(default_factory=list)
    starts: list[int] = field(default_factory=list)
    ends: list[int] = field(default_factory=list)
    stacks: list[tuple[int, ...]] = field(default_factory=list)

    def add(self, text: str, start: int, end: int, stack: tuple[int, ...]) -> None:
        for character in text:
            self.chars.append(character)
            self.starts.append(start)
            self.ends.append(end)
            self.stacks.append(stack)

    def add_raw(self, text: str, start: int, stack: tuple[int, ...]) -> None:
        for index, character in enumerate(text):
            self.chars.append(character)
            self.starts.append(start + index)
            self.ends.append(start + index + 1)
            self.stacks.append(stack)


class _Tokenizer(HTMLParser):
    """Record every parser event with its offset in the source."""

    def __init__(self, source: str) -> None:
        super().__init__(convert_charrefs=False)
        self._line_starts = [0] + [m.end() for m in _NEWLINE.finditer(source)]
        self.events: list[tuple[str, int, Any]] = []

    def _offset(self) -> int:
        line, column = self.getpos()
        return self._line_starts[line - 1] + column

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.events.append(("start", self._offset(), (tag, attrs)))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.events.append(("void", self._offset(), (tag, attrs)))

    def handle_endtag(self, tag: str) -> None:
        self.events.append(("end", self._offset(), tag))

    def handle_data(self, data: str) -> None:
        self.events.append(("data", self._offset(), data))

    def handle_entityref(self, name: str) -> None:
        self.events.append(("entity", self._offset(), name))

    def handle_charref(self, name: str) -> None:
        self.events.append(("entity", self._offset(), name))

    def handle_comment(self, data: str) -> None:
        self.events.append(("other", self._offset(), None))

    def handle_decl(self, decl: str) -> None:
        self.events.append(("decl", self._offset(), None))

    def handle_pi(self, data: str) -> None:
        self.events.append(("other", self._offset(), None))

    def unknown_decl(self, data: str) -> None:
        self.events.append(("other", self._offset(), None))


@dataclass(slots=True)
class _Parsed:
    elements: list[_Element]
    runs: list[_Run]
    ids: dict[str, str]
    head_close: int | None
    decl_end: int | None


def _parse(source: str) -> _Parsed:
    tokenizer = _Tokenizer(source)
    tokenizer.feed(source)
    tokenizer.close()
    events = tokenizer.events
    elements: list[_Element] = []
    stack: list[int] = []
    runs: list[_Run] = []
    ids: dict[str, str] = {}
    current: _Run | None = None
    head_close: int | None = None
    decl_end: int | None = None
    for position, (kind, start, payload) in enumerate(events):
        end = events[position + 1][1] if position + 1 < len(events) else len(source)
        if kind in ("start", "void"):
            tag, attrs = payload
            values = {name: value or "" for name, value in attrs}
            if "id" in values:
                ids.setdefault(values["id"], values.get("class", ""))
            if tag in _BLOCKS or tag in _SKIP:
                current = None
            if tag == "br":
                if current is not None:
                    current.add("\n", start, end, tuple(stack))
                continue
            if kind == "void" or tag in _VOID:
                continue
            classes = set(values.get("class", "").split())
            skip = tag in _SKIP or bool(classes & _SKIP_CLASSES)
            elements.append(_Element(tag, start, skip))
            stack.append(len(elements) - 1)
        elif kind == "end":
            for depth in range(len(stack) - 1, -1, -1):
                element = elements[stack[depth]]
                if element.tag == payload:
                    element.end = end
                    del stack[depth:]
                    break
            if payload == "head" and head_close is None:
                head_close = start
            if payload in _BLOCKS or payload in _SKIP:
                current = None
        elif kind in ("data", "entity"):
            if any(elements[index].skip for index in stack):
                continue  # @req loywhn text under a skipped element is never read
            if current is None:
                current = _Run()
                runs.append(current)
            raw = source[start:end]
            if kind == "data" and raw == payload:
                current.add_raw(raw, start, tuple(stack))
            else:
                current.add(html.unescape(raw), start, end, tuple(stack))
        elif kind == "decl" and decl_end is None:
            decl_end = end
    return _Parsed(elements, runs, ids, head_close, decl_end)


def _compact_map(text: str) -> tuple[str, list[int]]:
    """Normalize text without whitespace and map each character to its origin."""
    out: list[str] = []
    origin: list[int] = []
    for index, character in enumerate(text):
        for piece in normalize(character).translate(_QUOTE_FOLDS):
            if not piece.isspace():
                out.append(piece)
                origin.append(index)
    return "".join(out), origin


def _isolated(text: str, first: int, last: int) -> bool:
    """Return whether text[first:last] does not cut a word at either end."""
    before = first == 0 or not text[first - 1].isalnum()
    after = last == len(text) or not text[last].isalnum()
    return before and after


@dataclass(slots=True)
class PageResult:
    """What req anchor did to one page."""

    path: str
    anchors: list[str]
    inserted: int
    changed: bool
    warnings: list[str]


@dataclass(frozen=True, slots=True)
class Wanted:
    """One live requirement to anchor."""

    identifier: str
    statement: str
    line: int


def anchor_html(
    source: str,
    wanted: dict[str, Wanted],
    prefix: str | None,
    *,
    style: bool = True,
    display: str = "page",
) -> tuple[str, PageResult]:
    """Return the page with requirement anchors inserted, and what was done."""
    parsed = _parse(source)
    warnings: list[str] = []
    located: list[str] = []
    remaining: dict[str, Wanted] = {}
    for identifier, item in wanted.items():
        classes = parsed.ids.get(identifier)
        if classes is None:
            remaining[identifier] = item
        elif ANCHOR_CLASS in classes.split():
            # @req s74qaq an earlier run's span counts as located, so none is added
            located.append(identifier)
        else:
            # @req 6iu5js the id is taken by another element, so it is never inserted
            warnings.append(
                f"{display} already has an element with id {identifier}; "
                "no anchor was inserted."
            )
    chosen: list[tuple[int, int, str]] = []

    def place(run: _Run, first: int, last: int, identifier: str) -> bool:
        raw_start = run.starts[first]
        raw_end = run.ends[last - 1]
        # @req nj3fja open elements shared by both ends are kept; the rest widen
        # the range to the start tag or end tag of the outermost unshared element
        opening = run.stacks[first]
        closing = run.stacks[last - 1]
        shared = 0
        while (
            shared < len(opening)
            and shared < len(closing)
            and opening[shared] == closing[shared]
        ):
            shared += 1
        if len(opening) > shared:
            raw_start = parsed.elements[opening[shared]].start  # @req nj3fja
        if len(closing) > shared:
            element_end = parsed.elements[closing[shared]].end
            if element_end is None:
                return False
            raw_end = element_end  # @req nj3fja end after that element's end tag
        for start, end, other in chosen:
            # @req bdgg2j an overlapping range is refused, so the id stays remaining
            if raw_start < end and start < raw_end:
                warnings.append(
                    f"{display}: {identifier} overlaps the anchor for {other} "
                    "and was not anchored."
                )
                return False
        chosen.append((raw_start, raw_end, identifier))
        return True

    for run in parsed.runs:
        if not remaining:
            break
        text = "".join(run.chars)
        # @req pi7rhx the same splitter that cuts specification prose into sentences
        for sentence, offset in _split_sentences(text):
            first = offset + len(sentence) - len(sentence.lstrip())
            last = offset + len(sentence.rstrip())
            if last <= first:
                continue
            normalized = normalize(text[first:last])
            # @req 33f5aq the sentence's own id, derived like a spec id, picks it
            identifier = qualify(requirement_id(normalized), prefix)
            # @req adceo3 remaining drops the id once placed, so only the first wins
            if identifier in remaining and place(run, first, last, identifier):
                del remaining[identifier]
    for run in parsed.runs:
        if not remaining:
            break
        text = "".join(run.chars)
        compact, origin = _compact_map(text)
        for identifier in list(remaining):
            # @req dxywic whitespace is dropped from the statement and the page text
            statement = _WHITESPACE.sub("", remaining[identifier].statement)
            index = compact.find(statement)
            if index < 0 or not statement:
                continue
            first, last = origin[index], origin[index + len(statement) - 1] + 1
            # @req dxywic _isolated refuses a match that starts or ends inside a word
            if _isolated(text, first, last) and place(run, first, last, identifier):
                del remaining[identifier]
    insertions: list[tuple[int, int, str]] = []
    for start, end, identifier in chosen:
        # @req adceo3 a span whose id is the requirement id and class is reqchk-req
        opening_tag = f'<span class="{ANCHOR_CLASS}" id="{identifier}">'
        insertions.append((start, 1, opening_tag))
        insertions.append((end, 0, "</span>"))
    # @req egme5k one style per anchored page, skipped by --no-style
    # @req s74qaq the style id already present means a re-run adds no second copy
    if style and (chosen or located) and STYLE_ID not in parsed.ids:
        where = parsed.head_close
        if where is None:
            where = parsed.decl_end or 0
        insertions.append((where, -1, STYLE))
    insertions.sort(key=lambda item: (item[0], item[1]))
    pieces: list[str] = []
    cursor = 0
    for offset, _, text in insertions:
        # @req xfoang every source character is copied as-is between insertions
        pieces.append(source[cursor:offset])
        pieces.append(text)
        cursor = offset
    pieces.append(source[cursor:])
    output = "".join(pieces)
    order = {identifier: index for index, identifier in enumerate(wanted)}
    anchors = sorted(located + [item[2] for item in chosen], key=order.__getitem__)
    return output, PageResult(
        path=display,
        anchors=anchors,
        inserted=len(chosen),
        changed=output != source,
        warnings=warnings,
    )


def execute_anchor(
    *,
    site: Path,
    spec: Path,
    pages: tuple[Path, ...] = (),
    style: bool = True,
    output_format: str = "text",
    console: Console | None = None,
    error_console: Console | None = None,
    stdout: TextIO | None = None,
) -> int:
    """Anchor every live requirement in the built pages under the site directory."""
    output = console or Console(highlight=False)
    error = error_console or Console(stderr=True, highlight=False)
    sink = stdout or sys.stdout
    loaded = _read_specification(spec, error)
    if loaded is None:
        return 2  # @req n5set4 a missing or directory spec is reported, then exit 2
    text, spec_path = loaded
    front = _accept_front_matter(text, spec_path, error)
    if front is None:
        return 2
    wanted: dict[str, Wanted] = {}
    for sentence in extract_sentences(front.prose):
        # @req 7umfwe the same extraction, hash, and prefix that req check uses
        identifier = qualify(requirement_id(sentence.normalized), front.prefix)
        wanted.setdefault(
            identifier, Wanted(identifier, sentence.normalized, sentence.line)
        )
    if not site.exists():
        error.print(f"{site} does not exist.", highlight=False)
        return 2  # @req opsqsi a missing site directory exits 2
    if not site.is_dir():
        error.print(f"{site} is not a directory.", highlight=False)
        return 2  # @req opsqsi a site path that is a file exits 2
    root = site.resolve()
    targets: list[Path] = []
    for page in pages:
        target = (site / page).resolve()  # @req rorkl6 joined onto the site path
        if not target.is_relative_to(root):
            error.print(f"{page} is outside {site}.", highlight=False)
            return 2  # @req xz24zo a page that resolves outside the site exits 2
        if not target.is_file():
            error.print(f"{site / page} does not exist.", highlight=False)
            return 2  # @req xz24zo a missing page exits 2
        targets.append(target)
    if not pages:
        # @req cgawci every .html file at any depth, only when no --page is given
        # @req rorkl6 a --page list replaces this search, so only those pages are read
        targets = sorted(path for path in root.rglob("*.html") if path.is_file())
    results: list[PageResult] = []
    for target in targets:
        display = target.relative_to(root).as_posix()
        raw = target.read_bytes()
        try:
            source = raw.decode("utf-8")
        except UnicodeDecodeError:
            error.print(
                f"warning: {display} is not valid UTF-8 and was left unchanged.",
                highlight=False,
                soft_wrap=True,
            )
            continue  # @req aj5kpd warned, then skipped before any write
        updated, result = anchor_html(
            source, wanted, front.prefix, style=style, display=display
        )
        for message in result.warnings:
            error.print(f"warning: {message}", highlight=False, soft_wrap=True)
        # @req crcroq a page whose text came back identical is never written
        # @req 6enbhy targets are pages under the site root; nothing else is written
        if result.changed:
            target.write_bytes(updated.encode("utf-8"))
        results.append(result)
    found = {identifier for result in results for identifier in result.anchors}
    unlocated = [item for key, item in wanted.items() if key not in found]
    for item in unlocated:
        # @req dojnvr one stderr warning per unlocated id, naming the id
        error.print(
            f"warning: {item.identifier} was not found in any page "
            f"({spec_path}:{item.line}).",
            highlight=False,
            soft_wrap=True,
        )
    if output_format == "json":
        # @req nccw67 command, ok, requirements, anchored, pages, and unlocated
        payload = {
            "command": "anchor",
            "ok": not unlocated,  # @req msdbaw false when any id is unlocated
            "requirements": len(wanted),
            "anchored": len(found),
            "pages": [
                {
                    "path": result.path,
                    "anchors": result.anchors,
                    "inserted": result.inserted,
                }
                for result in results
                if result.anchors
            ],
            "unlocated": [
                {"id": item.identifier, "statement": item.statement, "line": item.line}
                for item in unlocated
            ],
        }
        json.dump(payload, sink, indent=2, ensure_ascii=False)
        sink.write("\n")
    else:
        for result in results:
            if result.anchors:
                output.print(
                    f"{result.path}: {len(result.anchors)} anchors, "
                    f"{result.inserted} inserted",
                    highlight=False,
                )
        # @req e3mwzz the last line is anchored count of live count
        output.print(
            f"{len(found)} of {len(wanted)} requirements anchored.", highlight=False
        )
    # @req m3z2gv an unlocated requirement fails the run with exit 1
    # @req oxk5b5 no unlocated requirement leaves the exit at 0
    return 1 if unlocated else 0
