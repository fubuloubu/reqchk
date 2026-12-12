# Requirements

_These requirements are written using the normative words as specified by RFC 2119 and RFC 8174._

## Conformance

The tool MUST interpret normative words as specified in RFC 2119 and RFC 8174.

The tool MUST treat a word as normative only when it appears in full capitals.

The tool MUST treat the uppercase phrases in the following code block as the complete set of normative keywords.

```
MUST NOT
MUST
REQUIRED
SHALL NOT
SHALL
SHOULD NOT
SHOULD
NOT RECOMMENDED
RECOMMENDED
MAY
OPTIONAL
```

The tool MUST give a longer phrase precedence over a shorter phrase that starts at the same position.

The tool MUST recognize a phrase only when it stands alone as a whole word or phrase and only in the exact case listed.

## Traceability

The tool MUST treat an identifier as addressed in source when it has at least one source reference.

The tool MUST treat an identifier as covered by tests when it has at least one test reference.

## Commands

The tool MUST be invocable as `req`.

The tool MUST provide the commands `check`, `list`, and `drift`.

Running `req` with no command MUST print usage to standard error and exit 2.

An unknown command MUST print usage to standard error and exit 2.

`req` and each command MUST accept `--help`.

`--help` MUST describe that command, write the description to standard output, and exit 0.

Every command MUST accept `--spec PATH`.

The default for `--spec` MUST be `SPECIFICATION.md`.

Every command MUST accept `--src PATH`.

The source root MUST be `src` when neither `.reqchk.toml` nor `--src` sets it.

Every command MUST accept `--tests PATH`.

The test root MUST be `tests` when neither `.reqchk.toml` nor `--tests` sets it.

Every command MUST accept `--ignore PATH`, and that option MAY be given more than once.

Every command MUST accept `--marker TEXT`.

Every command MUST accept `--format FORMAT`.

The default for `--format` MUST be `text`.

`--format` MUST accept `text` and `json`.

An unknown `--format` value MUST make the tool exit 2.

The tool MUST resolve a relative path from the current working directory.

`check`, `list`, and `drift` MUST NOT modify the specification, the source tree, the test tree, or the git state.

## How a requirement is recognized

The tool MUST read the specification as UTF-8 Markdown.

The tool MUST collect prose in document order from paragraphs, list items, and block quotations.

The tool MUST ignore headings, fenced code blocks, indented code blocks, tables, raw HTML, image alternative text, and footnote definitions.

The tool MUST keep the visible wording of a link as prose.

The tool MUST drop the link destination.

The tool MUST drop backtick characters and emphasis markers.

The tool MUST keep the text enclosed by backticks or emphasis markers.

The tool MUST split each prose block into sentences before it recognizes statements.

The tool MUST end a sentence at a period, exclamation mark, or question mark that is followed by whitespace and an uppercase letter.

The tool MUST end a sentence at a period, exclamation mark, or question mark that ends the prose block.

The tool MUST NOT treat a period with a digit on both sides as the end of a sentence.

The tool MUST NOT give English abbreviations special treatment.

The tool MUST produce exactly one requirement from a sentence, including when the sentence contains more than one normative keyword.

The tool MUST record the normative keywords of a statement in the order they appear, after applying the longer-phrase rule.

### Normalization

The tool MUST normalize a statement before deriving its identifier.

The tool MUST preserve letter case during normalization.

The tool MUST replace each run of whitespace, including line breaks, with a single space during normalization.

The tool MUST remove leading and trailing whitespace during normalization.

The tool MUST fold typographic apostrophes and quotation marks to ASCII `'` and `"` during normalization.

The tool MUST fold typographic dashes to ASCII `-` during normalization.

The tool MUST fold Unicode compatibility equivalents to the same normalized text.

The tool MUST treat punctuation that remains after normalization as significant.

A change to a word, to letter case, or to remaining punctuation MUST produce a different normalized statement.

### Identifiers

The tool MUST derive an identifier only from the normalized statement.

