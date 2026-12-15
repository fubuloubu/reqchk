"""Extract requirement sentences from a Markdown specification."""

import re
from dataclasses import dataclass

from reqchk.identify import keywords_in, normalize

_ATX = re.compile(r"^( {0,3})(#{1,6})(?:[ \t]+(.*))?$")
_FENCE = re.compile(r"^( {0,3})(`{3,}|~{3,})(.*)$")
_LIST = re.compile(r"^( {0,3})([-*+]|\d+[.)])[ \t]+(.*)$")
_QUOTE = re.compile(r"^( {0,3})>(.*)$")
_FOOTNOTE = re.compile(r"^ {0,3}\[\^[^\]]+\]:")
_HTML = re.compile(r"^ {0,3}</?[A-Za-z!]")
_IGNORE_MARKER = "<!-- reqchk: ignore -->"
_TABLE = re.compile(r"^ {0,3}\|")
_SETEXT = re.compile(r"^ {0,3}(?:=+|-+)[ \t]*$")
_IMAGE = re.compile(r"!\[[^\]]*\](?:\([^)]*\)|\[[^\]]*\])")
_LINK = re.compile(r"\[([^\]]*)\](?:\([^)]*\)|\[[^\]]*\])")
_AUTOLINK = re.compile(r"<(https?://[^>\s]+)>")
_HTML_TAG = re.compile(r"</?[A-Za-z][^>\n]*>")
_FOOTNOTE_MARK = re.compile(r"\[\^[^\]]+\]")
_STRONG = re.compile(r"\*\*(.+?)\*\*|__(.+?)__", re.DOTALL)
_EMPHASIS_STAR = re.compile(r"(?<!\w)\*(?!\s)(.+?)(?<!\s)\*(?!\w)", re.DOTALL)
_EMPHASIS_UNDER = re.compile(r"(?<!\w)_(?!\s)(.+?)(?<!\s)_(?!\w)", re.DOTALL)


@dataclass(frozen=True, slots=True)
class Sentence:
    """One requirement sentence from the working copy of a specification."""

    normalized: str
    keywords: tuple[str, ...]
    section: str
    line: int


@dataclass(frozen=True, slots=True)
class _Block:
    text: str
    line: int
    section: str


def extract_sentences(text: str) -> list[Sentence]:
    """Return requirement sentences in document order."""
    sentences: list[Sentence] = []
    for block in _prose_blocks(text.splitlines()):
        stripped = strip_markup(block.text)
        # @req g6zhbd the block is split into sentences before keywords are read
        for sentence, offset in _split_sentences(stripped):
            # @req q5q3ny store the normalized sentence; the id is hashed from it
            normalized = normalize(sentence)
            if not normalized:
                continue
            keywords = keywords_in(normalized)
            if not keywords:
                continue
            line = block.line + stripped.count("\n", 0, offset)
            # @req cepyvf one Sentence for this sentence, however many keywords
            sentences.append(Sentence(normalized, tuple(keywords), block.section, line))
    return sentences


def strip_markup(text: str) -> str:
    """Return the words a reader sees, without Markdown markup."""
    # @req t3m37k drop an image, including the alternative text inside it
    text = _IMAGE.sub("", text)
    # @req uz35vr group 1 is the visible label and stays in the prose
    # @req reymj5 the destination in parentheses or brackets is not substituted
    text = _LINK.sub(r"\1", text)
    text = _AUTOLINK.sub(r"\1", text)
    text = _HTML_TAG.sub("", text)
    text = _FOOTNOTE_MARK.sub("", text)
    # @req pbgws3 backtick characters are deleted
    # @req yblgoq the words that sat between those backticks remain
    text = text.replace("`", "")
    previous = None
    while previous != text:
        previous = text
        # @req pbgws3 emphasis markers are replaced by the words they wrap
        # @req yblgoq the wrapped words are the text that remains
        text = _STRONG.sub(lambda match: match.group(1) or match.group(2), text)
        text = _EMPHASIS_STAR.sub(r"\1", text)
        text = _EMPHASIS_UNDER.sub(r"\1", text)
    return text


