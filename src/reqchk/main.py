"""Command-line interface for req."""

from pathlib import Path
from typing import Annotated, Literal

from cyclopts import App, Parameter
from rich.console import Console

from reqchk.catalog import execute_catalog

# @req zr7smh
# @req skqhly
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
    spec: Annotated[Path, Parameter(help="Specification file.")] = Path("SPECIFICATION.md"),
    src: Annotated[Path, Parameter(help="Source root.")] = Path("src"),
    tests: Annotated[Path, Parameter(name="tests", help="Test root.")] = Path("tests"),
    format: Annotated[Literal["text", "json"], Parameter(name="format")] = "text",
    sort: Literal["document", "id", "status"] = "document",
    gaps: Annotated[bool, Parameter(help="Omit requirements whose status is complete.")] = False,
    section: Annotated[str | None, Parameter(help="Only requirements in this section.")] = None,
    keyword: Annotated[str | None, Parameter(help="Only requirements that use this keyword.")] = None,
    location: Annotated[bool, Parameter(help="Show the specification path and line.")] = False,
    skipped: Annotated[bool, Parameter(help="List files skipped because they are not valid UTF-8.")] = False,
) -> int:
    """Print the live requirements from the working copy."""
    # @req ohc47c
    # @req nkqerz
    # @req xrsens
    # @req cxvfdi
    # @req gquynu
    # @req yls2s2
    # @req qduh22
    # @req t4jxae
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
    )


def main(argv: list[str] | None = None) -> None:
    """Run the req command-line tool."""
    app(argv)