The tool MUST NOT use the section path when deriving an identifier.

The tool MUST keep the identifier unchanged when a statement moves under a different heading and the normalized statement is unchanged.

The same normalized statement MUST produce the same identifier on every machine and in every process.

The identifier MUST be the first 6 characters of the lowercase base32 encoding, without padding, of a cryptographic hash of the UTF-8 bytes of the normalized statement.

The identifier alphabet MUST be the letters `a` through `z` and the digits `2` through `7`.

The tool MUST treat two occurrences of the same normalized statement as one requirement.

The tool MUST record every location of a duplicated statement.

The tool MUST treat two different normalized statements that produce the same identifier as a collision.

## How a reference is recognized

A reference MUST consist of the configured marker, followed by whitespace, followed by an identifier.

The default marker MUST be `@req`.

The tool MUST match the marker and the identifier with case sensitivity.

A note MAY follow the identifier on the same line.

The tool MUST NOT treat that note as part of the identifier.

The tool MUST recognize the configured marker at the start of a line and after a character that is not a letter, digit, or underscore.

The tool MUST treat several markers on one line as several references.

The tool MUST classify a marker as a malformed reference when its token is missing, is not exactly 6 characters, or uses a character outside the identifier alphabet.

The tool MUST search the text of files for references.

The tool MUST NOT interpret the syntax of the programming language in those files.

The tool MUST read `.reqchk.toml` from the current working directory when that file exists.

A missing `.reqchk.toml` MUST leave the marker, the ignore paths, the source root, and the test root unchanged.

The tool MUST exit 2 when `.reqchk.toml` exists and is a directory.

The tool MUST exit 2 when `.reqchk.toml` exists and is not valid UTF-8.

The tool MUST exit 2 when `.reqchk.toml` is not valid TOML.

The tool MUST exit 2 when `.reqchk.toml` contains a key other than `marker`, `ignore`, `source`, or `tests`.

An omitted `marker`, `ignore`, `source`, or `tests` key MUST leave that setting unchanged.

A `marker` key MUST set the marker to its string value without surrounding whitespace.

The tool MUST exit 2 when `marker` is not a string.

The tool MUST exit 2 when the marker is empty.

An `ignore` key MUST set the ignore paths to its array of strings, without surrounding whitespace on each path.

The tool MUST exit 2 when `ignore` is not an array of strings.

The tool MUST exit 2 when an ignore path is empty.

The `--marker` option MUST replace the marker from `.reqchk.toml`.

Each `--ignore` option MUST add an ignore path to the ignore paths from `.reqchk.toml`.

A `source` key MUST set the source root to its string value without surrounding whitespace.

The tool MUST exit 2 when `source` is not a string.

The tool MUST exit 2 when a source root is empty.

The `--src` option MUST replace the source root from `.reqchk.toml`.

A `tests` key MUST set the test root to its string value without surrounding whitespace.

The tool MUST exit 2 when `tests` is not a string.

The tool MUST exit 2 when a test root is empty.

The `--tests` option MUST replace the test root from `.reqchk.toml`.

The tool MUST NOT search a file whose path is an ignore path or that sits inside an ignored directory.

An ignored file MUST contribute no references.

An ignored file MUST NOT be recorded as a skipped file.

The tool MUST search regular files under the source root and regular files under the test root, recursively.

The tool MUST skip symbolic links.

The tool MUST skip the specification file when that file sits under either root.

The tool MUST skip a file that is not valid UTF-8.

The tool MUST record the path of each skipped file.

A skipped file MUST contribute no references.

A missing source root MUST contribute no source references.

A missing test root MUST contribute no test references.

## req list

`req list` MUST print the live requirements from the working copy.

The default order MUST be document order.

`--sort id` MUST order requirements by identifier, ascending.

`--sort status` MUST order requirements as `missing-both`, then `missing-source`, then `missing-test`, then `complete`.

`--sort status` MUST keep requirements that share a status in document order.

An unknown `--sort` value MUST make the tool exit 2.

