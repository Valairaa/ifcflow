# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Build the ifcwizard wheel that the browser editor installs into Pyodide.

Writes ``frontend/public/wheels/ifcwizard-<version>-py3-none-any.whl`` and a
``manifest.json`` with its file name. Runs automatically before
``npm run dev`` and ``npm run build``.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "frontend" / "public" / "wheels"


def main() -> None:
    """Build the wheel and write the manifest."""
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    if shutil.which("uv"):
        command = ["uv", "build", "--wheel", "--out-dir", str(OUT), str(ROOT)]
    else:
        command = [sys.executable, "-m", "build", "--wheel", "--outdir", str(OUT), str(ROOT)]
    subprocess.run(command, check=True)
    wheels = sorted(OUT.glob("ifcwizard-*.whl"))
    if not wheels:
        raise SystemExit("No wheel was built")
    (OUT / "manifest.json").write_text(json.dumps({"ifcwizard": wheels[-1].name}) + "\n")
    print(f"Built {wheels[-1].name}")


if __name__ == "__main__":
    main()
