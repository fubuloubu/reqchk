# req

`req` is a requirements traceability tool for spec-driven development. It reads one Markdown specification, the source tree, and the test tree, and it reports how requirement identifiers line up across the three.

The requirement catalog for this tool is [SPECIFICATION.md](SPECIFICATION.md). That file is the normative behavior. This page is the background, the design choices, and how to run the tool.

## Background

A specification, the source that is supposed to carry it out, and the tests that are supposed to check it drift apart as the wording changes. `req` makes that drift visible.

Each requirement is one sentence that uses RFC 2119 wording. Its identifier is derived from that wording. When the sentence changes, the identifier changes. A source or test comment that still carries the old identifier is the signal to re-read that code against the new sentence and then update or remove the reference.

The tool records those citations. It tells you where a requirement is referenced, where a reference is missing, and where a reference names an identifier the specification no longer contains. Judging whether the cited code actually satisfies the sentence stays with the reader.

Each `@req` marker and the note after it is a small claim: this code is where and how that requirement is met. The note records the implementer's reasoning next to the code. A reviewer walks from the sentence to that line and can contest the claim when the code does something else. `req check` proves the citation is present and names a live requirement. Whether the claim is true is a reviewer's judgment, and a note on the line that does the work makes that judgment fast. Two citations in this repository sat in the wrong place until they were moved: the command name `req` was attached to the module entry point, and the sentence-boundary rules were attached to the function that calls the splitter.

A normal edit loop is:

1. Change the specification.
2. Run `req diff` to see which requirements were reworded, which identifiers disappeared, and which appeared, and which source and test lines still cite an old identifier.
3. Update the implementation and the tests, including their `@req` references.
4. Run `req diff` and update the links it still reports until it exits 0.
5. Run `req check` to see the whole tree: every live requirement against `src/` and `tests/`.

`req list` prints the catalog when you want to read or sort it.

## Design choices

References are text markers, usually in a comment. The marker defaults to `@req` plus the identifier. A project that cannot use that spelling, such as a Solidity or Vyper project whose NatSpec comments already own `@` tags, sets another marker in `.reqchk.toml`. That file can also name the source and test folders, for example `contracts/` and `test/`, and list paths to leave out of the search, which is how fixture projects and generated trees stay out of the catalog. When the file does not name those folders, the search looks at file text under `src/` and `tests/`. `--src` and `--tests` replace the folders for one run. The search does not parse the language, so the marker is found inside line comments, block comments, and docstrings of whatever shape the file uses. Language parsing and rewriting tags are outside the tool.

The identifier comes from the normalized sentence, so moving a requirement under another heading keeps the same identifier. Whitespace, typographic quotes, and markup that does not change the words fold away before the identifier is derived. A change to a word, to letter case, or to remaining punctuation produces a new identifier. The specification fixes the identifier shape and requires a cryptographic hash. The hash function, the Markdown parser, and the internal layout of the program are implementation choices.

A specification may set a prefix in YAML front matter. Reports and references then use that prefix, a hyphen, and the derived identifier, so `@req RQ-afhrbf` shows which document the requirement belongs to. The hash itself does not change. The prefix is case sensitive, starts with a letter, and otherwise contains only letters and digits. Other front-matter keys, such as `id` or `title`, are ignored. A repeated key, front matter that is not a mapping, invalid YAML, or a prefix that is not a string, is empty, or is outside that alphabet makes the command exit 2. A token that drops the prefix, or uses a different one, is a malformed reference and does not count as a citation. Without a prefix, identifiers and references stay as they are.

`req diff` compares the specification blob at `HEAD` with the file on disk, including edits that are staged and edits that are not. It lists requirements whose wording changed, then the identifiers that disappeared and the identifiers that appeared, and the source and test locations that reference them. A reword becomes one `changed` finding: the old identifier, an arrow, the new identifier, the new sentence, and every location that cites either identifier. A location that still cites the old identifier is marked stale, and a location that already cites the new identifier is left unmarked. Sentences that sit in the same replaced stretch of the diff can match on a smaller edit, because that stretch is already evidence that one replaced the other. A sentence that moved elsewhere in the file has to be a tiny edit before it is paired. Anything less stays a `removed` identifier and an `added` identifier. The report does not print similarity scores.

