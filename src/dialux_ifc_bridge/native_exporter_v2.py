"""Create a DIALux evo project with native carriers from SIM (Phase 2)."""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from datetime import date
from pathlib import Path
from typing import Any, Callable

import yaml

from .coordinate_transform import CoordinateTransform
from .dialux_bridge import find_dialux_executable
from .sim import SimModel
from .utils import logger
from .uld_exporter import DialuxUldExporter, export_uld_from_sim
from .lighting_csv_exporter import LightingCsvExporter, export_lighting_csv_from_sim
from .results_writeback import ResultsWriteback, write_results_to_ifc
from .adapters import get_adapter, verify_adapter, DialuxNativeAdapter

ProgressCallback = Callable[[float, str], None]
NATIVE_HOST_NAME = "DialuxIfcNativeHost.exe"

# EN 12464-1 room typing config
EN12464_CONFIG_PATH = Path(__file__).resolve().parents[1] / "config" / "en12464_rooms.yaml"

def load_en12464_config() -> dict[str, Any]:
    """Load EN 12464-1 room type configuration."""
    if EN12464_CONFIG_PATH.is_file():
        with open(EN12464_CONFIG_PATH, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)
    return {"room_types": {}, "mapping_rules": []}


def map_space_to_en12464_type(space: Any, config: dict[str, Any]) -> dict[str, Any]:
    """Map IFC space to EN 12464-1 room type based on name/occupancy."""
    room_types = config.get("room_types", {})
    
    # Build searchable strings from space properties
    searchable = " ".join(filter(None, [
        getattr(space, "name", "") or "",
        getattr(space, "occupancy_type", "") or "",
        getattr(space, "predefined_type", "") or "",
        getattr(space, "composition_type", "") or "",
    ])).lower()
    
    # 1. Exact match on predefined_type or occupancy_type
    for rt_name, rt_data in room_types.items():
        if rt_name == "Default":
            continue
        if rt_name.lower() == searchable.strip():
            return {**rt_data, "room_type_name": rt_name, "match_method": "exact"}
    
    # 2. Keyword match
    for rt_name, rt_data in room_types.items():
        if rt_name == "Default":
            continue
        keywords = rt_data.get("ifc_keywords", [])
        for kw in keywords:
            if kw.lower() in searchable:
                return {**rt_data, "room_type_name": rt_name, "match_method": "keyword"}
    
    # 3. Fallback to Default
    default = room_types.get("Default", {})
    return {**default, "room_type_name": "Default", "match_method": "fallback"}