def _split_sentences(text: str) -> list[tuple[str, int]]:
    parts: list[tuple[str, int]] = []
    start = 0
    index = 0
    length = len(text)
    while index < length:
        character = text[index]
        if character in ".!?":
            between_digits = (
                character == "."
                and index > 0
                and index + 1 < length
                and text[index - 1].isdigit()
                and text[index + 1].isdigit()
            )
            if between_digits:
                # @req yhi4n4 digits on both sides keep this period in the sentence
                index += 1
                continue
            rest = text[index + 1 :]
            # @req 7nlsmk .!? with nothing after it ends the sentence
            # @req qhxydj whitespace and an uppercase letter after .!? ends it
            # @req uvtce3 no abbreviation exception, so "e.g." can end here
            if rest == "" or re.match(r"\s+[A-Z]", rest):
                parts.append((text[start : index + 1], start))
                next_index = index + 1
                while next_index < length and text[next_index].isspace():
                    next_index += 1
                start = next_index
                index = next_index
                continue
        index += 1
    if start < length and text[start:].strip():
        parts.append((text[start:], start))
    return parts


def _prose_blocks(lines: list[str]) -> list[_Block]:
    blocks: list[_Block] = []
    stack: list[tuple[int, str]] = []
    index = 0
    count = len(lines)
    skip_next = False
    while index < count:
        line = lines[index]
        if not line.strip():
            index += 1
            continue
        if _is_ignore_marker(line):
            # @req jfjjf5 this check runs before the raw-HTML branch
            # @req 52lrwc the marker line itself is not appended as prose
            skip_next = True
            index += 1
            continue
        if _is_thematic(line):
            skip_next = False  # @req bshm3z a break cancels a pending ignore
            index += 1
            continue
        if _is_fence(line):
            # @req t3m37k skip a fenced block
            skip_next = False  # @req bshm3z a fence cancels a pending ignore
            index = _skip_fence(lines, index)
            continue
        if _FOOTNOTE.match(line):
            # @req t3m37k skip a footnote
            skip_next = False  # @req bshm3z a footnote cancels a pending ignore
            index = _skip_footnote(lines, index)
            continue
        if _HTML.match(line):
            # @req bshm3z this is not an ignore marker, so a pending skip ends
            # @req btp2zt a later paragraph after a blank line is still collected
            skip_next = False
            # @req t3m37k skip a raw HTML block through the following lines
            # @req cumqjl the following non-blank lines are swallowed too
            index += 1
            while index < count and lines[index].strip():
                index += 1
            continue
        if _TABLE.match(line):
            skip_next = False  # @req bshm3z a table cancels a pending ignore
            # @req t3m37k skip a table
            while index < count and _TABLE.match(lines[index]):
                index += 1
            continue
        heading = _ATX.match(line)
        if heading:
            skip_next = False  # @req bshm3z a heading cancels a pending ignore
            # @req t3m37k a heading updates the section and is not prose
            _push_heading(stack, len(heading.group(2)), heading.group(3) or "")
            index += 1
            continue
        if line.startswith("    ") or line.startswith("\t"):
            # @req bshm3z indented code cancels a pending ignore
            skip_next = False
            # @req t3m37k skip an indented code block
            index = _skip_indented_code(lines, index)
            continue
        if _QUOTE.match(line):
            quote, start, index = _collect_quote(lines, index)
            if skip_next:
                # @req ubyspn blanks between the marker and this quote did not cancel
                # @req ro6kkt the quotation is not turned into a requirement
                # @req pcgzq5 no specification location is stored for it
                # @req phhwjb the flag clears, so only this block is skipped
                # @req az7p5t dropping it does not record a skipped file
                skip_next = False
                continue
            if quote.strip():
                # @req bnstl4 collect this quotation in document order
                blocks.append(_Block(quote, start + 1, _section(stack)))
            continue
        if _LIST.match(line):
            item, start, index = _collect_list_item(lines, index)
            if skip_next:
                # @req ubyspn blanks between the marker and this item did not cancel
                # @req ro6kkt the list item is not turned into a requirement
                # @req pcgzq5 no specification location is stored for it
                # @req phhwjb the flag clears, so only this block is skipped
                # @req az7p5t dropping it does not record a skipped file
                skip_next = False
                continue
            # @req bnstl4 collect this list item in document order
            blocks.append(_Block(item, start + 1, _section(stack)))
            continue
        if index + 1 < count and _is_setext(lines[index + 1]) and line.strip():
            # @req bshm3z a setext heading cancels a pending ignore
            skip_next = False
            level = 1 if lines[index + 1].strip().startswith("=") else 2
            _push_heading(stack, level, line.strip())
            index += 2
            continue
        paragraph, start, index = _collect_paragraph(lines, index)
        if skip_next:
            # @req ubyspn blanks between the marker and this paragraph did not cancel
            # @req ro6kkt the paragraph is not turned into a requirement
            # @req pcgzq5 no specification location is stored for it
            # @req phhwjb the flag clears, so only this block is skipped
            # @req az7p5t dropping it does not record a skipped file
            skip_next = False
            continue
        # @req bnstl4 collect this paragraph in document order
        blocks.append(_Block(paragraph, start + 1, _section(stack)))
    return blocks