The comparison baseline is `HEAD` only. `req diff` does not compare other revisions, branches, or ranges, and it does not follow a renamed specification path. It does not rewrite identifiers, edit the specification to match the code, or decide whether the referenced code satisfies the sentence. It does not assign owners, priorities, or workflow states. Source and test references are read from the working tree. A git failure other than a missing path, such as a baseline that is not a file or is not valid UTF-8, stops the command before it writes a report.

`req check` and `req list` read the working copy only. They are the current catalog and the current gaps. `req diff` is the delta of the specification identifiers since `HEAD`.

## Dogfooding

`SPECIFICATION.md` is written in the same form `req` extracts. The requirements in that file are the requirements of this tool, so implementing `req` is dogfooding: the tool's own specification is a catalog it can check, list, and diff.

This repository is also one of the integration test cases. That case runs `req` against this project, with `SPECIFICATION.md`, `src/`, and `tests/` as they stand here, and shows that the tool works on a real project.

## Installation

The package requires Python 3.12 or newer. The command it installs is `req`.

```bash
uvx --from reqchk req
```

That runs the current release without leaving it installed. To put `req` on your path:

```bash
uv tool install reqchk
```

To work on this repository:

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

```markdown
---
prefix: RQ
---
```

With that prefix, a reference is `@req RQ-afhrbf`. Quote a prefix that YAML would read as a boolean, such as `prefix: "NO"`.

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
req diff
```

A line on its own that reads `<!-- reqchk: ignore -->` skips the next paragraph, list item, or block quotation. Blank lines may sit between the comment and that block. The line may have up to three leading spaces and trailing whitespace. The comment is HTML, so a rendered page leaves it out. The skipped block stays out of the catalog. `req list --skipped` still lists only files that are not valid UTF-8. Any other HTML comment stays raw HTML. When a blank line separates that comment from a paragraph, the paragraph is still read. A specification uses the marker to keep the usual RFC 2119 boilerplate out of the catalog:

```markdown
<!-- reqchk: ignore -->

The key words "MUST", "SHOULD", and "MAY" in this document are to be interpreted as described in RFC 2119.
```

Two sample projects show the marker in other file shapes. Run each from its own directory:

```bash
cd tests/integration/comment_forms && req check
cd tests/integration/natspec && req check
```

`req check` exits 0 when every selected requirement is referenced from source and from tests and every reference in that selection names a live requirement. A duplicate statement is reported with every location where it appears, and it fails the check, because a repeated requirement usually means the specification is not specific enough to implement and test. `req diff` exits 0 when every reported change is linked, including when the identifier set is unchanged. A reword is linked when source and tests cite the new identifier and nothing still cites the old one. An added requirement is linked when it has a source citation and a test citation. A removed requirement is linked when those citations are gone. The command exits 1 while a link is stale, missing, or left behind, and it still prints the report. Exit 2 means the tool could not run.

`req check` and `req diff` are separate pre-commit hooks. A project can install either hook, or both. A new project can use `req-check` alone. `req-diff` compares the specification with `HEAD`, so add it once that file is already committed and a commit should wait until the delta is linked.

`req-check` blocks the commit while a requirement is missing a source or test reference, or a reference names an identifier that is not live. Point the hook repository at this repository and pin the revision you want:

```yaml
repos:
  - repo: https://github.com/fubuloubu/reqchk
    rev: <revision>
    hooks:
      - id: req-check
