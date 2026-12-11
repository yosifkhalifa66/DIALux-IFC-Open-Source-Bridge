"""Material physics mapping loader and IFC Pset_MaterialCommon/WindowCommon resolver."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

_DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "material_map.yaml"


def load_material_map(config_path: str | Path | None = None) -> dict[str, Any]:
    path = Path(config_path) if config_path is not None else _DEFAULT_CONFIG_PATH
    if not path.is_file():
        return {"defaults_by_ifc_class": {"Default": {"reflectance": 0.50, "transmittance": 0.0, "g_value": 0.0, "u_value": None, "confidence": "assumed"}}, "materials": {}}
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return {
        "defaults_by_ifc_class": dict(data.get("defaults_by_ifc_class") or {}),
        "materials": {str(k).casefold(): dict(v) for k, v in (data.get("materials") or {}).items()},
    }


def resolve_material_physics(
    *,
    ifc_class: str,
    material_names: list[str],
    psets: dict[str, Any],
    material_map: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Resolve physical optical/thermal properties with explicit confidence provenance."""
    table = material_map if material_map is not None else load_material_map()
    defaults_map = table.get("defaults_by_ifc_class") or {}
    mat_entries = table.get("materials") or {}

    base = dict(defaults_map.get(ifc_class) or defaults_map.get("Default") or {
        "reflectance": 0.50,
        "transmittance": 0.0,
        "g_value": 0.0,
        "u_value": None,
        "confidence": "assumed",
    })
    source = f"assumed:{ifc_class}"

    # Match by material name substring in config/material_map.yaml
    for mat_name in material_names:
        low = str(mat_name).casefold()
        for key, entry in mat_entries.items():
            if key in low:
                base.update({k: v for k, v in entry.items() if v is not None or k == "u_value"})
                source = f"material_map:{key}"
                break

    # Override from IFC Pset_MaterialCommon / Pset_WindowCommon / Pset_DoorCommon where present
    confidence = str(base.get("confidence") or "assumed")
    pset_common = psets.get("Pset_MaterialCommon") or {}
    pset_mat_optical = psets.get("Pset_MaterialOptical") or {}
    pset_win = psets.get("Pset_WindowCommon") or {}
    pset_door = psets.get("Pset_DoorCommon") or {}

    if "VisibleLightReflectance" in pset_mat_optical and pset_mat_optical["VisibleLightReflectance"] is not None:
        base["reflectance"] = float(pset_mat_optical["VisibleLightReflectance"])
        confidence = "from_ifc"
        source = "Pset_MaterialOptical.VisibleLightReflectance"
    elif "Reflectance" in pset_common and pset_common["Reflectance"] is not None:
        base["reflectance"] = float(pset_common["Reflectance"])
        confidence = "from_ifc"
        source = "Pset_MaterialCommon.Reflectance"

    if "VisibleLightTransmittance" in pset_win and pset_win["VisibleLightTransmittance"] is not None:
        base["transmittance"] = float(pset_win["VisibleLightTransmittance"])
        confidence = "from_ifc"
        source = "Pset_WindowCommon.VisibleLightTransmittance"
    elif "SolarHeatGainTransmittance" in pset_win and pset_win["SolarHeatGainTransmittance"] is not None:
        base["g_value"] = float(pset_win["SolarHeatGainTransmittance"])
        confidence = "from_ifc"

    if "ThermalTransmittance" in pset_win and pset_win["ThermalTransmittance"] is not None:
        base["u_value"] = float(pset_win["ThermalTransmittance"])
        confidence = "from_ifc"
    elif "ThermalTransmittance" in pset_door and pset_door["ThermalTransmittance"] is not None:
        base["u_value"] = float(pset_door["ThermalTransmittance"])
        confidence = "from_ifc"

    return {
        "reflectance": float(base.get("reflectance", 0.50)),
        "transmittance": float(base.get("transmittance", 0.0)),
        "g_value": float(base.get("g_value", 0.0)),
        "u_value": float(base["u_value"]) if base.get("u_value") is not None else None,
        "confidence": confidence,
        "source": source,
    }