def build_native_model_plan_from_sim(
    sim: SimModel,
    *,
    coordinate_transform: CoordinateTransform | None = None,
    workplane_m: float = 0.85,
    include_native_geometry: bool = True,
    progress_callback: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
) -> dict[str, Any]:
    """Build native DIALux project plan from SIM."""
    
    if not sim.spaces:
        raise ValueError("SIM contains no spaces to create in DIALux.")
    if not math.isfinite(workplane_m) or workplane_m <= 0:
        raise ValueError("The room workplane must be a finite height greater than zero.")

    # Create coordinate transform if not provided
    if coordinate_transform is None:
        room_contours = [s.contour_outer_m for s in sim.spaces.values() if s.contour_outer_m]
        if room_contours:
            coordinate_transform = CoordinateTransform.centered_on_room_contours(
                room_contours,
                source_unit_to_meters=1.0,  # SIM is already in metres
                output_units_per_meter=1.0,
            )
        else:
            coordinate_transform = CoordinateTransform(
                source_unit_to_meters=1.0,
                origin_offset_m=(0.0, 0.0, 0.0),
            )

    # Load EN 12464-1 config
    en12464_config = load_en12464_config()

    # Group spaces by storey
    storey_groups: dict[str, list[SimSpace]] = {}
    for space in sim.spaces.values():
        storey_guid = space.storey_guid
        if storey_guid and storey_guid in sim.storeys:
            storey = sim.storeys[storey_guid]
            storey_groups.setdefault(storey.name, []).append(space)

    storeys: list[dict[str, Any]] = []
    
    for storey_name, spaces in storey_groups.items():
        storey = sim.storeys[next(s.ifc_guid for s in sim.storeys.values() if s.name == storey_name)]
        
        # Storey elevation and height
        elevation = storey.elevation_m
        height = storey.height_m if storey.height_m and storey.height_m > workplane_m else 3.0
        
        native_rooms = []
        for space in spaces:
            # Map space to EN 12464-1 room type
            en12464_mapping = map_space_to_en12464_type(space, en12464_config)
            # Transform contour to project coordinates
            outer_contour = [
                list(coordinate_transform.to_project_xy((float(x), float(y))))
                for x, y in space.contour_outer_m
            ]
            inner_contours = [
                [list(coordinate_transform.to_project_xy((float(x), float(y)))) for x, y in inner]
                for inner in space.contour_inner_m
            ]
            
            # Get space boundaries for this space (room surfaces)
            space_boundaries = sim.get_boundaries_for_space(space.ifc_guid)
            
            # Build surface list: each boundary links to an element with orientation
            room_surfaces = []
            for sb in space_boundaries:
                elem = sim.get_element(sb.element_guid)
                if elem and hasattr(elem, 'ifc_class'):
                    room_surfaces.append({
                        "boundary_guid": sb.ifc_guid,
                        "element_guid": sb.element_guid,
                        "element_class": elem.ifc_class,
                        "level": sb.level,
                        "physical_or_virtual": sb.physical_or_virtual,
                        "internal_or_external": sb.internal_or_external,
                        "corresponding_boundary_guid": sb.corresponding_boundary_guid,
                    })
            
            native_rooms.append({
                "name": space.name[:80],
                "ifc_global_id": space.ifc_guid,
                "source_name": space.name,
                "source_ifc_storey": storey_name,
                "floor_z_m": space.floor_z_m,
                "height_m": space.height_m,
                "outer_contour": outer_contour,
                "inner_contours": inner_contours,
                "en12464": space.geometry_diagnostics.get("en12464", {}),
                "occupancy_type": space.occupancy_type,
                "target_em_lux": space.target_em_lux,
                "maintenance_factor": space.maintenance_factor,
                "ugr_limit": space.ugr_limit,
                "emergency_lighting": space.emergency_lighting,
                "surfaces": room_surfaces,  # Room surfaces from IfcRelSpaceBoundary
                "en12464_type": en12464_mapping.get("room_type_name", "Default"),
                "en12464_target_em_lux": en12464_mapping.get("target_em_lux"),
                "en12464_uo_min": en12464_mapping.get("uo_min"),
                "en12464_ugr_limit": en12464_mapping.get("ugr_limit"),
                "en12464_maintenance_factor": en12464_mapping.get("maintenance_factor"),
                "en12464_calc_grid_spacing_m": en12464_mapping.get("calc_grid_spacing_m"),
                "en12464_emergency_lighting": en12464_mapping.get("emergency_lighting"),
                "en12464_confidence": en12464_mapping.get("confidence", "assumed"),
                "en12464_match_method": en12464_mapping.get("match_method", "fallback"),
            })
        
        storeys.append({
            "name": storey_name[:80],
            "ifc_guid": storey.ifc_guid,
            "elevation_m": coordinate_transform.to_project_elevation(elevation),
            "height_m": height,
            "rooms": native_rooms,
        })
    
    storeys.sort(key=lambda s: (s["elevation_m"], s["name"].casefold()))
    
    # Adjust storey heights based on next storey
    for i, storey in enumerate(storeys[:-1]):
        next_elevation = storeys[i + 1]["elevation_m"]
        floor_gap = next_elevation - storey["elevation_m"]
        if floor_gap > 0.05:
            storey["height_m"] = floor_gap
    if storeys and storeys[-1]["height_m"] <= workplane_m:
        storeys[-1]["height_m"] = workplane_m + 0.1

    # Validate room names are unique
    used_names: set[str] = set()
    for storey in storeys:
        for room in storey["rooms"]:
            base = room["name"].strip() or "Room"
            candidate = base
            suffix = 2
            while candidate.casefold() in used_names:
                candidate = f"{base} ({suffix})"
                suffix += 1
            used_names.add(candidate.casefold())
            room["name"] = candidate

    # Build native elements from SIM elements
    native_elements: list[dict[str, Any]] = []
    native_warnings: list[str] = []
    
    if include_native_geometry:
        # Group elements by storey for native creation
        elements_by_storey: dict[str, list[SimElement]] = {}
        for elem in sim.elements.values():
            if elem.storey_guid and elem.storey_guid in sim.storeys:
                storey_name = sim.storeys[elem.storey_guid].name
                elements_by_storey.setdefault(storey_name, []).append(elem)
        
        # Plan native carriers based on element type and Phase 0 capability
        for storey_name, elements in elements_by_storey.items():
            storey_elevation = next((s["elevation_m"] for s in storeys if s["name"] == storey_name), 0.0)
            
            for elem in elements:
                if cancel_event and cancel_event.is_set():
                    raise InterruptedError("Native geometry planning cancelled")
                
                carrier_plan = _plan_native_carrier(elem, sim, storey_name, storey_elevation, coordinate_transform)
                if carrier_plan:
                    native_elements.append(carrier_plan)
                else:
                    native_warnings.append(f"No native carrier for {elem.ifc_class} {elem.ifc_guid}")

    # Site info
    site = sim.site
    site_info = {
        "location": site.name if site else "IFC import location",
        "latitude_degrees": site.latitude_deg if site else None,
        "longitude_degrees": site.longitude_deg if site else None,
    }

    return {
        "project_name": sim.project.name if sim.project else "DIALux Building",
        "site": site_info,
        "workplane_m": workplane_m,
        "coordinate_transform": coordinate_transform.to_metadata(),
        "native_elements": native_elements,
        "native_geometry_warnings": native_warnings,
        "storeys": storeys,
    }