```

`language: python` is how pre-commit installs this package and finds the `req` command. The hook runs once per commit on the whole tree, whatever language those files are written in. It passes no filenames.

Add `req-diff` as a second id under the same `hooks` list when you want the drift check too. `req diff` still lists every reword, addition, and removal. `ok=true` means those findings are already linked. A git hook that calls either command directly reads the files on disk, including staged and unstaged edits. pre-commit and prek stash unstaged edits before the hook runs, so the check covers the content of the commit.

This repository installs both checks with prek:

```bash
uv run prek install
```

That registers the pre-commit hook in this repository's git config. Git runs it on commit. The hook checks the staged snapshot, after prek stashes unstaged edits.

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

`req diff` reports that pair as one `changed` finding. The first identifier is the old one, then an arrow, then the new one, and the indented sentence is the new wording. Each location that still cites the old identifier is marked `stale`. A location that already cites the new identifier is not. `req check`, which reads only the working copy, reports the old identifier as an unknown reference until those citations move to the new identifier.

```text
changed a1b2c3 → d4e5f6
  The length field MUST be validated before the body is parsed.
  stale source src/parse.py:10
  stale test tests/test_parse.py:4

diff  ok=false  changed=1  added=0  removed=0  skipped_files=0
```

A replacement that is a different requirement stays two findings. Replacing "unaddressed MUST count the findings that are not addressed." with "added MUST count the findings whose category is added." is a different obligation in the same place, so the report does not pair them:

```text
removed m1n2o3
added p4q5r6

diff  ok=false  changed=0  added=1  removed=1  skipped_files=0
```

Your goal is to read the cited locations against the new sentence and decide what the code and tests should do. After you've done that, you signify that the new change has been aligned by updating the references to the new requirement ID:

```markdown
# src/parse.py
# @req d4e5f6 Check the length first before parsing it

# tests/test_parse.py
# @req d4e5f6 Make sure the length is checked before parsing it
```

`req diff` then lists those locations without `stale`.

### Anchors in built documentation

`req anchor` adds a deep link for each requirement to a site that a static site generator has already built. It reads the specification the same way `req check` does, finds each requirement sentence in the rendered HTML, and wraps it in `<span class="reqchk-req" id="IDENTIFIER">`. A link such as `https://fubuloubu.github.io/reqchk/SPECIFICATION/#fnw6uy` then scrolls to that sentence and highlights it. With a `prefix`, the anchor is the qualified identifier, such as `#RQ-afhrbf`.

```bash
zensical build --clean
req anchor site --page SPECIFICATION/index.html
```

