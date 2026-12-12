"""Command-line interface for req."""

from pathlib import Path
from typing import Annotated, Literal

from cyclopts import App, Parameter
from rich.console import Console

from reqchk.catalog import execute_catalog
from reqchk.check import execute_check
from reqchk.diff import execute_diff

# @req zr7smh
# @req ncinvr
# @req lq63xx
# @req lxngfm
app = App(
    name="req",
    help="List how requirements line up across a specification, source, and tests.",
    help_on_error=True,
)


@app.default
def _usage() -> int:
    """Print usage when no command is given."""
    # @req 4v6v5d
    # @req nkqerz
    app.help_print([], console=Console(stderr=True, highlight=False))
    return 2


@app.command(name="list")
def catalog(
    identifier: str | None = None,
    *,
    spec: Annotated[Path, Parameter(help="Specification file.")] = Path(
        "SPECIFICATION.md"
    ),
    src: Annotated[
        Path | None,
        Parameter(
            help=(
                "Source root. Replaces the source root in .reqchk.toml. "
                "The built-in default is src."
            ),
            show_default=False,
        ),
    ] = None,
    tests: Annotated[
        Path | None,
        Parameter(
            name="tests",
            help=(
                "Test root. Replaces the test root in .reqchk.toml. "
                "The built-in default is tests."
            ),
            show_default=False,
        ),
    ] = None,
    format: Annotated[Literal["text", "json"], Parameter(name="format")] = "text",
    ignore: Annotated[
        tuple[Path, ...],
        Parameter(help="File or directory to leave out of the reference search."),
    ] = (),
    marker: Annotated[
        str | None,
        Parameter(help="Reference marker. Replaces the marker in .reqchk.toml."),
    ] = None,
    sort: Literal["document", "id", "status"] = "document",
    gaps: Annotated[
        bool, Parameter(help="Omit requirements whose status is complete.")
    ] = False,
    section: Annotated[
        str | None, Parameter(help="Only requirements in this section.")
    ] = None,
    keyword: Annotated[
        str | None, Parameter(help="Only requirements that use this keyword.")
    ] = None,
    location: Annotated[
        bool, Parameter(help="Show the specification path and line.")
    ] = False,
    skipped: Annotated[
        bool, Parameter(help="List files skipped because they are not valid UTF-8.")
    ] = False,
) -> int:
    """Print the live requirements from the working copy."""
    # @req ohc47c
    # @req nkqerz
    # @req xrsens
    # @req cxvfdi
    # @req gquynu
    # @req pqmzsy
    # @req qduh22
    # @req cgnzyh
    # @req v3ybpq
    # @req tuglvc
    # @req 3hdtcr
    # @req 5utpbb
    # @req i2yk4q
    # @req wfbkbm
    # @req n6qsem
    # @req gzyyk4
    # @req dfnzba
    # @req acko4t
    # @req 5yx5xw
    # @req 3iydc2
    # @req cc3gk2
    return execute_catalog(
        spec=spec,
        src=src,
        tests=tests,
        output_format=format,
        sort=sort,
        gaps=gaps,
        identifier=identifier,
        section=section,
        keyword=keyword,
        location=location,
        skipped=skipped,
        marker=marker,
        ignore=ignore,
    )


@app.command
def check(
    identifier: str | None = None,
    *,
    spec: Annotated[Path, Parameter(help="Specification file.")] = Path(
        "SPECIFICATION.md"
    ),
    src: Annotated[
        Path | None,
        Parameter(
            help=(
                "Source root. Replaces the source root in .reqchk.toml. "
                "The built-in default is src."
            ),
            show_default=False,
        ),
    ] = None,
    tests: Annotated[
        Path | None,
        Parameter(
            name="tests",
            help=(
                "Test root. Replaces the test root in .reqchk.toml. "
                "The built-in default is tests."
            ),
            show_default=False,
        ),
    ] = None,
    format: Annotated[Literal["text", "json"], Parameter(name="format")] = "text",
    ignore: Annotated[
        tuple[Path, ...],
        Parameter(help="File or directory to leave out of the reference search."),
    ] = (),
    marker: Annotated[
        str | None,
        Parameter(help="Reference marker. Replaces the marker in .reqchk.toml."),
    ] = None,
    section: Annotated[
        str | None, Parameter(help="Only requirements in this section.")
    ] = None,
    keyword: Annotated[
        str | None, Parameter(help="Only requirements that use this keyword.")
    ] = None,
) -> int:
    """Compare the working copy of the specification with source and tests."""
    # @req ftrjgo
    # @req sz7yi2
    # @req 33dfn4
    # @req imcp3t
    # @req snymyl
    # @req zpewr7
    # @req bjub6r
    # @req xrsens
    # @req gquynu
    # @req qduh22
    # @req pqmzsy
    # @req cgnzyh
    # @req v3ybpq
    # @req 3iydc2
    # @req cc3gk2
    return execute_check(
        spec=spec,
        src=src,
        tests=tests,
        output_format=format,
        identifier=identifier,
        section=section,
        keyword=keyword,
        marker=marker,
        ignore=ignore,
    )


@app.command
def diff(
    *,
    spec: Annotated[Path, Parameter(help="Specification file.")] = Path(
        "SPECIFICATION.md"
    ),
    src: Annotated[
        Path | None,
        Parameter(
            help=(
                "Source root. Replaces the source root in .reqchk.toml. "
                "The built-in default is src."
            ),
            show_default=False,
        ),
    ] = None,
    tests: Annotated[
        Path | None,
        Parameter(
            name="tests",
            help=(
                "Test root. Replaces the test root in .reqchk.toml. "
                "The built-in default is tests."
            ),
            show_default=False,
        ),
    ] = None,
    format: Annotated[Literal["text", "json"], Parameter(name="format")] = "text",
    ignore: Annotated[
        tuple[Path, ...],
        Parameter(help="File or directory to leave out of the reference search."),
    ] = (),
    marker: Annotated[
        str | None,
        Parameter(help="Reference marker. Replaces the marker in .reqchk.toml."),
    ] = None,
) -> int:
    """Show requirements changed, added, or removed since HEAD.

    Include the source and test lines that reference them.
    """
    # @req ykk3pc
    # @req xrsens
    # @req gquynu
    # @req qduh22
    # @req pqmzsy
    # @req cgnzyh
    # @req v3ybpq
    # @req 3iydc2
    # @req cc3gk2
    return execute_diff(
        spec=spec,
        src=src,
        tests=tests,
        output_format=format,
        marker=marker,
        ignore=ignore,
    )


def main(argv: list[str] | None = None) -> None:
    """Run the req command-line tool."""
    app(argv)
