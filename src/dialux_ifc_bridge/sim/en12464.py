"""EN 12464-1 room type mapping and lighting requirements."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

_CONFIG_PATH = Path(__file__).resolve().parents[1] / "config" / "en12464_rooms.yaml"


def load_en12464_config(config_path: str | Path | None = None) -> dict[str, Any]:
    """Load EN 12464-1 room type configuration."""
    path = Path(config_path) if config_path else _CONFIG_PATH
    if not path.is_file():
        return {"room_types": {}, "DEFAULT": {}}
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def classify_room_en12464(
    space: Any,
    psets: dict[str, Any],
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Classify a space into EN 12464-1 room type and return lighting requirements.
    
    Priority:
    1. IfcSpace.PredefinedType
    2. IfcSpace.Name / LongName pattern matching
    3. Pset_SpaceCommon / Pset_SpaceOccupancy
    4. DEFAULT fallback
    """
    cfg = config or load_en12464_config()
    room_types = cfg.get("room_types", {})
    default = cfg.get("DEFAULT", {})
    
    # Get IFC predefined type
    predefined = str(getattr(space, "PredefinedType", None) or "").upper()
    name = str(getattr(space, "Name", None) or "").lower()
    long_name = str(getattr(space, "LongName", None) or "").lower()
    
    # Try exact predefined type match
    for rtype, rdata in room_types.items():
        if predefined in [t.upper() for t in rdata.get("ifc_predefined_types", [])]:
            result = dict(rdata)
            result["room_type"] = rtype
            result["classification_source"] = "ifc_predefined_type"
            result["confidence"] = rdata.get("confidence", "assumed")
            return result
    
    # Try name pattern matching
    for rtype, rdata in room_types.items():
        for pattern in rdata.get("ifc_name_patterns", []):
            if pattern.lower() in name or pattern.lower() in long_name:
                result = dict(rdata)
                result["room_type"] = rtype
                result["classification_source"] = "name_pattern"
                result["confidence"] = rdata.get("confidence", "assumed")
                return result
    
    # Try Pset_SpaceCommon / Pset_SpaceOccupancy
    pset_occupancy = psets.get("Pset_SpaceOccupancy") or psets.get("Pset_SpaceCommon") or {}
    for key in ("OccupancyType", "SpaceType", "RoomType"):
        if key in pset_occupancy and pset_occupancy[key]:
            occ_value = str(pset_occupancy[key]).upper()
            for rtype, rdata in room_types.items():
                if occ_value in [t.upper() for t in rdata.get("ifc_predefined_types", [])]:
                    result = dict(rdata)
                    result["room_type"] = rtype
                    result["classification_source"] = f"pset:{key}"
                    result["confidence"] = "from_ifc"
                    return result
    
    # Default fallback
    result = dict(default)
    result["room_type"] = "DEFAULT"
    result["classification_source"] = "default_fallback"
    result["confidence"] = "assumed"
    return result