[Zensical](https://zensical.org) has no post-build plugin hook yet, so the command runs as a second step after the build. Once Zensical supports post-build hooks, the same code can become a plugin. Nothing in `req anchor` is specific to Zensical. It reads any directory of HTML pages. Without `--page`, it reads every `.html` file under that directory.

A sentence is matched by its visible text, so code, links, and emphasis inside it are fine. A sentence that starts or ends inside an element is widened to that whole element, so the markup stays nested. Headings, code blocks, tables, navigation, scripts, and styles are skipped. A requirement that cannot be found is listed on standard error, and the command exits 1, so a docs build fails when the generated text no longer matches a requirement. The pages it did anchor are still written, and `--format json` reports `ok` as false and lists those requirements under `unlocated`. Running the command again leaves the pages unchanged.

By default, each anchored page gets one small `<style>` element that highlights the target sentence with `:target`. It uses the Material theme's mark color when the theme defines one. Pass `--no-style` and add the rule to the theme's extra CSS instead:

```css
.reqchk-req { scroll-margin-top: 4rem; }
.reqchk-req:target { background-color: var(--md-typeset-mark-color, rgba(255, 235, 59, 0.5)); }
```

Text that the site generator rewrites can no longer be matched, so leave Markdown extensions that change wording, such as smart symbols and automatic links, off the specification page. Typographic quotes and dashes are folded the same way as in the specification. When the generator drops spaces that the specification keeps, such as the spaces inside a code span, the command falls back to matching the statement with all whitespace removed.

## Agents

A project can hand the specification to an agent and keep the normative sentences under human control. This is a suggestion. The commands and the report fields are specified in [SPECIFICATION.md](SPECIFICATION.md). One such prompt is:

```text
Implement the behavior named by each requirement sentence. Add a test that fails if that behavior is removed, and cite that requirement's identifier from the implementing code and from the test. Leave the specification unchanged. If a sentence cannot be implemented, or it conflicts with another sentence, stop, quote the sentences, and wait for approval before changing any wording. `req check` passes when those citations are present and name live requirements. Keep working until prek passes.

Document where and how each requirement is met so a reviewer can check the work. A passing `req check` only shows that the citations exist. The goal is an accurate trail a reviewer can contest. Put each @req reference on the narrowest line or block that achieves the requirement, not in a stack of bare identifiers at the top of a function, unless the whole function is the implementation. Prefer a trailing end-of-line comment when one line achieves it. The note states the mechanism, what this code does that satisfies the sentence. A restatement of the sentence is not a note. Give each requirement its own note when one line covers several. In tests, put the reference on the assertion or the setup that proves the behavior. If no single spot clearly meets a requirement, say so in the pull request description rather than attaching the citation somewhere vague.
```

A reference records where and how a requirement is met, so a reviewer can contest the claim. The note states the mechanism. This is the shape to avoid, and the shape to write:

```python
# Bad
def normalize(text: str) -> str:
    # @req 3s3dxj
    # @req zojzlv
    folded = unicodedata.normalize("NFKC", text)
    return _WHITESPACE.sub(" ", folded).strip()


# Good
def normalize(text: str) -> str:
    folded = unicodedata.normalize("NFKC", text)  # @req qiu4ba compatibility fold
    return _WHITESPACE.sub(" ", folded).strip()  # @req zojzlv collapse whitespace
```

Put implementation context outside the specification, in the prompt or the project's other docs. `req check` lists the citation gaps: a requirement with no source reference, a requirement with no test reference, or a reference that names an identifier the specification does not contain. While the specification on disk matches `HEAD`, `req diff` reports no findings, so a finding during the build means the specification moved. Show that report and wait for approval before retagging. After an approved wording change, the edit loop above is how the new identifier gets linked and the old citations go away.

Generated files, vendored trees, and fixtures can repeat example markers. Add those paths under `ignore` in `.reqchk.toml`. This repository follows the suggestion in [AGENTS.md](AGENTS.md), including the ignore for its own generated metadata.

prek, or another pre-commit runner, can run `req check` and `req diff` on every commit together with the rest of the project's hooks. That is a fully automated gate around the agent loop: the commit waits until the citation gaps are closed and any specification drift is linked. A new project can install the `req-check` hook alone. Add `req-diff` once the specification is already committed.

## Development

`uv sync` installs the package with the test, lint, and dev groups. The lint group is ruff, ty, and mdformat. The dev group adds prek and includes the other two.

```bash
uv run ruff check .
uv run ruff format --check .
uv run mdformat --check *.md
uv run ty check
uv run pytest
uv run prek run
```

The documentation site at <https://fubuloubu.github.io/reqchk/> is built with Zensical from `zensical.toml`. The pages in `docs/` are symbolic links to `README.md`, `SPECIFICATION.md`, and `AGENTS.md`, so each page has one source. The `docs` dependency group installs Zensical. It is not a runtime dependency.

```bash
uv run --group docs zensical build --clean
uv run req anchor site --page SPECIFICATION/index.html
```

The Docs workflow runs those two commands on pull requests and on pushes to `main`. It fails when `req anchor` exits 1 because a requirement cannot be anchored, and it deploys the site to GitHub Pages from `main`. Pages has to be set to deploy from GitHub Actions in the repository settings.

GitHub Actions runs the ruff, mdformat, ty, `req check`, and pytest commands on push and pull request. Pull request titles are checked as conventional commits, including the ` (#<number>)` suffix added on a squash merge, with a 72-character header limit. Publishing a GitHub release builds the package and publishes it to PyPI with trusted publishing. The trusted publisher has to name this repository and the workflow file `publish.yaml`. The published version is the git tag of that release, so a tag `v0.2.0` publishes version 0.2.0.
