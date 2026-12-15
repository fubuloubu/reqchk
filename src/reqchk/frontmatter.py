"""Read an optional requirement prefix from YAML front matter."""

import re
from dataclasses import dataclass

import yaml
import yaml.resolver

_PREFIX_TEXT = re.compile(r"[A-Za-z][A-Za-z0-9]*")


@dataclass(frozen=True, slots=True)
class FrontMatter:
    """The prefix and the specification text with front matter blanked."""

    prefix: str | None
    prose: str
    error: str | None


class _RepeatedKey(Exception):
    """A YAML mapping used the same key twice."""

    def __init__(self, key: object) -> None:
        self.key = key
        super().__init__(str(key))


class _Loader(yaml.SafeLoader):
    """Safe YAML loader that rejects a repeated mapping key."""


def _construct_mapping(
    loader: yaml.SafeLoader, node: yaml.MappingNode
) -> dict[object, object]:
    mapping: dict[object, object] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=True)
        if key in mapping:
            raise _RepeatedKey(key)
        mapping[key] = loader.construct_object(value_node, deep=True)
    return mapping


_Loader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping
)


def load_front_matter(text: str, display: str) -> FrontMatter:
    """Return the prefix and the prose for one specification."""
    split = _split_front_matter(text)
    if split is None:
        # @req cejgsm no front matter leaves the prefix unset
        # @req rtp45h identifiers stay the derived form when no prefix is set
        return FrontMatter(None, text, None)
    body, prose = split
    try:
        loaded = yaml.load(body, _Loader)
    except _RepeatedKey as exc:
        # @req 25sbcn a repeated key, prefix or otherwise, is an error
        return FrontMatter(None, text, f"{display} key {exc.key} is repeated.")
    except yaml.YAMLError as exc:
        # @req mlkbir invalid YAML is an error the caller turns into exit 2
        return FrontMatter(
            None, text, f"{display} front matter is not valid YAML. {exc}"
        )
    if loaded is None:
        # @req cejgsm empty front matter leaves the prefix unset
        return FrontMatter(None, prose, None)
    if not isinstance(loaded, dict):
        # @req j2t4lm a sentence or a list between the fences is not a mapping
        return FrontMatter(None, text, f"{display} front matter is not a mapping.")
    if "prefix" not in loaded:
        # @req dhlowa keys other than prefix are ignored
        # @req cejgsm omitting prefix leaves identifiers unchanged
        return FrontMatter(None, prose, None)
    prefix, error = _prefix_value(loaded["prefix"], display)
    if error is not None:
        return FrontMatter(None, text, error)
    return FrontMatter(prefix, prose, None)


def _split_front_matter(text: str) -> tuple[str, str] | None:
    """Return `(yaml, prose)` when both fences are present.

    Prose keeps the front matter lines as blanks so later line numbers still
    name positions in the file.
    """
    lines = text.splitlines(keepends=True)
    if not lines or _line_text(lines[0]) != "---":
        return None  # @req ecojwc the file does not open with ---
    for index in range(1, len(lines)):
        if _line_text(lines[index]) != "---":
            continue
        body = "".join(lines[1:index])
        blanked: list[str] = []
        for line_index, line in enumerate(lines):
            if line_index <= index:
                # @req pdqrh2 blank the front matter so it is not collected as prose
                # @req r3ctr4 the blank keeps this line's place in the file
                blanked.append(_blank_line(line))
            else:
                blanked.append(line)
        # @req ecojwc both fences were exact --- lines
        return body, "".join(blanked)
    return None  # @req ecojwc no closing --- fence


def _prefix_value(value: object, display: str) -> tuple[str | None, str | None]:
    """Return `(prefix, error)` for one front-matter value."""
    if not isinstance(value, str):
        # @req jkhaml YAML booleans and numbers are not a string prefix
        return None, f"{display} key prefix is not a string."
    text = value.strip()
    if text == "":
        return None, "The prefix is empty."  # @req cheyhh
    if _PREFIX_TEXT.fullmatch(text) is None:
        # @req zohum4 the prefix must be a letter followed by letters and digits
        return (
            None,
            "The prefix must start with a letter and contain only letters and digits.",
        )
    return text, None  # @req 5oszg5 surrounding whitespace has been stripped


def _line_text(line: str) -> str:
    return line.rstrip("\r\n")


def _blank_line(line: str) -> str:
    if line.endswith("\r\n"):
        return "\r\n"
    if line.endswith("\n"):
        return "\n"
    return ""