def _plan_native_carrier(
    elem: SimElement,
    sim: SimModel,
    storey_name: str,
    storey_elevation: float,
    transform: CoordinateTransform,
) -> dict[str, Any] | None:
    """Plan native carrier for an element based on Phase 0 capability matrix."""
    
    ifc_class = elem.ifc_class
    guid = elem.ifc_guid
    
    # Serialize element to JSON-compatible dict
    elem_json = {
        "ifc_guid": elem.ifc_guid,
        "ifc_class": elem.ifc_class,
        "name": elem.name,
        "storey_guid": elem.storey_guid,
        "bounds_m": elem.bounds_m,
        "material_layersets": [
            {
                "guid": ls.guid,
                "name": ls.name,
                "layers": [
                    {
                        "name": l.name,
                        "thickness_m": l.thickness_m,
                        "material_guid": l.material_guid,
                        "reflectance": l.reflectance,
                        "transmittance": l.transmittance,
                        "g_value": l.g_value,
                        "u_value": l.u_value,
                        "physics_confidence": l.physics_confidence,
                        "physics_source": l.physics_source,
                    }
                    for l in ls.layers
                ],
                "total_thickness_m": ls.total_thickness_m,
            }
            for ls in elem.material_layersets
        ],
        "material_layers": [
            {
                "name": l.name,
                "thickness_m": l.thickness_m,
                "material_guid": l.material_guid,
                "reflectance": l.reflectance,
                "transmittance": l.transmittance,
                "g_value": l.g_value,
                "u_value": l.u_value,
                "physics_confidence": l.physics_confidence,
                "physics_source": l.physics_source,
            }
            for l in elem.material_layers
        ],
        "psets": elem.psets,
        "qtos": elem.qtos,
        "relationships": {
            "container_guid": elem.relationships.container_guid,
            "voids_guids": elem.relationships.voids_guids,
            "fills_guids": elem.relationships.fills_guids,
            "aggregate_guids": elem.relationships.aggregate_guids,
            "component_guids": elem.relationships.component_guids,
            "boundary_guids": elem.relationships.boundary_guids,
            "zone_guids": elem.relationships.zone_guids,
            "system_guids": elem.relationships.system_guids,
            "group_guids": elem.relationships.group_guids,
            "type_guid": elem.relationships.type_guid,
        },
        "placement": {
            "location_m": elem.placement.location_m,
            "axis_dir": elem.placement.axis_dir,
            "ref_dir": elem.placement.ref_dir,
        } if elem.placement else None,
        "native_carrier": elem.native_carrier,
        "native_carrier_reason": elem.native_carrier_reason,
    }
    
    # Native carriers that work (per Phase 0 matrix)
    if ifc_class in ("IfcSlab", "IfcRoof"):
        return {
            "type": "FloorSlab",
            "ifc_guid": guid,
            "storey": storey_name,
            "storey_elevation": storey_elevation,
            "elem": json.dumps(elem_json),
            "thickness": _get_thickness(elem),
        }
    
    if ifc_class in ("IfcCovering",):
        # Check if ceiling or floor covering
        if _is_ceiling_covering(elem):
            return {
                "type": "SuspendedCeiling",
                "ifc_guid": guid,
                "storey": storey_name,
                "elem": json.dumps(elem_json),
                "height_above_floor": 2.4,  # Typical
            }
    
    if ifc_class in ("IfcColumn",):
        return {
            "type": "Column",
            "ifc_guid": guid,
            "storey": storey_name,
            "elem": json.dumps(elem_json),
            "shape": _get_column_shape(elem),
            "dimensions": json.dumps(_get_column_dimensions(elem)),
        }
    
    if ifc_class in ("IfcBeam",):
        return {
            "type": "Beam",
            "ifc_guid": guid,
            "storey": storey_name,
            "elem": json.dumps(elem_json),
            "dimensions": json.dumps(_get_beam_dimensions(elem)),
        }
    
    if ifc_class in ("IfcStair", "IfcStairFlight"):
        return {
            "type": "Stair",
            "ifc_guid": guid,
            "storey": storey_name,
            "elem": json.dumps(elem_json),
        }
    
    if ifc_class in ("IfcRamp", "IfcRampFlight"):
        return {
            "type": "Ramp",
            "ifc_guid": guid,
            "storey": storey_name,
            "elem": json.dumps(elem_json),
        }
    
    # For light fixtures -> Luminaire carrier with photometry reference
    # ILuminaireOperations partially available per Phase 0; falls back to STF/ULD + CSV schedule
    if ifc_class in ("IfcLightFixture",):
        return {
            "type": "Luminaire",
            "ifc_guid": guid,
            "storey": storey_name,
            "elem": json.dumps(elem_json),
            "photometry_file": _get_luminaire_photometry_file(elem),
            "mounting_type": _get_luminaire_mounting_type(elem),
            "native_carrier_hint": elem.native_carrier,
            "native_carrier_reason": elem.native_carrier_reason,
        }
    
    # For walls and curtain walls -> GenericGeometryElement with explicit ObjectGuid and full geometry
    # WallBuilder crashes on reload per Phase 0, so use IGenericGeometryElement with ObjectGuid
    if ifc_class in ("IfcWall", "IfcCurtainWall"):
        return {
            "type": "Wall",
            "ifc_guid": guid,
            "storey": storey_name,
            "elem": json.dumps(elem_json),
            "wall_type": _get_wall_type(elem),
            "material_layers": json.dumps(_get_wall_material_layers(elem)),
            "native_carrier_hint": elem.native_carrier,
            "native_carrier_reason": elem.native_carrier_reason,
        }
    
    # For doors and windows -> GenericGeometryElement with explicit ObjectGuid
    # FillingBuilder not available per Phase 0, so use IGenericGeometryElement with ObjectGuid
    if ifc_class in ("IfcDoor", "IfcWindow"):
        return {
            "type": "OpeningElement",
            "ifc_guid": guid,
            "storey": storey_name,
            "elem": json.dumps(elem_json),
            "opening_type": "Door" if ifc_class == "IfcDoor" else "Window",
            "transmittance": _get_glazing_transmittance(elem),
            "g_value": _get_glazing_g_value(elem),
            "frame_ratio": _get_frame_ratio(elem),
            "native_carrier_hint": elem.native_carrier,
            "native_carrier_reason": elem.native_carrier_reason,
        }
    
    # For furniture, MEP, etc. -> GenericGeometryElement
    return {
        "type": "GenericGeometryElement",
        "ifc_guid": guid,
        "storey": storey_name,
        "elem": json.dumps(elem_json),
        "native_carrier_hint": elem.native_carrier,
        "native_carrier_reason": elem.native_carrier_reason,
    }


