# req

`req` is a requirements traceability tool for spec-driven development. It reads one Markdown specification, the source tree, and the test tree, and it reports how requirement identifiers line up across the three.

The requirement catalog for this tool is [SPECIFICATION.md](SPECIFICATION.md). That file is the normative behavior. This page is the background, the design choices, and how to run the tool.

## Background

A specification, the source that is supposed to carry it out, and the tests that are supposed to check it drift apart as the wording changes. `req` makes that drift visible.

Each requirement is one sentence that uses RFC 2119 wording. Its identifier is derived from that wording. When the sentence changes, the identifier changes. A source or test comment that still carries the old identifier is the signal to re-read that code against the new sentence and then update or remove the reference.

The tool records those citations. It tells you where a requirement is referenced, where a reference is missing, and where a reference names an identifier the specification no longer contains. Judging whether the cited code actually satisfies the sentence stays with the reader.

A normal edit loop is:

1. Change the specification.
2. Run `req drift` to see which requirements appeared or disappeared, and which source and tests still cite the old wording.
3. Update the implementation and the tests, including their `@req` references.
4. Run `req drift` again until the remaining work is clear.
5. Run `req check` to see the whole tree: every live requirement against `src/` and `tests/`.

`req list` prints the catalog when you want to read or sort it.

## Design choices

References are text markers, usually in a comment. The marker defaults to `@req` plus the identifier. A project that cannot use that spelling, such as a Solidity or Vyper project whose NatSpec comments already own `@` tags, sets another marker in `.reqchk.toml`. That file can also name the source and test folders, for example `contracts/` and `test/`, and list paths to leave out of the search, which is how fixture projects and generated trees stay out of the catalog. When the file does not name those folders, the search looks at file text under `src/` and `tests/`. `--src` and `--tests` replace the folders for one run. The search does not parse the language, so the marker is found inside line comments, block comments, and docstrings of whatever shape the file uses. Language parsing and rewriting tags are outside the tool.

The identifier comes from the normalized sentence, so moving a requirement under another heading keeps the same identifier. Whitespace, typographic quotes, and markup that does not change the words fold away before the identifier is derived. A change to a word, to letter case, or to remaining punctuation produces a new identifier. The specification fixes the identifier shape and requires a cryptographic hash. The hash function, the Markdown parser, and the internal layout of the program are implementation choices.

Drift compares the specification committed at `HEAD` with the copy on disk, including edits that are staged and edits that are not. Source and test references are read from disk as well, so the report shows the work still left after you start updating code. A wording change is reported as one removed identifier and one added identifier. Drift can list up to three similar new sentences as review candidates. It keeps them as separate requirements, because a small edit is often the whole change in obligation.

`req check` and `req list` read the working copy only. They are the current catalog and the current gaps. `req drift` is the delta of the specification itself.

## Dogfooding

`SPECIFICATION.md` is written in the same form `req` extracts. The requirements in that file are the requirements of this tool, so implementing `req` is dogfooding: the tool's own specification is a catalog it can check, list, and diff.

This repository is also one of the integration test cases. That case runs `req` against this project, with `SPECIFICATION.md`, `src/`, and `tests/` as they stand here, and shows that the tool works on a real project.

## Installation

The package requires Python 3.13 or newer.

```bash
uv sync
```

## Usage

The command is `req`. Paths default to `SPECIFICATION.md`, `src/`, and `tests/`, resolved from the current directory. A `.reqchk.toml` file in that directory can set the marker, the source folder, the test folder, and paths to ignore. `--format json` selects the machine-readable report. Text is the default.

```toml
marker = "req:"
source = "contracts"
tests = "test"
ignore = ["tests/fixtures"]
```

```bash
req list
req list --gaps
req list --section Commands
req list --keyword MUST
req list --sort status
req list --location
req list --skipped
req check
req check --section "Requirements > req check"
req check --keyword MUST
req check --ignore tests/fixtures
req check --marker req:
req check --src contracts --tests test
req drift
```

Two sample projects show the marker in other file shapes. Run each from its own directory:

```bash
cd tests/integration/comment_forms && req check
cd tests/integration/natspec && req check
```

`req check` exits 0 when every selected requirement is referenced from source and from tests and every reference in that selection names a live requirement. A duplicate statement is reported and does not by itself fail the check. `req drift` exits 0 when every added or removed requirement is already reflected in the working tree. Both commands still print the report when they exit 1. Exit 2 means the tool could not run.

Behavior for each command, including exit status, finding categories, and the JSON fields, is specified in [SPECIFICATION.md](SPECIFICATION.md).

### Wording change

The committed specification contains one sentence, and the working copy contains a revised sentence. Source and tests still cite the old identifier.

```markdown
# Before, committed (@req a1b2c3)
The length field MUST be validated before the body is read.

# After, working copy (@req d4e5f6)
The length field MUST be validated before the body is parsed.

# src/parse.py
# @req a1b2c3 Check the length first before reading it

# tests/test_parse.py
# @req a1b2c3 Make sure the length is checked before reading it
```

`req drift` reports the old identifier as removed and still referenced, and the new identifier as added and not yet referenced. The removed finding lists the new sentence as a review candidate. `req check`, which reads only the working copy, reports the old identifier as an unknown reference and the new identifier as missing a source reference and a test reference.

Your goal is therefore to take the output that `req drift` gives you and determine what, if any, changes are required to the source and/or tests to align with the changed language of the requirement itself. After you've done that, you signify that the new change has been aligned by updating the references to the new requirement ID of the changed text:

```markdown
# src/parse.py
# @req d4e5f6 Check the length first before parsing it

# tests/test_parse.py
# @req d4e5f6 Make sure the length is checked before parsing it
```