`--gaps` MUST omit requirements whose status is `complete`.

`--section TEXT` MUST keep a requirement only when its recorded section equals TEXT, starts with TEXT followed by ` > `, or contains TEXT as one heading.

`--keyword TEXT` MUST keep a requirement only when TEXT is one of that requirement's recorded keywords.

A `--keyword` value outside the normative keyword set MUST make the tool exit 2 and name that value.

Section matching and keyword matching MUST be case sensitive.

When more than one of the identifier, `--gaps`, `--section`, and `--keyword` is set, `req list` MUST list a requirement only when it passes all of them.

`req list` MUST accept `--location`.

`req list` MUST accept `--skipped`.

A positional identifier MUST make `req list` print that requirement alone.

`req list` with an identifier that is not live MUST exit 1 and name that identifier.

Each listed requirement MUST show its identifier, section, statement text, source references, and test references.

The text display MUST omit the specification path and line unless `--location` is set.

The text display MUST omit skipped file paths unless `--skipped` is set.

When `--skipped` is set, the text display MUST list the path of each skipped file.

When `--location` is set, the text display MUST include the path and line of every specification location of each listed requirement.

The text display MUST render each recorded normative keyword inside the statement in bold.

The text display of a listed requirement MUST omit `status`.

The text display MUST show an empty source-reference list as the word `missing`, in red.

The text display MUST show an empty test-reference list as the word `missing`, in red.

The text display MUST list every reference in a source-reference list or a test-reference list that is not empty.

The text display MUST NOT use the word `missing` in place of a reference list that is not empty.

The text display MUST render the section as one heading per line, from the outermost heading through the innermost heading.

The text display MUST begin each heading line with N `#` characters and a space, where N is 1 for the outermost heading and increases by 1 for each heading inside it.

The text display MUST wrap the statement onto further lines so each source reference and each test reference can stay on one line.

The text display MUST wrap a source reference or a test reference onto further lines when that reference is wider than the display, and it MUST NOT omit any of that reference.

The text display MUST put the source root in the source-reference column header.

The text display MUST put the test root in the test-reference column header.

The text display MUST show each source reference and each test reference as a path relative to the root in its column header, followed by a colon and its line.

The recorded section MUST be the heading path from the outermost heading through the innermost heading, joined by ` > `.

A statement before any heading MUST have an empty section.

The status MUST be `complete` when the identifier is addressed in source and covered by tests.

The status MUST be `missing-source` when the identifier has test references and has no source reference.

The status MUST be `missing-test` when the identifier has source references and has no test reference.

The status MUST be `missing-both` when the identifier has no source reference and no test reference.

`req list` MUST exit 0 after printing the catalog, including when some requirements are gaps and including when the catalog is empty.

## req check

`req check` MUST compare the working copy of the specification with the source tree and the test tree on disk.

`req check` MUST report one `missing-source` finding for each live requirement that has no source reference.

`req check` MUST report one `missing-test` finding for each live requirement that has no test reference.

`req check` MUST report one `unknown-reference` finding for each source reference or test reference whose identifier is not live.

`req check` MUST report one `malformed-reference` finding for each malformed reference in the source tree or the test tree.

`req check` MUST report one `collision` finding for each identifier shared by two different live statements.

`req check` MUST report one `duplicate-statement` finding for each normalized statement that occurs at more than one place in the specification.

`missing-source`, `missing-test`, `unknown-reference`, `malformed-reference`, and `collision` MUST be blocking findings.

`duplicate-statement` MUST be reported.

`duplicate-statement` MUST NOT be a blocking finding.

Each check finding MUST include its category, the identifier when one exists, the statement text when a statement exists, every relevant location, and one action.

The text display MUST begin each check finding with the path and line of its first location, a colon, its category, and its identifier when one exists, and MUST order those findings by that path and line.

The text display MUST indent the statement, every location except the first, and the action of a check finding beneath its first line.

Omitting color and text style MUST leave the characters of a check report unchanged.

