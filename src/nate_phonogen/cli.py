# -*- coding: utf-8 -*-
"""
Created on 2026-07-21T21:26:39-04:00

@author: nate
"""
from pathlib import Path

import argh
from loguru import logger

from .ortho import mutate_text
from .phono import generate_codenames


def phono():
    logger.info(__name__)
    print("General:")
    for codename in generate_codenames(
            count=20,
            max_per_prefix=2,
            max_per_suffix=2,
    ):
        print(f"  {codename}")

def ortho(
        infile: Path,
        outfile: Path = None,
        verbose: bool = False
):
    text = Path(infile).read_text(encoding="utf-8").replace('\n', '')
    mutated, history = mutate_text(text, verbose=verbose)

    if outfile is None:
        print(mutated, end="")
        breakpoint()

    else:
        outfile.write_text(mutated, encoding="utf-8")


def cli():
    parser = argh.ArghParser()
    parser.add_commands([
            phono,
            ortho
    ])
    parser.dispatch()

    # Only one entrypoint
    #argh.dispatch_com
