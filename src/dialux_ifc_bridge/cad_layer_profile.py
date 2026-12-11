"""CAD Layer Role Profile Loader

Loads and manages layer role profiles from YAML configuration files.
Replaces hardcoded PLAN_LAYER_HINTS with configurable, user-editable profiles.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import yaml


@dataclass
class LayerRoleProfile:
    """A single layer role profile with pattern matching and priority."""

    name: str
    patterns: list[str]
    priority: int
    description: str = ""

    def matches(self, layer_name: str) -> bool:
        """Check if layer name matches any pattern (case-insensitive substring)."""
        layer_lower = layer_name.casefold()
        return any(pattern.casefold() in layer_lower for pattern in self.patterns)


@dataclass
class CADLayerProfile:
    """Complete CAD layer role profile configuration."""

    version: int = 1
    _name: str = "default"  # Profile name for tracking
    wall_layers: LayerRoleProfile = field(default_factory=lambda: LayerRoleProfile("wall_layers", [], 100))
    door_layers: LayerRoleProfile = field(default_factory=lambda: LayerRoleProfile("door_layers", [], 80))
    window_layers: LayerRoleProfile = field(default_factory=lambda: LayerRoleProfile("window_layers", [], 70))
    label_layers: LayerRoleProfile = field(default_factory=lambda: LayerRoleProfile("label_layers", [], 60))
    hatch_layers: LayerRoleProfile = field(default_factory=lambda: LayerRoleProfile("hatch_layers", [], 50))
    structural_layers: LayerRoleProfile = field(default_factory=lambda: LayerRoleProfile("structural_layers", [], 40))
    ceiling_layers: LayerRoleProfile = field(default_factory=lambda: LayerRoleProfile("ceiling_layers", [], 10))
    furniture_layers: LayerRoleProfile = field(default_factory=lambda: LayerRoleProfile("furniture_layers", [], 5))
    annotation_layers: LayerRoleProfile = field(default_factory=lambda: LayerRoleProfile("annotation_layers", [], 0))
    ignore_layers: LayerRoleProfile = field(default_factory=lambda: LayerRoleProfile("ignore_layers", [], -100))

    # Mapping from role name to profile for iteration
    _roles: dict[str, LayerRoleProfile] = field(init=False, repr=False)

    def __post_init__(self):
        self._roles = {
            "wall_layers": self.wall_layers,
            "door_layers": self.door_layers,
            "window_layers": self.window_layers,
            "label_layers": self.label_layers,
            "hatch_layers": self.hatch_layers,
            "structural_layers": self.structural_layers,
            "ceiling_layers": self.ceiling_layers,
            "furniture_layers": self.furniture_layers,
            "annotation_layers": self.annotation_layers,
            "ignore_layers": self.ignore_layers,
        }

    def get_role(self, layer_name: str) -> Optional[str]:
        """Get the highest-priority role that matches the layer name."""
        matches = []
        for role_name, profile in self._roles.items():
            if profile.matches(layer_name):
                matches.append((profile.priority, role_name, profile))
        if not matches:
            return None
        matches.sort(key=lambda x: x[0], reverse=True)
        return matches[0][1]

    def get_priority(self, layer_name: str) -> int:
        """Get the priority of the best-matching role for a layer."""
        role = self.get_role(layer_name)
        if role is None:
            return -999
        return self._roles[role].priority

    def is_architectural(self, layer_name: str) -> bool:
        """Check if layer is architectural (wall, door, window, label, hatch, structural)."""
        role = self.get_role(layer_name)
        return role in {
            "wall_layers", "door_layers", "window_layers",
            "label_layers", "hatch_layers", "structural_layers"
        }

    def is_excluded(self, layer_name: str) -> bool:
        """Check if layer should be excluded from room detection."""
        role = self.get_role(layer_name)
        return role in {"ceiling_layers", "furniture_layers", "annotation_layers", "ignore_layers"}

    def get_architectural_layer_names(self, document_layers: list[str]) -> set[str]:
        """Get all layer names that are architectural (for room boundary detection)."""
        return {layer for layer in document_layers if self.is_architectural(layer)}


class LayerProfileLoader:
    """Loads and caches layer role profiles from YAML files."""

    def __init__(self, profile_dir: Optional[Path] = None):
        if profile_dir is None:
            # Default to config/cad_layer_profiles relative to project root
            self.profile_dir = Path(__file__).resolve().parents[2] / "config" / "cad_layer_profiles"
        else:
            self.profile_dir = profile_dir
        self._cache: dict[str, CADLayerProfile] = {}

    def load(self, profile_name: str = "default") -> CADLayerProfile:
        """Load a profile by name (without .yaml extension)."""
        if profile_name in self._cache:
            return self._cache[profile_name]

        profile_path = self.profile_dir / f"{profile_name}.yaml"
        if not profile_path.is_file():
            # Fall back to default
            profile_path = self.profile_dir / "default.yaml"

        with open(profile_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)

        profile = self._parse_profile(data, profile_name)
        self._cache[profile_name] = profile
        return profile

    def _parse_profile(self, data: dict[str, Any], profile_name: str = "default") -> CADLayerProfile:
        """Parse YAML data into CADLayerProfile."""
        profile = CADLayerProfile()
        profile.version = data.get("version", 1)
        profile._name = profile_name

        # Parse each role
        role_fields = [
            "wall_layers", "door_layers", "window_layers", "label_layers",
            "hatch_layers", "structural_layers", "ceiling_layers",
            "furniture_layers", "annotation_layers", "ignore_layers"
        ]

        for role_field in role_fields:
            role_data = data.get(role_field, [])
            if isinstance(role_data, list):
                patterns = [str(p) for p in role_data if p]
            else:
                patterns = []

            priority = data.get("role_priority", {}).get(role_field, 0)
            setattr(profile, role_field, LayerRoleProfile(
                name=role_field,
                patterns=patterns,
                priority=priority,
                description=f"Auto-loaded from profile"
            ))

        # Rebuild _roles mapping
        profile._roles = {
            "wall_layers": profile.wall_layers,
            "door_layers": profile.door_layers,
            "window_layers": profile.window_layers,
            "label_layers": profile.label_layers,
            "hatch_layers": profile.hatch_layers,
            "structural_layers": profile.structural_layers,
            "ceiling_layers": profile.ceiling_layers,
            "furniture_layers": profile.furniture_layers,
            "annotation_layers": profile.annotation_layers,
            "ignore_layers": profile.ignore_layers,
        }

        return profile

    def list_profiles(self) -> list[str]:
        """List available profile names."""
        return [p.stem for p in self.profile_dir.glob("*.yaml")]

    def save_profile(self, profile: CADLayerProfile, profile_name: str) -> None:
        """Save a profile to YAML file."""
        data = {
            "version": profile.version,
            "wall_layers": profile.wall_layers.patterns,
            "door_layers": profile.door_layers.patterns,
            "window_layers": profile.window_layers.patterns,
            "label_layers": profile.label_layers.patterns,
            "hatch_layers": profile.hatch_layers.patterns,
            "structural_layers": profile.structural_layers.patterns,
            "ceiling_layers": profile.ceiling_layers.patterns,
            "furniture_layers": profile.furniture_layers.patterns,
            "annotation_layers": profile.annotation_layers.patterns,
            "ignore_layers": profile.ignore_layers.patterns,
            "role_priority": {
                "wall_layers": profile.wall_layers.priority,
                "door_layers": profile.door_layers.priority,
                "window_layers": profile.window_layers.priority,
                "label_layers": profile.label_layers.priority,
                "hatch_layers": profile.hatch_layers.priority,
                "structural_layers": profile.structural_layers.priority,
                "ceiling_layers": profile.ceiling_layers.priority,
                "furniture_layers": profile.furniture_layers.priority,
                "annotation_layers": profile.annotation_layers.priority,
                "ignore_layers": profile.ignore_layers.priority,
            }
        }
        profile_path = self.profile_dir / f"{profile_name}.yaml"
        with open(profile_path, "w", encoding="utf-8") as f:
            yaml.dump(data, f, default_flow_style=False, sort_keys=False, allow_unicode=True)


# Global loader instance
_loader = LayerProfileLoader()


def get_layer_profile_loader() -> LayerProfileLoader:
    return _loader


def load_layer_profile(profile_name: str = "default") -> CADLayerProfile:
    """Convenience function to load a layer profile."""
    return _loader.load(profile_name)