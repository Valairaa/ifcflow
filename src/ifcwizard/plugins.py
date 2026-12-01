# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Plugin system: other Python packages can add their own nodes.

A plugin declares an entry point in its own ``pyproject.toml``::

    [project.entry-points."ifcwizard.nodes"]
    my_plugin = "my_package.nodes:register"

and provides the function::

    def register(registry):
        registry.register(MyNode)

When IFC Wizard starts, :func:`load_plugins` finds and calls all of them.
Note: plugins are separate works with their own license; see CONTRIBUTING.md.
"""

from __future__ import annotations

import logging
from importlib.metadata import entry_points

from ifcwizard.core.registry import NodeRegistry

logger = logging.getLogger(__name__)

ENTRY_POINT_GROUP = "ifcwizard.nodes"


def load_plugins(registry: NodeRegistry) -> list[str]:
    """Call ``register(registry)`` of every installed plugin. Returns their names."""
    loaded = []
    for entry_point in entry_points(group=ENTRY_POINT_GROUP):
        try:
            register = entry_point.load()
            register(registry)
            loaded.append(entry_point.name)
        except Exception:  # a broken plugin must not stop IFC Wizard
            logger.exception("Plugin '%s' could not be loaded", entry_point.name)
    if loaded:
        logger.info("Loaded plugins: %s", ", ".join(loaded))
    return loaded
