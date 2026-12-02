# -*- coding: utf-8 -*-
"""
Created on 2026-07-21T21:26:39-04:00

@author: nate
"""

from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Annotated

from cyclopts import App, Parameter, validators
from loguru import logger

from .ortho import mutate_text
from .phono import CorpusParts, generate_codenames, learn_corpus_parts

cli = App(name="nate-phonogen")
EXISTING_FILE = Parameter(validator=validators.Path(exists=True, dir_okay=False))


def load_parts(path: Path) -> CorpusParts:
    try:
        return CorpusParts.from_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Could not load word parts from {path}: {exc}") from None


@cli.command
def extract(infile: Annotated[Path, EXISTING_FILE], outfile: Path, /):
    """Learn word parts from a UTF-8 text file and save them as JSON.

    Parameters
    ----------
    infile
        Source text file.
    outfile
        Destination for the learned word parts.
    """
    try:
        if outfile.exists() and infile.samefile(outfile):
            raise ValueError("Choose a JSON output path different from the input.")

        parts = learn_corpus_parts(infile.read_text(encoding="utf-8"))
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=outfile.parent, delete_on_close=False
        ) as temporary:
            temporary.write(parts.to_json())
            temporary.close()
            Path(temporary.name).replace(outfile)
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Could not save word parts to {outfile}: {exc}") from None


@cli.command
def phono(
    infile: Annotated[Path | None, EXISTING_FILE] = None,
    /,
    *,
    parts: Annotated[Path | None, EXISTING_FILE] = None,
):
    """Generate pronounceable codenames.

    Parameters
    ----------
    infile
        Optional UTF-8 text file to learn word parts from.
    parts
        Use word parts saved by `extract`.
    """
    if infile is not None and parts is not None:
        raise SystemExit("Pass either a text file or --parts.")

    learned = load_parts(parts) if parts is not None else None
    source = parts if parts is not None else infile
    try:
        corpus = infile.read_text(encoding="utf-8") if infile is not None else None
        codenames = generate_codenames(corpus=corpus, parts=learned)
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Could not generate codenames from {source}: {exc}") from None

    if source is not None and not codenames:
        raise SystemExit(f"No new codenames found in {source}. Try a more varied text.")

    logger.info(__name__)
    print("General:")
    for codename in codenames:
        print(f"  {codename}")


@cli.command
def ortho(
    infile: Annotated[Path, EXISTING_FILE],
    /,
    *,
    outfile: Annotated[Path | None, Parameter(alias="-o")] = None,
    verbose: Annotated[bool, Parameter(alias="-v")] = False,
    parts: Annotated[Path | None, EXISTING_FILE] = None,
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
    parts
        Allow letter pairs from the vocabulary saved by `extract`.
    """
    text = infile.read_text(encoding="utf-8").replace("\n", "")
    reference_words = sorted(load_parts(parts).words) if parts is not None else ()
    mutated, _ = mutate_text(text, verbose=verbose, reference_words=reference_words)

    if outfile is None:
        print(mutated, end="")
    else:
        outfile.write_text(mutated, encoding="utf-8")
