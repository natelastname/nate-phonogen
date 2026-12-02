# -*- coding: utf-8 -*-
"""
Created on 2026-07-21T21:26:39-04:00

@author: nate
"""

from pathlib import Path
from typing import Annotated

from cyclopts import App, Parameter, validators
from loguru import logger

from .ortho import mutate_text
from .phono import generate_codenames

cli = App(name="nate-phonogen")


@cli.command
def phono(
    infile: Annotated[
        Path | None, Parameter(validator=validators.Path(exists=True, dir_okay=False))
    ] = None,
    /,
):
    """Generate pronounceable codenames.

    Parameters
    ----------
    infile
        Optional UTF-8 text file to learn word parts from.
    """
    try:
        corpus = infile.read_text(encoding="utf-8") if infile is not None else None
        codenames = generate_codenames(corpus=corpus)
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Could not generate codenames from {infile}: {exc}") from None

    if infile is not None and not codenames:
        raise SystemExit(f"No new codenames found in {infile}. Try a more varied text.")

    logger.info(__name__)
    print("General:")
    for codename in codenames:
        print(f"  {codename}")


@cli.command
def ortho(
    infile: Annotated[
        Path, Parameter(validator=validators.Path(exists=True, dir_okay=False))
    ],
    /,
    *,
    outfile: Annotated[Path | None, Parameter(alias="-o")] = None,
    verbose: Annotated[bool, Parameter(alias="-v")] = False,
):
    """Mutate the text in a UTF-8 file.

    Parameters
    ----------
    infile
        Path to the input file.
    outfile
        Output file path. The result goes to standard output by default.
    verbose
        Show details for each rewrite.
    """
    text = infile.read_text(encoding="utf-8").replace("\n", "")
    mutated, _ = mutate_text(text, verbose=verbose)

    if outfile is None:
        print(mutated, end="")
    else:
        outfile.write_text(mutated, encoding="utf-8")
