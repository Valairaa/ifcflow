# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Build the ifcwizard wheel that the browser editor installs into Pyodide.

Writes ``frontend/public/wheels/ifcwizard-<version>-py3-none-any.whl``, a
``manifest.json`` with its file name, ``nodes.json``: the node library, so
the editor can show and place nodes right away while Python still starts in
the browser (about 5-8 s), and ``related.json``: which nodes fit before and
after each node (ifcwizard/related.py, "What next?" / "What comes before?").
Runs automatically before ``npm run dev`` and ``npm run build``.
"""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "frontend" / "public" / "wheels"
logger = logging.getLogger("build_web_wheel")

# The node specs as the browser's engine returns them (ifcwizard.web.init).
DUMP_SPECS = "import sys, ifcwizard.web; sys.stdout.write(ifcwizard.web.init())"
# Which nodes fit before and after each node; argv[1]: the core nodes (guide.json).
DUMP_RELATED = (
    "import json, sys\n"
    "from ifcwizard.core.registry import registry\n"
    "from ifcwizard.nodes import load_builtin_nodes\n"
    "from ifcwizard.related import related\n"
    "load_builtin_nodes()\n"
    "core = set(json.loads(sys.argv[1]))\n"
    "sys.stdout.write(json.dumps(related(registry.all(), core), separators=(',', ':')))"
)
GUIDE = ROOT / "recipes" / "guide.json"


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
    write_node_specs(wheels[-1])


def write_node_specs(wheel: Path) -> None:
    """Write nodes.json with the wheel installed in a throw-away environment (uv).

    Optional: without it the editor waits for its engine before showing nodes.
    """
    if not shutil.which("uv"):
        logger.warning("uv not found: no nodes.json (the editor waits for its engine)")
        return
    # Python 3.13 like Pyodide in the browser
    command = ["uv", "run", "--isolated", "--no-project", "--python", "3.13", "--with", str(wheel)]
    result = subprocess.run(
        [*command, "python", "-c", DUMP_SPECS], capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        logger.warning("No nodes.json (the editor waits for its engine): %s", result.stderr[-500:])
        return
    specs = json.loads(result.stdout)
    (OUT / "nodes.json").write_text(json.dumps(specs, separators=(",", ":")))
    print(f"Wrote nodes.json ({len(specs)} nodes)")
    core = json.dumps(sorted(json.loads(GUIDE.read_text("utf-8"))["steps"]))
    result = subprocess.run(
        [*command, "python", "-c", DUMP_RELATED, core], capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        logger.warning("No related.json (no 'what before' hints): %s", result.stderr[-500:])
        return
    (OUT / "related.json").write_text(result.stdout)
    print("Wrote related.json")


if __name__ == "__main__":
    main()