Each location MUST include a role, a path, and a line.

The role MUST be `spec`, `source`, or `test`.

The action for `missing-source` MUST be `Add a source reference for this requirement, or implement it first.`

The action for `missing-test` MUST be `Add a test reference for this requirement.`

The action for `unknown-reference` MUST be `Remove this reference or correct the identifier, because it is not a live requirement.`

The action for `malformed-reference` MUST be `Fix this reference so it contains a valid identifier.`

The action for `collision` MUST be `Reword one of these statements so each requirement has its own identifier.`

The action for `duplicate-statement` MUST be `This statement appears more than once and is a single requirement.`

The `check` summary MUST include `requirements`, `with_source`, `with_tests`, `missing_source`, `missing_test`, `unknown_reference`, `malformed_reference`, `collision`, `duplicate_statement`, and `skipped_files`.

`req check` MUST exit 1 when any blocking finding exists.

`req check` MUST exit 0 when no blocking finding exists, unless the identifier is set and is not a live requirement.

When `req check` exits 1, it MUST still write the report to standard output.

`--section TEXT` MUST keep a check finding only when that finding belongs to a live requirement whose recorded section equals TEXT, starts with TEXT followed by ` > `, or contains TEXT as one heading.

`--keyword TEXT` MUST keep a check finding only when that finding belongs to a live requirement and TEXT is one of that requirement's recorded keywords.

A positional identifier MUST make `req check` report findings only for that identifier.

`req check` with an identifier that is not live MUST exit 1, name that identifier, and still write the report.

When more than one of the identifier, `--section`, and `--keyword` is set, `req check` MUST report a finding only when it passes all of them.

`requirements` in the check summary MUST count the live requirements selected for the report.

`with_source` in the check summary MUST count how many of those selected requirements have a source reference.

`with_tests` in the check summary MUST count how many of those selected requirements have a test reference.

Each of `missing_source`, `missing_test`, `unknown_reference`, `malformed_reference`, `collision`, and `duplicate_statement` in the check summary MUST equal the number of findings of that category.

## req drift

`req drift` MUST compare the baseline specification with the working copy.

`req drift` MUST run inside a git working tree.

The baseline MUST be the blob of the specification path at `HEAD`.

The working copy MUST be the specification file as stored on disk.

The working copy MUST include edits that are not staged and edits that are staged.

`req drift` MUST read references from the source tree and the test tree on disk.

The tool MUST classify a requirement that is present only in the working copy as `added`.

The tool MUST classify a requirement that is present only in the baseline as `removed`.

The tool MUST omit a requirement that is present in both the baseline and the working copy.

The tool MUST keep a removed identifier and an added identifier as separate findings when the wording of a requirement changes.

The tool MUST NOT merge a removed identifier and an added identifier into one requirement because their text is similar.

When the report contains at least one `added` finding and at least one `removed` finding, each `removed` finding MUST list up to three candidates.

The candidates MUST be the added statements with the greatest textual similarity to the removed statement.

Similarity MUST be the length of the longest common subsequence of the two normalized statements, divided by the length of the longer normalized statement.

The tool MUST report each similarity score from 0 to 1, rounded to three decimal places, highest first.

The tool MUST treat each candidate as a distinct requirement.

When the report has no `added` finding or no `removed` finding, each `removed` finding MUST have an empty candidate list.

The tool MUST mark an `added` finding as addressed when its identifier is addressed in source and covered by tests.

The tool MUST mark a `removed` finding as addressed when no source reference and no test reference to that identifier remain.

Each drift finding MUST include the category, identifier, statement, section, line in the revision that contains the statement, current source references, current test references, candidates, whether it is addressed, and one action.

The action for an unaddressed `added` finding MUST be `Implement this requirement and reference it from source and from tests.`

The action for an addressed `added` finding MUST be `No further traceability action is required before commit.`

The action for an unaddressed `removed` finding MUST be `Re-check the referenced code and tests against the current specification, then update or remove the old identifier.`

