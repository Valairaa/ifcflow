# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Command line interface (headless mode, no editor needed).

Examples::

    ifcwizard run examples/count_walls.json          # run a graph, print results
    ifcwizard run graph.json --set n1.path=model.ifc # override an input value
    ifcwizard nodes --search pset                    # list available nodes
    ifcwizard serve                                  # start the editor backend

Exit code is 1 if any node failed, so it can be used in CI pipelines.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from ifcwizard import __version__


def _parse_set(items: Sequence[str]) -> list[tuple[str, str, object]]:
    """Parse ``node_id.port=value`` overrides. Values are read as JSON if possible."""
    overrides = []
    for item in items:
        key, sep, raw = item.partition("=")
        node_id, dot, port = key.partition(".")
        if not sep or not dot:
            raise SystemExit(f"--set expects node_id.port=value, got '{item}'")
        try:
            value: object = json.loads(raw)
        except json.JSONDecodeError:
            value = raw  # plain text
        overrides.append((node_id, port, value))
    return overrides


def cmd_run(args: argparse.Namespace) -> int:
    """Run a graph file and print the results as JSON."""
    from ifcwizard.core.engine import Engine
    from ifcwizard.core.graph import Graph
    from ifcwizard.nodes import load_builtin_nodes
    from ifcwizard.serialize import run_to_json

    if args.workspace:
        os.environ["IFCWIZARD_WORKSPACE"] = args.workspace
    load_builtin_nodes()
    graph = Graph.load(args.graph)
    for node_id, port, value in _parse_set(args.set or []):
        graph.node(node_id).values[port] = value

    report = run_to_json(Engine(allow_code=not args.no_scripts), graph)
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    failed = [nid for nid, r in report.items() if r["status"] == "error"]
    for nid in failed:
        logging.error("Node %s failed: %s", nid, report[nid]["error"])
    return 1 if failed else 0


def cmd_nodes(args: argparse.Namespace) -> int:
    """Print all available node types."""
    from ifcwizard.core.registry import registry
    from ifcwizard.nodes import load_builtin_nodes

    load_builtin_nodes()
    search = (args.search or "").lower()
    for node_cls in registry.all():
        if search in f"{node_cls.type_id} {node_cls.label} {node_cls.category}".lower():
            print(f"{node_cls.type_id:55} {node_cls.category}")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    """Start the local web server for the editor."""
    try:
        import uvicorn
    except ImportError:
        logging.error("The server needs extra packages: pip install 'ifcwizard[server]'")
        return 1
    # Uploaded and exported files go to this folder.
    workspace = Path(args.workspace).expanduser().resolve()
    workspace.mkdir(parents=True, exist_ok=True)
    os.environ["IFCWIZARD_WORKSPACE"] = str(workspace)
    logging.warning("Workspace folder: %s", workspace)
    if args.no_scripts:
        os.environ["IFCWIZARD_SCRIPTS"] = "off"  # read by ifcwizard/server/app.py
        logging.warning("Python Script nodes are switched off")
    # 127.0.0.1 = only reachable from this computer (important, see nodes/script.py)
    uvicorn.run("ifcwizard.server.app:app", host=args.host, port=args.port, reload=args.reload)
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Define the command line options."""
    parser = argparse.ArgumentParser(prog="ifcwizard", description="Visual programming for IFC")
    parser.add_argument("--version", action="version", version=f"ifcwizard {__version__}")
    parser.add_argument("-v", "--verbose", action="store_true", help="show debug output")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run a graph without the editor")
    run.add_argument("graph", type=Path, help="graph .json file")
    run.add_argument("--set", action="append", metavar="NODE.PORT=VALUE", help="override a value")
    run.add_argument("-o", "--output", type=Path, help="write results to this file")
    run.add_argument("--workspace", help="folder for relative input/output paths (default: .)")
    run.add_argument("--no-scripts", action="store_true", help="refuse Python Script nodes")
    run.set_defaults(func=cmd_run)

    nodes = sub.add_parser("nodes", help="list available nodes")
    nodes.add_argument("--search", help="filter by text")
    nodes.set_defaults(func=cmd_nodes)

    serve = sub.add_parser("serve", help="start the editor backend")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--reload", action="store_true", help="restart on code changes (dev)")
    serve.add_argument("--workspace", default="workspace", help="folder for uploads/exports")
    serve.add_argument("--no-scripts", action="store_true", help="refuse Python Script nodes")
    serve.set_defaults(func=cmd_serve)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point of the ``ifcwizard`` command."""
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
