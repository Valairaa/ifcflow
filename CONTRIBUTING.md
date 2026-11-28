# Contributing to IfcFlow

Thanks for helping! Everyone is welcome: developers, BIM users, translators.

## Before your first pull request

1. **Sign the [CLA](CLA.md).** Without it we can't merge your contribution.
   It lets the project stay AGPL open source *and* offer commercial licenses,
   which keeps development funded.
2. **Don't copy code from GPL projects**, for example Bonsai/BlenderBIM or
   IfcSverchok. Reading them for ideas is fine. Copying code is not.
   Calling IfcOpenShell as a library is fine (it is LGPL).
3. Add the license header to every new source file:
   ```python
   # SPDX-License-Identifier: AGPL-3.0-only
   # Copyright (c) 2026 Lukas Stoeckli and IfcFlow contributors
   ```

## Development setup

```bash
uv venv && uv pip install -e ".[server,dev]"
uv run pytest                 # tests
uv run ruff check . && uv run ruff format .
cd frontend && npm install && npm run typecheck
```

## Ways to contribute

- **New nodes**: see the example in `src/ifcflow/core/node.py`. Put them in
  `src/ifcflow/nodes/`, add a test in `tests/`.
- **Improve generated nodes**: pick a module in
  [docs/IFCOPENSHELL_COVERAGE.md](docs/IFCOPENSHELL_COVERAGE.md), test its
  nodes, fix untyped (`any`) ports, or write a friendly node for it.
- **Translations**: `frontend/src/i18n/index.ts`.
- **Example graphs**: `examples/` (they are tested automatically).

## Writing a plugin instead

Nodes that are specific to your company can live in your own package. Add an
entry point to its `pyproject.toml`:

```toml
[project.entry-points."ifcflow.nodes"]
my_nodes = "my_package.nodes:register"
```

Note: a plugin that is loaded into IfcFlow forms one program with it. If you
distribute the plugin, the AGPL normally applies to it as well. For
closed-source plugins, see [COMMERCIAL.md](COMMERCIAL.md).

## Pull requests

- One topic per pull request, with a short description of *why*
- Tests pass (`pytest`), lint is clean (`ruff`), frontend type-checks
- Node `type_id`s are permanent. Never rename them, because saved graphs depend on them.