def _get_wall_type(elem: SimElement) -> str:
    """Determine wall type from element."""
    name = (elem.name or "").lower()
    predefined = (elem.predefined_type or "").lower()
    if "curtain" in name or "curtain" in predefined:
        return "CurtainWall"
    if "standard" in predefined or "solid" in predefined:
        return "Standard"
    return "Standard"


def _get_wall_material_layers(elem: SimElement) -> list[dict[str, Any]]:
    """Extract wall material layers for native creation."""
    layers = []
    for ls in elem.material_layersets:
        for layer in ls.layers:
            layers.append({
                "name": layer.name,
                "thickness_m": layer.thickness_m or 0.0,
                "material_guid": layer.material_guid,
                "reflectance": layer.reflectance,
                "transmittance": layer.transmittance,
                "g_value": layer.g_value,
                "u_value": layer.u_value,
                "physics_confidence": layer.physics_confidence,
                "physics_source": layer.physics_source,
                "category": layer.category,
            })
    if not layers:
        for layer in elem.material_layers:
            layers.append({
                "name": layer.name,
                "thickness_m": layer.thickness_m or 0.0,
                "material_guid": layer.material_guid,
                "reflectance": layer.reflectance,
                "transmittance": layer.transmittance,
                "g_value": layer.g_value,
                "u_value": layer.u_value,
                "physics_confidence": layer.physics_confidence,
                "physics_source": layer.physics_source,
                "category": layer.category,
            })
    return layers


def _get_glazing_transmittance(elem: SimElement) -> float | None:
    """Get glazing transmittance from material layers."""
    for layer in elem.material_layers:
        if layer.transmittance is not None:
            return layer.transmittance
    for ls in elem.material_layersets:
        for layer in ls.layers:
            if layer.transmittance is not None:
                return layer.transmittance
    # Check Pset_WindowCommon
    for pset_name, pset_data in elem.psets.items():
        if "WindowCommon" in pset_name or "Glazing" in pset_name:
            for prop_name, prop_val in pset_data.items():
                if "transmittance" in prop_name.lower():
                    try:
                        return float(prop_val)
                    except (ValueError, TypeError):
                        pass
    return None


def _get_glazing_g_value(elem: SimElement) -> float | None:
    """Get glazing g-value from material layers."""
    for layer in elem.material_layers:
        if layer.g_value is not None:
            return layer.g_value
    for ls in elem.material_layersets:
        for layer in ls.layers:
            if layer.g_value is not None:
                return layer.g_value
    for pset_name, pset_data in elem.psets.items():
        if "WindowCommon" in pset_name or "Glazing" in pset_name:
            for prop_name, prop_val in pset_data.items():
                if "g_value" in prop_name.lower() or "solar" in prop_name.lower():
                    try:
                        return float(prop_val)
                    except (ValueError, TypeError):
                        pass
    return None


def _get_frame_ratio(elem: SimElement) -> float | None:
    """Get frame ratio from element or Pset."""
    for pset_name, pset_data in elem.psets.items():
        if "WindowCommon" in pset_name or "DoorCommon" in pset_name:
            for prop_name, prop_val in pset_data.items():
                if "frame" in prop_name.lower() and "ratio" in prop_name.lower():
                    try:
                        return float(prop_val)
                    except (ValueError, TypeError):
                        pass
    return None


