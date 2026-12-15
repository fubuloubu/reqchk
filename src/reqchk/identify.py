"""Normalize requirement statements and derive their identifiers."""

import base64
import hashlib
import re
import unicodedata

# @req 4uey6b this tuple is the RFC 2119/8174 set and nothing else is added
# @req zaqoke keyword_spans matches only these phrases, the RFC reading
# Longer phrases come first so they win when two keywords start together.
KEYWORDS: tuple[str, ...] = (
    "NOT RECOMMENDED",
    "SHOULD NOT",
    "SHALL NOT",
    "MUST NOT",
    "RECOMMENDED",
    "REQUIRED",
    "OPTIONAL",
    "SHOULD",
    "SHALL",
    "MUST",
    "MAY",
)

_QUOTE_FOLDS = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201a": "'",
        "\u201b": "'",
        "\u2032": "'",
        "\u02bc": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u201e": '"',
        "\u201f": '"',
        "\u00ab": '"',
        "\u00bb": '"',
        "\u2039": "'",
        "\u203a": "'",
        "\u2010": "-",
        "\u2011": "-",
        "\u2012": "-",
        "\u2013": "-",
        "\u2014": "-",
        "\u2015": "-",
        "\u2212": "-",
    }
)
_WHITESPACE = re.compile(r"\s+")
_ID_ALPHABET = re.compile(r"[a-z2-7]{6}")


def normalize(text: str) -> str:
    """Return the identity-bearing form of a statement."""
    # @req qiu4ba NFKC maps compatibility equivalents onto one character sequence
    # @req r5dyqn _QUOTE_FOLDS turns curly apostrophes and quotes into ASCII
    # @req klqyds _QUOTE_FOLDS turns typographic dashes into ASCII -
    folded = unicodedata.normalize("NFKC", text).translate(_QUOTE_FOLDS)
    # @req zojzlv \s+ collapses every whitespace run, including line breaks
    # @req hwprq7 strip drops whitespace left at either end
    # @req 3s3dxj none of these rewrites changes letter case
    # @req nesqv6 punctuation other than those folds is left in the result
    # @req 6u2h23 a different word, case, or leftover mark stays different
    return _WHITESPACE.sub(" ", folded).strip()


def keywords_in(text: str) -> list[str]:
    """Return normative keywords in ``text``, in order, longest phrase first."""
    # @req pcydhu spans are already left to right, after the longer phrase won
    return [text[start:end] for start, end in keyword_spans(text)]


def keyword_spans(text: str) -> list[tuple[int, int]]:
    """Return the spans of normative keywords in ``text``, longest phrase first."""
    spans: list[tuple[int, int]] = []
    index = 0
    length = len(text)
    while index < length:
        # @req y7p5z7 KEYWORDS is longest-first, so the first hit at this index wins
        for keyword in KEYWORDS:
            end = index + len(keyword)
            # @req gn2fdt startswith uses the uppercase spelling, so case must match
            # @req ja6ctn _bounded rejects a hit that sits inside a longer word
            if text.startswith(keyword, index) and _bounded(text, index, end):
                spans.append((index, end))
                index = end
                break
        else:
            index += 1
    return spans


def requirement_id(normalized: str) -> str:
    """Return the 6-character identifier for a normalized statement."""
    # @req eaiknh the hash input is this normalized statement and nothing else
    # @req pqysen the section path is not an argument and is not hashed
    # @req yvamkj the same normalized bytes keep this id under any heading
    # @req l7ib7u sha256 of those UTF-8 bytes does not depend on the machine
    digest = hashlib.sha256(normalized.encode("utf-8")).digest()
    encoded = base64.b32encode(digest).decode("ascii").lower()
    # @req 4usdwz first 6 chars of that lowercase base32; padding is past them
    return encoded[:6]


def is_identifier(token: str) -> bool:
    """Return whether ``token`` is a well-formed requirement identifier."""
    # @req scmn7n fullmatch accepts only a-z and 2-7 across the whole token
    return _ID_ALPHABET.fullmatch(token) is not None


def qualify(derived: str, prefix: str | None) -> str:
    """Join a document prefix in front of a derived identifier."""
    if prefix is None:
        # @req rtp45h no prefix, so the derived identifier is used as-is
        return derived
    # @req gpbb2s derived is still the hash; the prefix is only joined in front
    # @req 7lasec the live form is the prefix, a hyphen, then the hash
    # @req u24rbv callers store this string as the requirement id
    return f"{prefix}-{derived}"


def is_qualified(token: str, prefix: str) -> bool:
    """Return whether ``token`` is ``prefix``, a hyphen, and a derived identifier."""
    head, separator, tail = token.partition("-")
    # @req rq4lnx head == prefix keeps the prefix's case
    # @req zytt3r the token is prefix, hyphen, and a 6-character identifier
    # @req sngjgm a token that fails this is not a well-formed reference
    # @req equod6 a bare derived id has no hyphen, so it fails
    return bool(separator) and head == prefix and is_identifier(tail)


def _bounded(text: str, start: int, end: int) -> bool:
    before = start == 0 or not _is_word(text[start - 1])
    after = end == len(text) or not _is_word(text[end])
    return before and after


def _is_word(character: str) -> bool:
    return character.isalnum() or character == "_"
