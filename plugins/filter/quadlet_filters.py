"""Filters supporting the quadlet role's declarative service/network definitions."""

from collections.abc import Mapping
from typing import Any

import ansible.errors

try:
    AnsibleTypeError = ansible.errors.AnsibleTypeError  # type: ignore
except AttributeError:
    AnsibleTypeError = ansible.errors.AnsibleFilterTypeError


def quadlet_networks_to_create(
    definition: Mapping[str, Any], default_network_name: str
):
    """Return the networks to render for a quadlet definition.

    Includes every explicitly defined network, plus a synthesized bridge
    network named `default_network_name` when at least one service does
    not declare its own `networks`, unless a network by that name is
    already defined explicitly.
    """
    if not isinstance(definition, Mapping):
        raise AnsibleTypeError(
            f"quadlet_networks_to_create requires a dictionary, got {type(definition)} instead."
        )

    networks = list(definition.get("networks") or [])
    explicit_names = {network["name"] for network in networks}
    needs_default = any(
        not (service.get("networks") or [])
        for service in definition.get("services") or []
    )

    if needs_default and default_network_name not in explicit_names:
        networks.append({"name": default_network_name, "driver": "bridge"})

    return [network for network in networks if not network.get("external")]


def quadlet_external_network_names(definition: Mapping[str, Any]):
    """Return the names of networks marked external.

    These are assumed to already exist outside this definition, so they are
    not rendered as quadlet network units, and services referencing them by
    name must not have `.network` appended.
    """
    if not isinstance(definition, Mapping):
        raise AnsibleTypeError(
            f"quadlet_external_network_names requires a dictionary, got {type(definition)} instead."
        )

    return [
        network["name"]
        for network in definition.get("networks") or []
        if network.get("external")
    ]


class FilterModule:
    """Quadlet role filters."""

    def filters(self):
        """Get the filter name to method mapping."""
        return {
            "quadlet_networks_to_create": quadlet_networks_to_create,
            "quadlet_external_network_names": quadlet_external_network_names,
        }