def _get_thickness(elem: SimElement) -> float:
    """Get slab thickness from material layers."""
    for ls in elem.material_layersets:
        if ls.total_thickness_m:
            return ls.total_thickness_m
    for layer in elem.material_layers:
        if layer.thickness_m:
            return layer.thickness_m
    return 0.2  # Default


def _is_ceiling_covering(elem: SimElement) -> bool:
    """Check if covering is a ceiling."""
    name = (elem.name or "").lower()
    for layer in elem.material_layers:
        lname = layer.name.lower()
        if any(k in lname for k in ["ceiling", "acoustic", "plaster", "suspended"]):
            return True
    return "ceiling" in name or "suspended" in name


def _get_column_shape(elem: SimElement) -> str:
    """Get column shape (rectangular/round)."""
    name = (elem.name or "").lower()
    if "round" in name or "circular" in name:
        return "round"
    return "rectangular"


def _get_column_dimensions(elem: SimElement) -> dict[str, float]:
    """Get column dimensions from bounds or material."""
    dims = {"width": 0.3, "depth": 0.3, "height": 3.0}
    if elem.bounds_m:
        dims["width"] = elem.bounds_m["max"][0] - elem.bounds_m["min"][0]
        dims["depth"] = elem.bounds_m["max"][1] - elem.bounds_m["min"][1]
        dims["height"] = elem.bounds_m["max"][2] - elem.bounds_m["min"][2]
    return dims


def _get_beam_dimensions(elem: SimElement) -> dict[str, float]:
    """Get beam dimensions."""
    dims = {"width": 0.3, "height": 0.5, "length": 5.0}
    if elem.bounds_m:
        dims["width"] = elem.bounds_m["max"][0] - elem.bounds_m["min"][0]
        dims["depth"] = elem.bounds_m["max"][1] - elem.bounds_m["min"][1]
        dims["height"] = elem.bounds_m["max"][1] - elem.bounds_m["min"][1]
        dims["length"] = elem.bounds_m["max"][2] - elem.bounds_m["min"][2]
    return dims


def _get_luminaire_photometry_file(elem: SimElement) -> str | None:
    """Get photometry file path from element Psets or type."""
    # Check Pset_LightFixtureCommon or similar
    for pset_name, pset_data in elem.psets.items():
        if "LightFixture" in pset_name or "LightSource" in pset_name:
            for prop_name, prop_val in pset_data.items():
                if "photometry" in prop_name.lower() or "ldt" in prop_name.lower() or "ies" in prop_name.lower():
                    if isinstance(prop_val, str) and prop_val.strip():
                        return prop_val
    # Check IfcTypeObject reference for light fixture type
    if elem.relationships.type_guid:
        # Could look up type element for photometry reference
        pass
    return None


def _get_luminaire_mounting_type(elem: SimElement) -> str:
    """Get luminaire mounting type from element."""
    name = (elem.name or "").lower()
    predefined = (elem.predefined_type or "").lower()
    if "recessed" in name or "recessed" in predefined:
        return "Recessed"
    if "surface" in name or "surface" in predefined:
        return "Surface"
    if "suspended" in name or "pendant" in name or "pendant" in predefined:
        return "Suspended"
    if "track" in name or "track" in predefined:
        return "Track"
    return "Recessed"  # Default


