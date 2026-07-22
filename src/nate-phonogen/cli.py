# -*- coding: utf-8 -*-
"""
Created on 2026-07-21T21:26:39-04:00

@author: nate
"""
import argh
from loguru import logger

import nate-phonogen


def main():
    logger.info(__name__)

def cli():
    parser = argh.ArghParser()
    parser.add_commands([
            main
    ])
    parser.dispatch()

    # Only one entrypoint
    #argh.dispatch_command(main)