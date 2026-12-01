# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""In the browser every file lands in the workspace, so it can be downloaded."""

from __future__ import annotations

import pytest

from ifcflow.workspace import resolve


@pytest.mark.parametrize(
    "given", ["model.ifc", "out/model.ifc", "C:\\Projekt\\model.ifc", "/home/me/model.ifc"]
)
def test_browser_keeps_only_the_file_name(given, tmp_path, monkeypatch):
    monkeypatch.setenv("IFCFLOW_WORKSPACE", str(tmp_path))
    monkeypatch.setenv("IFCFLOW_FLAT_WORKSPACE", "1")
    assert resolve(given) == tmp_path.resolve() / "model.ifc"


def test_local_use_keeps_folders(tmp_path, monkeypatch):
    monkeypatch.setenv("IFCFLOW_WORKSPACE", str(tmp_path))
    monkeypatch.delenv("IFCFLOW_FLAT_WORKSPACE", raising=False)
    assert resolve("out/model.ifc") == tmp_path.resolve() / "out" / "model.ifc"
