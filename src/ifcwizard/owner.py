# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Owner history, so new elements can also be created in IFC2X3 models.

In IFC2X3 every object (wall, pset, relation, ...) MUST say who created it
with which application (``IfcOwnerHistory``). IfcOpenShell asks two
functions for that, which every application has to provide:
``ifcopenshell.api.owner.settings.get_user`` and ``get_application``.

IFC Wizard's versions:

* If the model already has a user / an application (most IFC2X3 files from
  other tools do), that one is used. Nothing new is added.
* Otherwise, only for IFC2X3, a neutral user "IFC Wizard" and the application
  "IFC Wizard" are added once.
* IFC4 / IFC4X3: owner history is optional there and not recommended, so
  nothing is created (same as IfcOpenShell's default).

A host application (e.g. bimvibe) can set its own logged-in user with
:func:`set_user`.
"""

from __future__ import annotations

import ifcopenshell
import ifcopenshell.api.owner
import ifcopenshell.api.owner.settings

from ifcwizard import __version__

_user_name: tuple[str, str] = ("IFC Wizard", "User")  # (given name, family name)
_organisation: str = "IFC Wizard"


def set_user(given_name: str, family_name: str, organisation: str) -> None:
    """Name the person and organisation written into new IFC2X3 owner histories."""
    global _user_name, _organisation
    _user_name = (given_name, family_name)
    _organisation = organisation


def get_user(file: ifcopenshell.file) -> ifcopenshell.entity_instance | None:
    """The user of new objects: the model's existing one, or "IFC Wizard" for IFC2X3."""
    existing = next(iter(file.by_type("IfcPersonAndOrganization")), None)
    if existing is not None or file.schema != "IFC2X3":
        return existing
    given, family = _user_name
    person = ifcopenshell.api.owner.add_person(
        file, identification=f"{given}{family}", family_name=family, given_name=given
    )
    organisation = ifcopenshell.api.owner.add_organisation(
        file, identification=_organisation, name=_organisation
    )
    return ifcopenshell.api.owner.add_person_and_organisation(
        file, person=person, organisation=organisation
    )


def get_application(file: ifcopenshell.file) -> ifcopenshell.entity_instance | None:
    """The application of new objects: the model's existing one, or "IFC Wizard" for IFC2X3."""
    existing = next(iter(file.by_type("IfcApplication")), None)
    if existing is not None or file.schema != "IFC2X3":
        return existing
    developer = next(iter(file.by_type("IfcOrganization")), None) or (
        ifcopenshell.api.owner.add_organisation(
            file, identification="IFC Wizard", name="IFC Wizard"
        )
    )
    return ifcopenshell.api.owner.add_application(
        file,
        application_developer=developer,
        version=__version__,
        application_full_name="IFC Wizard",
        application_identifier="IFC Wizard",
    )


def fill_missing(file: ifcopenshell.file) -> int:
    """IFC2X3: give every object without an owner history one. Returns how many.

    Some IfcOpenShell functions create relations without an owner history
    (e.g. classification.add_reference). That is fine in IFC4, but invalid
    in IFC2X3, so Save IFC calls this before writing.
    """
    if file.schema != "IFC2X3":
        return 0
    missing = [e for e in file.by_type("IfcRoot") if e.OwnerHistory is None]
    if missing:
        history = ifcopenshell.api.owner.create_owner_history(file)
        for entity in missing:
            entity.OwnerHistory = history
    return len(missing)


def install() -> None:
    """Tell IfcOpenShell to use the functions above (called when the nodes load)."""
    ifcopenshell.api.owner.settings.get_user = get_user
    ifcopenshell.api.owner.settings.get_application = get_application
