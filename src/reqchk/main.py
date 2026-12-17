"""Command-line interface for req."""

from pathlib import Path
from typing import Annotated, Literal

from cyclopts import App, Parameter
from rich.console import Console

from reqchk.anchor import execute_anchor
from reqchk.catalog import execute_catalog
from reqchk.check import execute_check
from reqchk.diff import execute_diff

# @req zr7smh this app is named req, which the console script invokes
# @req m6yhr6 the only commands registered below are list, check, diff, and anchor
# @req lq63xx an unknown command prints usage on the error console and exits 2
# @req lxngfm --help is accepted here and on each command below
app = App(
    name="req",
    help="List how requirements line up across a specification, source, and tests.",
    help_on_error=True,
)


@app.default
def _usage() -> int:
    """Print usage when no command is given."""
    # @req 4v6v5d usage is written to stderr and this return exits 2
    app.help_print([], console=Console(stderr=True, highlight=False))
    return 2


@app.command(name="list")  # @req qkatiy register the list command
def catalog(
    # @req wfbkbm a positional id is accepted and forwarded to the filter
    identifier: str | None = None,
    *,
    # @req xrsens list accepts --spec
    spec: Annotated[Path, Parameter(help="Specification file.")] = Path(
        "SPECIFICATION.md"  # @req cxvfdi list defaults --spec to this file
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
    ] = None,  # @req f7c424 list accepts --src
    # @req 7zcbmy list accepts --tests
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
    # @req v3ybpq list accepts --format
    # @req 3hdtcr text and json are the only accepted values
    # @req tuglvc the default value is text
    # @req 5utpbb a value outside this Literal makes cyclopts exit 2
    format: Annotated[Literal["text", "json"], Parameter(name="format")] = "text",
    # @req ldxrq4 --ignore is a tuple, so the option may be repeated
    ignore: Annotated[
        tuple[Path, ...],
        Parameter(help="File or directory to leave out of the reference search."),
    ] = (),
    # @req 6xzp7r list accepts --marker
    marker: Annotated[
        str | None,
        Parameter(help="Reference marker. Replaces the marker in .reqchk.toml."),
    ] = None,
    # @req i2yk4q a value outside this Literal makes cyclopts exit 2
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
    # @req gzyyk4 list accepts --location
    location: Annotated[
        bool, Parameter(help="Show the specification path and line.")
    ] = False,
    # @req dfnzba list accepts --skipped
    skipped: Annotated[
        bool, Parameter(help="List files skipped because they are not valid UTF-8.")
    ] = False,
) -> int:
    """Print the live requirements from the working copy."""
    # @req nkqerz --help prints this docstring to stdout and exits 0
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


@app.command  # @req qkatiy register the check command
def check(
    # @req imcp3t a positional id is accepted and forwarded to the filter
    identifier: str | None = None,
    *,
    # @req xrsens check accepts --spec
    spec: Annotated[Path, Parameter(help="Specification file.")] = Path(
        "SPECIFICATION.md"  # @req cxvfdi check defaults --spec to this file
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
    ] = None,  # @req f7c424 check accepts --src
    # @req 7zcbmy check accepts --tests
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
    # @req v3ybpq check accepts --format
    # @req 3hdtcr text and json are the only accepted values
    # @req tuglvc the default value is text
    # @req 5utpbb a value outside this Literal makes cyclopts exit 2
    format: Annotated[Literal["text", "json"], Parameter(name="format")] = "text",
    # @req ldxrq4 --ignore is a tuple, so the option may be repeated
    ignore: Annotated[
        tuple[Path, ...],
        Parameter(help="File or directory to leave out of the reference search."),
    ] = (),
    # @req 6xzp7r check accepts --marker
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
    # @req nkqerz --help prints this docstring to stdout and exits 0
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


@app.command  # @req qkatiy register the diff command
def diff(
    *,
    # @req xrsens diff accepts --spec
    spec: Annotated[Path, Parameter(help="Specification file.")] = Path(
        "SPECIFICATION.md"  # @req cxvfdi diff defaults --spec to this file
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
    ] = None,  # @req f7c424 diff accepts --src
    # @req 7zcbmy diff accepts --tests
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
    # @req v3ybpq diff accepts --format
    # @req 3hdtcr text and json are the only accepted values
    # @req tuglvc the default value is text
    # @req 5utpbb a value outside this Literal makes cyclopts exit 2
    format: Annotated[Literal["text", "json"], Parameter(name="format")] = "text",
    # @req ldxrq4 --ignore is a tuple, so the option may be repeated
    ignore: Annotated[
        tuple[Path, ...],
        Parameter(help="File or directory to leave out of the reference search."),
    ] = (),
    # @req 6xzp7r diff accepts --marker
    marker: Annotated[
        str | None,
        Parameter(help="Reference marker. Replaces the marker in .reqchk.toml."),
    ] = None,
) -> int:
    """Show requirements changed, added, or removed since HEAD.

    Include the source and test lines that reference them.
    """
    # @req nkqerz --help prints this docstring to stdout and exits 0
    return execute_diff(
        spec=spec,
        src=src,
        tests=tests,
        output_format=format,
        marker=marker,
        ignore=ignore,
    )


@app.command  # @req qkatiy register the anchor command
def anchor(
    # @req re7lnb one required positional, the built site directory
    site: Annotated[Path, Parameter(help="Directory of built HTML pages.")],
    /,
    *,
    # @req xrsens anchor accepts --spec
    spec: Annotated[Path, Parameter(help="Specification file.")] = Path(
        "SPECIFICATION.md"  # @req cxvfdi anchor defaults --spec to this file
    ),
    # @req neqqcm --page is a tuple, so the option may be repeated
    page: Annotated[
        tuple[Path, ...],
        Parameter(help="Page to anchor, relative to the site directory.", negative=""),
    ] = (),
    # @req egme5k --no-style is the generated negative of this flag
    style: Annotated[
        bool, Parameter(help="Insert the style that highlights the target.")
    ] = True,
    # @req v3ybpq anchor accepts --format
    # @req 3hdtcr text and json are the only accepted values
    # @req tuglvc the default value is text
    # @req 5utpbb a value outside this Literal makes cyclopts exit 2
    format: Annotated[Literal["text", "json"], Parameter(name="format")] = "text",
) -> int:
    """Wrap each requirement sentence in built HTML in an element with its id.

    Run it after a static site build, for example zensical build && req anchor site.
    """
    # @req nkqerz --help prints this docstring to stdout and exits 0
    return execute_anchor(
        site=site,
        spec=spec,
        pages=page,
        style=style,
        output_format=format,
    )


def main(argv: list[str] | None = None) -> None:
    """Run the req command-line tool."""
    app(argv)