def _collect_paragraph(lines: list[str], index: int) -> tuple[str, int, int]:
    start = index
    collected = [lines[index].strip()]
    index += 1
    while (
        index < len(lines) and lines[index].strip() and not _is_boundary(lines[index])
    ):
        collected.append(lines[index].strip())
        index += 1
    return "\n".join(collected), start, index


def _collect_list_item(lines: list[str], index: int) -> tuple[str, int, int]:
    match = _LIST.match(lines[index])
    assert match is not None
    collected = [match.group(3).strip()]
    start = index
    index += 1
    while index < len(lines):
        current = lines[index]
        if not current.strip() or _is_boundary(current) or _LIST.match(current):
            break
        collected.append(current.strip())
        index += 1
    return "\n".join(collected), start, index


def _collect_quote(lines: list[str], index: int) -> tuple[str, int, int]:
    collected: list[str] = []
    start = index
    while index < len(lines):
        match = _QUOTE.match(lines[index])
        if not match:
            break
        body = match.group(2)
        if body.startswith(" "):
            body = body[1:]
        if _ATX.match(body):
            collected.append("")
            index += 1
            continue
        collected.append(body)
        index += 1
    return "\n".join(collected), start, index


def _skip_fence(lines: list[str], index: int) -> int:
    opening = _FENCE.match(lines[index])
    assert opening is not None
    marker = opening.group(2)
    index += 1
    while index < len(lines):
        closing = _FENCE.match(lines[index])
        if (
            closing
            and closing.group(2)[0] == marker[0]
            and len(closing.group(2)) >= len(marker)
            and not closing.group(3).strip()
        ):
            return index + 1
        index += 1
    return index


def _skip_footnote(lines: list[str], index: int) -> int:
    index += 1
    while index < len(lines) and (
        lines[index].startswith("    ") or lines[index].startswith("\t")
    ):
        index += 1
    return index


def _skip_indented_code(lines: list[str], index: int) -> int:
    index += 1
    while index < len(lines):
        current = lines[index]
        if current.startswith("    ") or current.startswith("\t"):
            index += 1
            continue
        if not current.strip() and index + 1 < len(lines):
            nxt = lines[index + 1]
            if nxt.startswith("    ") or nxt.startswith("\t"):
                index += 1
                continue
        break
    return index


def _push_heading(stack: list[tuple[int, str]], level: int, title: str) -> None:
    while stack and stack[-1][0] >= level:
        stack.pop()
    cleaned = re.sub(r"[ \t]+#+\s*$", "", title).strip()
    stack.append((level, cleaned))


def _section(stack: list[tuple[int, str]]) -> str:
    # @req fnw6uy outermost-first titles joined with " > "
    # @req 3rxsge an empty stack joins to ""
    return " > ".join(title for _, title in stack)


def _is_ignore_marker(line: str) -> bool:
    """Return whether ``line`` is an ignore marker."""
    trimmed = line.rstrip(" \t")
    leading = len(trimmed) - len(trimmed.lstrip(" "))
    if leading > 3:
        return False  # @req pcbkoq four spaces of indent is not the marker
    # @req pcbkoq the remainder is exactly the ignore comment
    return trimmed[leading:] == _IGNORE_MARKER


def _is_fence(line: str) -> bool:
    return _FENCE.match(line) is not None


def _is_setext(line: str) -> bool:
    stripped = line.strip()
    return (
        len(stripped) >= 3
        and _SETEXT.fullmatch(line) is not None
        and len(set(stripped)) == 1
    )


def _is_thematic(line: str) -> bool:
    compact = line.strip().replace(" ", "").replace("\t", "")
    return len(compact) >= 3 and len(set(compact)) == 1 and compact[0] in "-*_"


def _is_boundary(line: str) -> bool:
    # @req 52lrwc an ignore marker ends the paragraph, so it stays out of the prose
    return bool(
        _is_ignore_marker(line)
        or _is_thematic(line)
        or _is_setext(line)
        or _is_fence(line)
        or _ATX.match(line)
        or _QUOTE.match(line)
        or _FOOTNOTE.match(line)
        or _HTML.match(line)
        or _TABLE.match(line)
        or line.startswith("    ")
        or line.startswith("\t")
    )
