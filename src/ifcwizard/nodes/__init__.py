# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Built-in nodes.

Importing a module with ``@register_node`` classes adds them to the global
registry. :func:`load_builtin_nodes` does that for all built-in modules, the
generated IfcOpenShell nodes and installed plugins.
"""

from __future__ import annotations

import logging

from ifcwizard.core.registry import NodeRegistry, registry

logger = logging.getLogger(__name__)

# Remembers which optional parts are already loaded (keeps the call idempotent).
_loaded: set[str] = set()


def load_builtin_nodes(
    target: NodeRegistry = registry,
    *,
    include_generated: bool = True,
    include_plugins: bool = True,
) -> NodeRegistry:
    """Fill the registry with all nodes. Safe to call more than once.

    Args:
        target: Registry for generated nodes and plugins (normally the global one).
        include_generated: Also create nodes for every IfcOpenShell function.
        include_plugins: Also load nodes from installed plugins.
    """
    from ifcwizard import owner

    owner.install()  # IFC2X3 needs an owner history for every new object
    # These imports register the hand-written nodes in the global registry.
    from ifcwizard.nodes import (  # noqa: F401
        checks,
        classify,
        data,
        elements,
        exchange,
        filter,
        geometry,
        ifc,
        layers,
        lists,
        logic,
        mapping,
        math,
        params,
        patch,
        quantities,
        script,
        structure,
        vector,
        view,
        zones,
    )

    if include_generated and "generated" not in _loaded:
        from ifcwizard.nodes.generated import register_generated_nodes
        from ifcwizard.nodes.patch import register_patch_recipes

        register_generated_nodes(target)
        register_patch_recipes(target)
        _loaded.add("generated")
    if include_plugins and "plugins" not in _loaded:
        from ifcwizard.plugins import load_plugins

        load_plugins(target)
        _loaded.add("plugins")
    return target
