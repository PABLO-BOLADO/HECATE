"""Descubrimiento de nodos por mDNS (zeroconf opcional)."""

from __future__ import annotations

from hecate.discovery.mdns_discovery import (
    SERVICE_TYPE,
    DiscoveredNode,
    DiscoveryError,
    DiscoveryUnavailable,
    MdnsDiscovery,
    NodeRegistry,
)

__all__ = [
    "SERVICE_TYPE",
    "DiscoveredNode",
    "DiscoveryError",
    "DiscoveryUnavailable",
    "MdnsDiscovery",
    "NodeRegistry",
]
