# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Lukas Stoeckli
"""The workspace: the folder where input files are found and exports are written.

* In the browser it is the virtual folder ``/workspace`` inside Pyodide.
  Files the user uploads land there, and the editor offers everything in
  it for download.
* On the command line it is the current folder, or the folder set in the
  environment variable ``IFCFLOW_WORKSPACE``.

Nodes accept relative paths like ``"model.ifc"``; they are resolved here.
"""

from __future__ import annotations

import os
from pathlib import Path


def workspace_dir() -> Path:
    """The current workspace folder."""
    return Path(os.environ.get("IFCFLOW_WORKSPACE", ".")).expanduser().resolve()


def resolve(path: str | os.PathLike[str]) -> Path:
    """Turn a path from a node input into a full path (relative = inside the workspace)."""
    candidate = Path(path).expanduser()
    return candidate if candidate.is_absolute() else workspace_dir() / candidate


def safe_name(name: str) -> str:
    """Return a plain file name or raise ``ValueError`` (no folders, no '..').

    Used for uploads and downloads so nobody can read or write outside the workspace.
    """
    if not name or name in {".", ".."} or "/" in name or "\\" in name:
        raise ValueError(f"Invalid file name: {name!r}")
    return name
