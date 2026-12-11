"""DIALux Native Adapters — capability-based adapter selection with version fallback."""

from __future__ import annotations

from .dialux_native import (
    DialuxNativeAdapter,
    DialuxNativeAdapterV2,
    DialuxCapabilities,
    DialuxVersion,
    get_adapter,
    probe_dialux_installation,
    verify_adapter,
)

__all__ = [
    "DialuxNativeAdapter",
    "DialuxNativeAdapterV2",
    "DialuxCapabilities",
    "DialuxVersion",
    "get_adapter",
    "probe_dialux_installation",
    "verify_adapter",
]