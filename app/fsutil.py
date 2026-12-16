"""Private file writes for local state and the saved LLM key."""
from __future__ import annotations

import os
from pathlib import Path


def write_private(path: Path, text: str) -> None:
    """Write `text` atomically with owner-only permissions (0700 folder, 0600 file).

    On Windows the mode bits are ignored, so for the LLM key prefer the AIBA_LLM_* environment
    variables over the saved file.
    """
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)
