# Agents

Implement the behavior named by each requirement sentence in [SPECIFICATION.md](SPECIFICATION.md). Add a test that fails if that behavior is removed, and cite that requirement's identifier from the implementing code and from the test. Leave the specification unchanged. If a sentence cannot be implemented, or it conflicts with another sentence, stop, quote the sentences, and wait for approval before changing any wording. `req check` passes when those citations are present and name live requirements. Keep working until `uv run prek run` passes.

Put implementation choices in the prompt or the README. The specification stays the normative sentences. `req check` lists the citation gaps: a requirement with no source reference, a requirement with no test reference, or a reference that names an identifier the specification does not contain. A passing check means those citations are present and live. The test is what locks the behavior the sentence names.

Document where and how each requirement is met, so a reviewer can check the work. A passing `req check` only shows that a citation exists. The goal is an accurate trail a reviewer can contest. Put the reference on the narrowest line or block that achieves the requirement — the statement, branch, or assertion — and not in a stack of bare identifiers at the top of a function, unless the whole function is the implementation. Prefer a trailing end-of-line comment when one line achieves it. The note states the mechanism: what this code does that satisfies the sentence. A restatement of the sentence is not a note. When one line or block covers several requirements, give each requirement its own note. In a test, put the reference on the assertion or the setup that proves the behavior. If no single spot clearly meets a requirement, say so in the pull request description rather than attaching the citation somewhere vague.

```python
# Bad: bare identifiers stacked on the function
def normalize(text: str) -> str:
    # @req 3s3dxj
    # @req zojzlv
    folded = unicodedata.normalize("NFKC", text)
    return _WHITESPACE.sub(" ", folded).strip()


# Good: each reference sits on the line that does the work, with a note
def normalize(text: str) -> str:
    folded = unicodedata.normalize("NFKC", text)  # @req qiu4ba compatibility fold
    return _WHITESPACE.sub(" ", folded).strip()  # @req zojzlv collapse whitespace
```

While `SPECIFICATION.md` matches `HEAD`, `req diff` reports no findings. A finding during the build means the specification moved. Show that report and wait for approval before retagging. After an approved wording change, cite the new identifier from source and from tests, and remove citations of the old one. `req diff` exits 0 when those links are in place.

prek runs `req check`, `req diff`, and the rest of this repository's hooks on the staged snapshot. That command is the commit gate.

This repository dogfoods `req`, so check and diff read `SPECIFICATION.md`, `src/`, and `tests/`. The README is not one of those roots. Building the package still writes `src/reqchk.egg-info/PKG-INFO` from the README, and that copy includes the `@req` examples. Check reports them as unknown or malformed references.

`.reqchk.toml` ignores `src/reqchk.egg-info`. That is the fix. When a build starts writing some other generated tree under `src/` or `tests/` and check reports references there, add that path to `ignore`. Leave the README examples, `SPECIFICATION.md`, and the repository check tests as they are.

`tests/integration/comment_forms` and `tests/integration/natspec` are ignored for the same reason. They are sample projects. Run them from their own directories.