class DialuxNativeProjectExporterV2:
    """Runs the capability-selected native adapter and reload-verifies its .evo output (Phase 4).

    Uses the adapter system with capability probing. The 5.14.0.5 pin becomes a fallback
    adapter, not the architecture. Supports multiple DIALux versions via feature detection.
    """

    def __init__(
        self,
        *,
        host_path: str | None = None,
        dialux_install: str | None = None,
        force_fallback: bool = False,
        adapter: DialuxNativeAdapter | None = None,
    ) -> None:
        if adapter is not None:
            self._adapter = adapter
            self.host_path = adapter.host_path
            self.dialux_install = Path(dialux_install) if dialux_install else adapter.capabilities.install_path
        else:
            self._adapter = get_adapter(
                dialux_install=Path(dialux_install) if dialux_install else None,
                host_path=Path(host_path) if host_path else None,
                force_fallback=force_fallback,
            )
            self.host_path = self._adapter.host_path
            self.dialux_install = self._adapter.capabilities.install_path

    def export(
        self,
        sim: SimModel,
        output_evo_path: str,
        *,
        source_file: str | None = None,
        source_format: str = "IFC",
        source_ifc_path: str | None = None,  # For results write-back
        project_name: str | None = None,
        site_info: dict[str, Any] | None = None,
        workplane_m: float = 0.85,
        include_native_geometry: bool = True,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
        update_mode: bool = False,  # Enable idempotent update
        export_uld: bool = True,  # Export ULD luminaire data
        export_csv: bool = True,  # Export lighting CSV files
        csv_output_dir: str | None = None,  # Directory for CSV files (defaults to output dir)
        write_results_back: bool = False,  # Write results back to IFC
        output_ifc_path: str | None = None,  # Output IFC for write-back
    ) -> dict[str, Any]:
        if not self.host_path.is_file():
            raise FileNotFoundError("The native DIALux adapter is missing.")
        if not self.dialux_install.is_dir() or not (self.dialux_install / "DIALux_x64.dll").is_file():
            raise FileNotFoundError("A compatible DIALux evo installation was not found.")
        
        output_path = Path(output_evo_path).resolve()
        if output_path.suffix.lower() != ".evo":
            raise ValueError("The native DIALux project output must use the .evo extension.")
        
        source_path = source_file or ""
        room_audit_path = output_path.with_name(output_path.stem + "_room_audit.json")
        
        # Handle update mode - allow existing files
        if not update_mode:
            if output_path.exists():
                raise FileExistsError(f"Refusing to overwrite an existing DIALux project: {output_path}. Use update_mode=True to update.")
            if room_audit_path.exists():
                raise FileExistsError(f"Refusing to overwrite an existing native room audit: {room_audit_path}")
        else:
            logger.info("Update mode enabled - will regenerate project and produce diff report")
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        if progress_callback:
            progress_callback(0.02, "Building native DIALux plan from SIM...")
        
        # Build plan from SIM
        plan = build_native_model_plan_from_sim(
            sim,
            workplane_m=workplane_m,
            include_native_geometry=include_native_geometry,
            progress_callback=progress_callback,
            cancel_event=cancel_event,
        )
        
        # Generate diff report if updating existing project
        diff_report = None
        if update_mode and output_path.exists():
            if progress_callback:
                progress_callback(0.05, "Comparing with existing project...")
            diff_report = self._generate_diff_report(output_path, plan, self.dialux_install)
            logger.info("Diff report generated: %d added, %d removed, %d modified", 
                       len(diff_report.get("added", [])), 
                       len(diff_report.get("removed", [])), 
                       len(diff_report.get("modified", [])))
        
        if project_name:
            plan["project_name"] = project_name
        if site_info:
            plan["site"] = site_info
        if source_path:
            plan["source_file"] = source_path
            plan["source_format"] = source_format
        
        try:
            if cancel_event and cancel_event.is_set():
                raise InterruptedError("Native DIALux project creation was cancelled.")
            
            if progress_callback:
                progress_callback(0.1, f"Running native adapter ({self._adapter.name})...")
            
            # Use adapter for export with semantic verification
            adapter_result = self._adapter.export(
                plan,
                output_path,
                self.dialux_install,
                progress_callback=progress_callback,
                cancel_event=cancel_event,
                update_mode=update_mode,
            )
            
            verified_storeys = adapter_result["storeys"]
            readback = adapter_result["readback"]
            
            # Write room audit
            self._write_room_audit_v2(room_audit_path, sim, output_path, plan, verified_storeys, source_file=source_path, source_format=source_format)
            
            room_count = sum(len(s["rooms"]) for s in verified_storeys)
            action = "Updated" if update_mode else "Created"
            logger.info("%s native DIALux project %s with %d storeys and %d rooms (adapter: %s)", 
                       action, output_path, len(verified_storeys), room_count, self._adapter.name)
            if progress_callback:
                progress_callback(1.0, f"Native DIALux project {action.lower()} and verified.")
            
            result = {
                "project_path": str(output_path),
                "storey_count": len(verified_storeys),
                "room_count": room_count,
                "storeys": verified_storeys,
                "site": plan["site"],
                "readback": readback,
                "room_audit_path": str(room_audit_path),
                "adapter": self._adapter.name,
                "capabilities": self._adapter.capabilities.to_dict(),
            }
            
            if diff_report:
                result["diff_report"] = diff_report
                diff_path = output_path.with_name(output_path.stem + "_diff_report.json")
                diff_path.write_text(json.dumps(diff_report, ensure_ascii=False, indent=2), encoding="utf-8")
                logger.info("Diff report written to %s", diff_path)
            
            # Export ULD luminaire data
            uld_result = {"uld_path": "", "luminaire_count": 0}
            if export_uld:
                if progress_callback:
                    progress_callback(0.92, "Exporting ULD luminaire data...")
                try:
                    uld_path = output_path.with_suffix(".uld")
                    uld_result = export_uld_from_sim(
                        sim,
                        str(uld_path),
                        project_name=plan.get("project_name", "DIALux Project"),
                        source_file=source_path,
                        source_format=source_format,
                        progress_callback=progress_callback,
                        cancel_event=cancel_event,
                    )
                    logger.info("ULD export: %s", uld_result)
                except Exception as e:
                    logger.warning("ULD export failed: %s", e)

            # Export lighting CSV files
            csv_results = {}
            if export_csv:
                if progress_callback:
                    progress_callback(0.95, "Exporting lighting CSV files...")
                try:
                    csv_dir = Path(csv_output_dir) if csv_output_dir else output_path.parent
                    csv_results = export_lighting_csv_from_sim(
                        sim,
                        str(csv_dir),
                        progress_callback=progress_callback,
                    )
                    logger.info("CSV export: %s", csv_results)
                except Exception as e:
                    logger.warning("CSV export failed: %s", e)

            # Write results back to IFC (if enabled and source IFC provided)
            writeback_result = {}
            if write_results_back and source_ifc_path:
                if progress_callback:
                    progress_callback(0.97, "Writing results back to IFC...")
                try:
                    output_ifc = Path(output_ifc_path) if output_ifc_path else output_path.with_suffix(".ifc")
                    writeback_result = write_results_to_ifc(
                        sim,
                        results_dir=str(csv_dir if 'csv_dir' in locals() else output_path.parent),
                        source_ifc_path=source_ifc_path,
                        output_ifc_path=str(output_ifc),
                    )
                    logger.info("Results write-back: %s", writeback_result)
                except Exception as e:
                    logger.warning("Results write-back failed: %s", e)

            result = {
                "project_path": str(output_path),
                "storey_count": len(verified_storeys),
                "room_count": room_count,
                "storeys": verified_storeys,
                "site": plan["site"],
                "readback": readback,
                "room_audit_path": str(room_audit_path),
                "uld_export": uld_result,
                "csv_export": csv_results,
                "writeback": writeback_result,
                "adapter": self._adapter.name,
                "capabilities": self._adapter.capabilities.to_dict(),
            }
            
            if diff_report:
                result["diff_report"] = diff_report
                diff_path = output_path.with_name(output_path.stem + "_diff_report.json")
                diff_path.write_text(json.dumps(diff_report, ensure_ascii=False, indent=2), encoding="utf-8")
                logger.info("Diff report written to %s", diff_path)
            
            return result
        except Exception:
            if output_path.exists():
                output_path.unlink(missing_ok=True)
            if room_audit_path.exists():
                room_audit_path.unlink(missing_ok=True)
            raise

    def _generate_diff_report(self, existing_project_path: Path, new_plan: dict[str, Any], dialux_install: Path) -> dict[str, Any]:
        """Generate diff report by comparing new plan with existing project."""
        diff = {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "existing_project": str(existing_project_path),
            "added": [],
            "removed": [],
            "modified": [],
            "unchanged": [],
        }
        
        try:
            # Inspect existing project using adapter
            existing_readback = self._adapter.inspect(existing_project_path, dialux_install)
            
            # Build lookup maps for existing rooms
            existing_rooms = {}
            for building in existing_readback.get("buildings", []):
                for storey in building.get("storeys", []):
                    storey_name = storey.get("name", "")
                    for room in storey.get("rooms", []):
                        if isinstance(room, dict):
                            room_name = room.get("name", "")
                            room_guid = room.get("ifc_global_id", room.get("guid", ""))
                        else:
                            room_name = room
                            room_guid = ""
                        key = f"{storey_name}|{room_name}"
                        existing_rooms[key] = {
                            "name": room_name,
                            "storey": storey_name,
                            "guid": room_guid,
                        }
            
            # Compare with new plan
            new_room_keys = set()
            for storey in new_plan.get("storeys", []):
                for room in storey.get("rooms", []):
                    room_guid = room.get("ifc_global_id", "")
                    room_name = room.get("name", "")
                    storey_name = storey.get("name", "")
                    key = f"{storey_name}|{room_name}"
                    new_room_keys.add(key)
                    
                    if key in existing_rooms:
                        existing = existing_rooms[key]
                        changes = []
                        if existing["name"] != room_name:
                            changes.append(f"name: '{existing['name']}' -> '{room_name}'")
                        if existing["storey"] != storey_name:
                            changes.append(f"storey: '{existing['storey']}' -> '{storey_name}'")
                        if changes:
                            diff["modified"].append({
                                "guid": room_guid,
                                "changes": changes,
                                "old": existing,
                                "new": {
                                    "name": room_name,
                                    "storey": storey_name,
                                    "guid": room_guid,
                                }
                            })
                        else:
                            diff["unchanged"].append({
                                "guid": room_guid,
                                "name": room_name,
                                "storey": storey_name,
                            })
                    else:
                        diff["added"].append({
                            "guid": room_guid,
                            "name": room_name,
                            "storey": storey_name,
                        })
            
            for key, existing in existing_rooms.items():
                if key not in new_room_keys:
                    diff["removed"].append({
                        "guid": existing["guid"],
                        "name": existing["name"],
                        "storey": existing["storey"],
                    })
            
            diff["element_counts"] = self._compare_element_counts(existing_readback, new_plan)
            
        except Exception as e:
            logger.warning("Failed to generate full diff report: %s", e)
            diff["error"] = str(e)
        
        return diff

    def _compare_element_counts(self, existing_readback: dict[str, Any], new_plan: dict[str, Any]) -> dict[str, Any]:
        """Compare element type counts between existing and new plan."""
        existing_counts = {}
        for building in existing_readback.get("buildings", []):
            for storey in building.get("storeys", []):
                for elem in storey.get("contained_elements", []):
                    elem_type = elem.get("native_type", "Unknown")
                    existing_counts[elem_type] = existing_counts.get(elem_type, 0) + 1
        
        new_counts = {}
        for carrier in new_plan.get("native_elements", []):
            elem_type = carrier.get("type", "Unknown")
            new_counts[elem_type] = new_counts.get(elem_type, 0) + 1
        
        all_types = set(existing_counts.keys()) | set(new_counts.keys())
        changes = {}
        for t in all_types:
            old = existing_counts.get(t, 0)
            new = new_counts.get(t, 0)
            if old != new:
                changes[t] = {"old": old, "new": new, "delta": new - old}
        
        return {
            "existing": existing_counts,
            "new": new_counts,
            "changes": changes,
        }

    @staticmethod
    def _write_room_audit_v2(
        audit_path: Path,
        sim: SimModel,
        project_path: Path,
        plan: dict[str, Any],
        verified_storeys: list[dict[str, Any]],
        *,
        source_file: str | None = None,
        source_format: str = "IFC",
    ) -> None:
        rooms = []
        for storey in plan["storeys"]:
            for room in storey["rooms"]:
                rooms.append({
                    "ifc_global_id": room["ifc_global_id"],
                    "source_name": room["source_name"],
                    "source_ifc_storey": room["source_ifc_storey"],
                    "native_storey": storey["name"],
                    "native_name": room["name"],
                    "source_floor_z_m": room["floor_z_m"],
                    "height_m": room["height_m"],
                    "en12464": room.get("en12464", {}),
                    "outer_contour": room["outer_contour"],
                    "inner_contours": room.get("inner_contours", []),
                })
        
        audit = {
            "format": "DIALux IFC Bridge native room audit v2",
            "format_version": 2,
            "source_file": source_file or "",
            "source_format": source_format,
            "source_schema": "IFC2X3",
            "native_project": str(project_path),
            "coordinate_transform": plan["coordinate_transform"],
            "verified_storeys": verified_storeys,
            "rooms": rooms,
        }
        temporary_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=audit_path.parent,
                prefix=audit_path.name + ".", suffix=".tmp", delete=False,
            ) as output:
                temporary_path = output.name
                json.dump(audit, output, ensure_ascii=False, indent=2, allow_nan=False)
                output.write("\n")
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary_path, audit_path)
        finally:
            if temporary_path and os.path.exists(temporary_path):
                os.unlink(temporary_path)

    def open_project(self, project_path: str) -> None:
        """Open the generated .evo project in DIALux evo."""
        executable = find_dialux_executable()
        if not executable:
            raise FileNotFoundError("DIALux evo is not installed or its executable could not be located.")
        if not Path(project_path).is_file():
            raise FileNotFoundError(f"The native DIALux project does not exist: {project_path}")
        subprocess.Popen([executable, str(Path(project_path).resolve())], shell=False)

    def calculate(self, project_path: str, dialux_install: str | Path, *, progress_callback: ProgressCallback | None = None, cancel_event: threading.Event | None = None) -> dict[str, Any]:
        """Run the lighting calculation inside DIALux evo and return results."""
        if not self.host_path.is_file():
            raise FileNotFoundError("The native DIALux adapter is missing.")
        if not Path(dialux_install).is_dir() or not (Path(dialux_install) / "DIALux_x64.dll").is_file():
            raise FileNotFoundError("A compatible DIALux evo installation was not found.")

        output_path = Path(project_path).resolve()
        if output_path.suffix.lower() != ".evo":
            raise ValueError("The native DIALux project output must use the .evo extension.")

        try:
            if cancel_event and cancel_event.is_set():
                raise InterruptedError("Calculation was cancelled.")

            if progress_callback:
                progress_callback(0.1, "Starting DIALux calculation...")

            with tempfile.TemporaryDirectory(prefix="dialux-calc-") as directory:
                input_path = Path(directory) / "calc_input.json"
                input_path.write_text(json.dumps({"project_path": str(output_path)}, ensure_ascii=False, allow_nan=False), encoding="utf-8")

                calc_args = [
                    "calculate",
                    str(input_path),
                    str(self.dialux_install),
                ]
                calc_text = self._run_host(calc_args, cancel_event, Path(dialux_install))
                calc_readback = self._read_json_result(calc_text)

                if progress_callback:
                    progress_callback(0.7, "Reading calculation results...")

                results_text = self._run_host(
                    ["inspect", str(output_path), str(self.dialux_install)],
                    cancel_event,
                    Path(dialux_install),
                )
                results_readback = self._read_json_result(results_text)

            if cancel_event and cancel_event.is_set():
                raise InterruptedError("Calculation was cancelled.")

            if progress_callback:
                progress_callback(1.0, "Calculation completed.")

            return {
                "calculation_result": calc_readback,
                "results_readback": results_readback,
            }

        except Exception as e:
            logger.error(f"Calculation failed: {e}")
            raise

