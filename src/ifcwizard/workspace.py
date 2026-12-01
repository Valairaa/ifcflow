# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""The workspace: the folder where input files are found and exports are written.

* In the browser it is the virtual folder ``/workspace`` inside Pyodide.
  Files the user uploads land there, and the editor offers everything in
  it for download.
* On the command line it is the current folder, or the folder set in the
  environment variable ``IFCWIZARD_WORKSPACE``.

Nodes accept relative paths like ``"model.ifc"``; they are resolved here.
"""

from __future__ import annotations

import os
from pathlib import Path, PureWindowsPath


def workspace_dir() -> Path:
    """The current workspace folder."""
    return Path(os.environ.get("IFCWIZARD_WORKSPACE", ".")).expanduser().resolve()


def resolve(path: str | os.PathLike[str]) -> Path:
    """Turn a path from a node input into a full path (relative = inside the workspace).

    In the browser (``IFCWIZARD_FLAT_WORKSPACE=1``, set by the web worker) only the
    file name counts: "C:\\Projekt\\model.ifc" or "out/model.ifc" become
    "model.ifc" in the workspace. Otherwise such a file would be written
    somewhere in the browser's memory where the editor can't offer it for
    download.
    """
    if os.environ.get("IFCWIZARD_FLAT_WORKSPACE") == "1":
        return workspace_dir() / safe_name(PureWindowsPath(str(path)).name)
    candidate = Path(path).expanduser()
    return candidate if candidate.is_absolute() else workspace_dir() / candidate


def safe_name(name: str) -> str:
    """Return a plain file name or raise ``ValueError`` (no folders, no '..').

    Used for uploads and downloads so nobody can read or write outside the workspace.
    """
    if not name or name in {".", ".."} or "/" in name or "\\" in name:
        raise ValueError(f"Invalid file name: {name!r}")
    return name