The action for an addressed `removed` finding MUST be `No references remain to this removed requirement.`

The drift summary MUST include `added`, `removed`, `unaddressed`, and `stale_references`.

A stale reference MUST be a source reference or a test reference to a removed identifier.

`unaddressed` MUST count the findings that are not addressed.

`req drift` MUST exit 1 when any finding is unaddressed.

`req drift` MUST exit 0 when every finding is addressed, including when there are no findings.

When `req drift` exits 1, it MUST still write the report to standard output.

When the specification path is absent from `HEAD` and the working copy exists, `req drift` MUST use an empty baseline and classify every working-copy requirement as `added`.

When the working copy has been deleted and a baseline blob exists, `req drift` MUST classify every baseline requirement as `removed`.

When the set of requirement identifiers is unchanged, `req drift` MUST report no `added` findings and no `removed` findings.

## Report format

Reports MUST go to standard output.

Failure messages MUST go to standard error.

The text format MUST show one block per finding or listed requirement, and then the summary.

Each text block MUST contain the same information as the corresponding JSON object, except that the text for a listed requirement omits `status` and `keywords`, omits `location` unless `--location` is set, renders the section as heading lines that begin with `#` marks, shows source and test paths relative to the column header, and shows an empty reference list as the word `missing`.

Each text block MUST be readable on its own.

The JSON format MUST be one UTF-8 JSON object.

The JSON object MUST include `command`, `ok`, `summary`, and `skipped_file_paths`.

`command` MUST be `check`, `list`, or `drift`.

`ok` MUST be `true` when the exit status is 0.

`ok` MUST be `false` when the exit status is not 0.

The `list` object MUST include `requirements` in the requested order.

The `check` object and the `drift` object MUST include `findings`.

`skipped_file_paths` MUST list the paths skipped because they are not valid UTF-8.

`skipped_files` in the summary MUST be the number of those paths.

A location object MUST include `role`, `path`, and `line`.

`line` MUST be 1-based.

Each path in the report MUST be relative to the current working directory.

A requirement object MUST include `id`, `status`, `keywords`, `section`, `location`, `statement`, `source_references`, and `test_references`.

A check finding MUST include `category`, `id`, `statement`, `locations`, and `action`.

A check finding MUST use JSON `null` for `id` when no identifier exists.

A check finding MUST use JSON `null` for `statement` when no statement exists.

A drift finding MUST include `category`, `id`, `statement`, `section`, `location`, `source_references`, `test_references`, `candidates`, `addressed`, and `action`.

Each candidate MUST include `id`, `statement`, and `similarity`.

An `added` finding MUST have an empty candidate list.

## When the tool cannot run

When the tool exits 2, it MUST write the reason to standard error.

When the tool exits 2, it MUST write no report to standard output.

The tool MUST exit 2 when `req check` or `req list` is run and the specification path is missing or is a directory.

The tool MUST exit 2 when the specification path exists and is not valid UTF-8.

The tool MUST exit 2 when `req drift` is run outside a git working tree.

The tool MUST exit 2 when `req drift` is run and `HEAD` does not exist.

The tool MUST exit 2 when the baseline blob cannot be read for a reason other than the specification path being absent at `HEAD`.

A collision MUST be reported as a finding.

A collision alone MUST NOT make the tool exit 2.

## Out of scope

The tool MUST NOT rewrite identifiers or references.

The tool MUST NOT edit the specification to match the code.

The tool MUST NOT decide whether referenced code or tests satisfy the statement.

The tool MUST NOT search files outside the source root and the test root.

The tool MUST NOT compare arbitrary revisions, branches, or ranges.

Drift MUST use `HEAD` as its only baseline.

The tool MUST NOT follow a renamed specification path.

The path given to `--spec` MUST be the path compared in the baseline and in the working copy.

The tool MUST NOT assign owners, priorities, or workflow states to requirements.

The tool MUST NOT provide commands other than `check`, `list`, and `drift`.
