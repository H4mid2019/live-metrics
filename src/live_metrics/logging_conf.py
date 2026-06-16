"""Minimal structured-ish logging setup shared by every entry point."""

from __future__ import annotations

import logging

from .config import settings

_CONFIGURED = False


def setup_logging() -> None:
    global _CONFIGURED
    if _CONFIGURED:
        return
    logging.basicConfig(
        level=settings.log_level.upper(),
        format="%(asctime)s %(levelname)-7s %(name)-12s %(message)s",
        datefmt="%H:%M:%S",
    )
    # aiokafka is chatty at INFO; keep it to warnings.
    logging.getLogger("aiokafka").setLevel(logging.WARNING)
    _CONFIGURED = True
