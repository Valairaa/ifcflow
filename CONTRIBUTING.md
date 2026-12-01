# Contributing to IFC Wizard

Thanks for helping! Everyone is welcome: developers, BIM users, translators.

## Contributor Assignment Agreement

IFC Wizard is dual-licensed: AGPL-3.0-or-later for everyone, and a commercial license for closed-source use. For that to work, the maintainer needs to hold the rights to all code in the project. So before your first pull request can be merged, you agree to the [Contributor Assignment Agreement](CLA.md):

- you assign the copyright of your contributions to the maintainer;
- the maintainer commits to keeping IFC Wizard available under an open source license;
- you keep the right to use your own contributions for any purpose.

On your first pull request, a bot asks you to agree. Reply with this comment:

```
I have read the CLA Document and I hereby sign the CLA
```

Your agreement is recorded once and covers all your later contributions. If you contribute as part of your job, make sure your employer allows it.

## Before your first pull request

1. **Agree to the [Contributor Assignment Agreement](CLA.md)** (see above).
2. **Don't copy code from GPL projects**, for example Bonsai/BlenderBIM or
   IfcSverchok. Reading them for ideas is fine. Copying code is not.
   Calling IfcOpenShell as a library is fine (it is LGPL).
3. Add the license header to every new source file:
   ```python
   # SPDX-License-Identifier: AGPL-3.0-or-later
   # Copyright (C) 2026 Lukas Stöckli
   ```

## Development setup

```bash
uv venv && uv pip install -e ".[server,dev]"
uv run pytest                 # tests
uv run ruff check . && uv run ruff format .
cd frontend && npm install && npm run typecheck
```

## Ways to contribute

- **New nodes**: see the example in `src/ifcwizard/core/node.py`. Put them in
  `src/ifcwizard/nodes/`, add a test in `tests/`.
- **Improve generated nodes**: pick a module in
  [docs/IFCOPENSHELL_COVERAGE.md](docs/IFCOPENSHELL_COVERAGE.md), test its
  nodes, fix untyped (`any`) ports, or write a friendly node for it.
- **Translations**: `frontend/src/i18n/index.ts`.
- **Example graphs**: `examples/` (they are tested automatically).

## Writing a plugin instead

Nodes that are specific to your company can live in your own package. Add an
entry point to its `pyproject.toml`:

```toml
[project.entry-points."ifcwizard.nodes"]
my_nodes = "my_package.nodes:register"
```

Note: a plugin that is loaded into IFC Wizard forms one program with it. If you
distribute the plugin, the AGPL normally applies to it as well. For
closed-source plugins, ask about a commercial license (see [README](README.md#license)).

## Pull requests

- One topic per pull request, with a short description of *why*
- Tests pass (`pytest`), lint is clean (`ruff`), frontend type-checks
- Node `type_id`s are permanent. Never rename them, because saved graphs depend on them.
