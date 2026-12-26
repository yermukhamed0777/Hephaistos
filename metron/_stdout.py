"""Shared stdout writer for the text and JSON command-line routes."""

from __future__ import annotations

import sys


def write_stdout(text: str) -> None:
    """Write ``text`` as UTF-8 with LF newlines, regardless of console defaults."""
    stream = sys.stdout
    reconfigure = getattr(stream, "reconfigure", None)
    if reconfigure is not None:
        try:
            reconfigure(encoding="utf-8", newline="\n")
        except (OSError, ValueError):
            pass
    stream.write(text)
