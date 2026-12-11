"""Export lighting calculation parameters as CSV for DIALux workflow."""

from __future__ import annotations

import csv
import os
from datetime import date
from pathlib import Path
from typing import Any

from .sim import SimModel
from .utils import APP_VERSION, logger


class LightingCsvExporter:
    """Export lighting calculation parameters as CSV files."""

    def __init__(
        self,
        sim: SimModel,
        *,
        en12464_config_path: str | None = None,
    ) -> None:
        self.sim = sim
        self.en12464_config_path = en12464_config_path or os.path.join(
            os.path.dirname(__file__), "..", "config", "en12464_rooms.yaml"
        )
        self._load_en12464_config()

    def _load_en12464_config(self) -> None:
        """Load EN 12464-1 room type configuration."""
        import yaml

        if os.path.exists(self.en12464_config_path):
            with open(self.en12464_config_path, "r", encoding="utf-8") as f:
                self.en12464_config = yaml.safe_load(f)
        else:
            self.en12464_config = {"room_types": {}}

    def export_all(
        self,
        output_dir: str,
        *,
        progress_callback: callable | None = None,
    ) -> dict[str, Any]:
        """Export all lighting CSV files to output directory."""
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        results = {}

        # 1. Room lighting requirements (EN 12464-1)
        room_csv = output_path / "room_lighting_requirements.csv"
        self._export_room_requirements(str(room_csv))
        results["room_requirements"] = str(room_csv)

        # 2. Luminaire schedule
        luminaire_csv = output_path / "luminaire_schedule.csv"
        self._export_luminaire_schedule(str(luminaire_csv))
        results["luminaire_schedule"] = str(luminaire_csv)

        # 3. Calculation parameters
        calc_csv = output_path / "calculation_parameters.csv"
        self._export_calculation_parameters(str(calc_csv))
        results["calculation_parameters"] = str(calc_csv)

        # 4. Surface properties (for import into DIALux)
        surface_csv = output_path / "surface_properties.csv"
        self._export_surface_properties(str(surface_csv))
        results["surface_properties"] = str(surface_csv)

        # 5. Room surface mapping (IfcRelSpaceBoundary)
        surface_map_csv = output_path / "room_surface_mapping.csv"
        self._export_room_surface_mapping(str(surface_map_csv))
        results["room_surface_mapping"] = str(surface_map_csv)

        logger.info("Exported %d lighting CSV files to %s", len(results), output_dir)
        return results

    def _export_room_requirements(self, output_path: str) -> None:
        """Export EN 12464-1 room lighting requirements."""
        room_types = self.en12464_config.get("room_types", {})

        # Build storey lookup
        storey_lookup = {s.ifc_guid: s.name for s in self.sim.storeys.values()}

        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "SpaceGuid",
                "SpaceName",
                "SpaceLongName",
                "StoreyName",
                "MatchedRoomType",
                "MatchMethod",
                "TargetEmLux",
                "UoMin",
                "UGRLimit",
                "MaintenanceFactor",
                "CalcGridSpacingM",
                "EmergencyLighting",
                "Confidence",
                "IfcOccupancyType",
                "IfcCompositionType",
            ])

            for space in self.sim.spaces.values():
                # Get EN 12464 mapping
                en12464_mapping = self._map_space_to_en12464(space)
                storey_name = storey_lookup.get(space.storey_guid, "") if space.storey_guid else ""

                writer.writerow([
                    space.ifc_guid,
                    space.name or "",
                    space.long_name or "",
                    storey_name,
                    en12464_mapping.get("room_type_name", "Default"),
                    en12464_mapping.get("match_method", "fallback"),
                    en12464_mapping.get("target_em_lux", room_types.get("Default", {}).get("target_em_lux", 200)),
                    en12464_mapping.get("uo_min", room_types.get("Default", {}).get("uo_min", 0.4)),
                    en12464_mapping.get("ugr_limit", room_types.get("Default", {}).get("ugr_limit", 25)),
                    en12464_mapping.get("maintenance_factor", room_types.get("Default", {}).get("maintenance_factor", 0.8)),
                    en12464_mapping.get("calc_grid_spacing_m", room_types.get("Default", {}).get("calc_grid_spacing_m", 1.0)),
                    en12464_mapping.get("emergency_lighting", room_types.get("Default", {}).get("emergency_lighting", True)),
                    en12464_mapping.get("confidence", "assumed"),
                    space.occupancy_type or "",
                    space.composition_type or "",
                ])

    def _map_space_to_en12464(self, space: Any) -> dict[str, Any]:
        """Map IFC space to EN 12464-1 room type."""
        room_types = self.en12464_config.get("room_types", {})

        searchable = " ".join(filter(None, [
            space.name or "",
            space.long_name or "",
            space.occupancy_type or "",
            space.composition_type or "",
        ])).lower().strip()

        # Exact match
        for rt_name, rt_data in room_types.items():
            if rt_name == "Default":
                continue
            if rt_name.lower() == searchable.strip():
                return {**rt_data, "room_type_name": rt_name, "match_method": "exact"}

        # Keyword match
        for rt_name, rt_data in room_types.items():
            if rt_name == "Default":
                continue
            keywords = rt_data.get("ifc_keywords", [])
            for kw in keywords:
                if kw.lower() in searchable:
                    return {**rt_data, "room_type_name": rt_name, "match_method": "keyword"}

        # Fallback
        default = room_types.get("Default", {})
        return {**default, "room_type_name": "Default", "match_method": "fallback"}

    def _export_luminaire_schedule(self, output_path: str) -> None:
        """Export luminaire schedule from IfcLightFixture elements."""
        # Build storey lookup
        storey_lookup = {s.ifc_guid: s.name for s in self.sim.storeys.values()}
        space_lookup = {s.ifc_guid: s.name for s in self.sim.spaces.values()}

        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "ElementGuid",
                "ElementName",
                "IfcTypeGuid",
                "ElementType",
                "PhotometryFile",
                "MountingType",
                "LampLumens",
                "PowerWatts",
                "LightDistributionType",
                "Symmetry",
                "StoreyName",
                "SpaceGuid",
                "SpaceName",
                "Count",
            ])

            # Group by type
            type_groups: dict[str, dict] = {}
            for elem in self.sim.elements.values():
                if elem.ifc_class not in ("IfcLightFixture", "IfcLightSource"):
                    continue

                photometry_file = self._get_photometry_file(elem)
                if not photometry_file:
                    continue

                mounting = self._get_mounting_type(elem)
                type_key = f"{elem.name or 'Unnamed'}_{photometry_file}"

                if type_key not in type_groups:
                    type_groups[type_key] = {
                        "name": elem.name or f"LightFixture_{elem.ifc_guid[:8]}",
                        "photometry_file": photometry_file,
                        "mounting": mounting,
                        "type_guid": elem.relationships.type_guid,
                        "lamp_lumens": elem.qtos.get("LuminousFlux", None),
                        "power_watts": elem.qtos.get("Power", None),
                        "instances": [],
                    }
                storey_name = storey_lookup.get(elem.storey_guid, "") if elem.storey_guid else ""
                type_groups[type_key]["instances"].append({
                    "guid": elem.ifc_guid,
                    "storey": storey_name,
                    "space_guid": elem.relationships.container_guid or "",
                })

            for type_key, group in type_groups.items():
                for inst in group["instances"]:
                    writer.writerow([
                        inst["guid"],
                        group["name"],
                        group["type_guid"] or "",
                        "IfcLightFixture",
                        group["photometry_file"],
                        group["mounting"],
                        group["lamp_lumens"] or 0,
                        group["power_watts"] or 0,
                        "generic",
                        "unknown",
                        inst["storey"],
                        inst["space"] or "",
                        len(group["instances"]),
                    ])

    def _get_photometry_file(self, elem: Any) -> str | None:
        """Get photometry file from element Psets."""
        for pset_name, pset_data in elem.psets.items():
            if "LightFixture" in pset_name or "LightSource" in pset_name:
                for prop_name, prop_val in pset_data.items():
                    if "photometry" in prop_name.lower() or "ldt" in prop_name.lower() or "ies" in prop_name.lower():
                        if isinstance(prop_val, str) and prop_val.strip():
                            return prop_val

        if elem.relationships.type_guid:
            type_elem = self.sim.elements.get(elem.relationships.type_guid)
            if type_elem:
                for pset_name, pset_data in type_elem.psets.items():
                    if "LightFixture" in pset_name or "LightSource" in pset_name:
                        for prop_name, prop_val in pset_data.items():
                            if "photometry" in prop_name.lower() or "ldt" in prop_name.lower() or "ies" in prop_name.lower():
                                if isinstance(prop_val, str) and prop_val.strip():
                                    return prop_val
        return None

    def _get_mounting_type(self, elem: Any) -> str:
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
        if "emergency" in name or "emergency" in predefined:
            return "Emergency"
        return "Recessed"

    def _export_calculation_parameters(self, output_path: str) -> None:
        """Export global calculation parameters."""
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["Parameter", "Value", "Unit", "Source", "Notes"])

            writer.writerow(["WorkplaneHeight", 0.85, "m", "Default", "EN 12464-1 default workplane"])
            writer.writerow(["MaintenanceFactorDefault", 0.8, "-", "Default", "EN 12464-1 default"])
            writer.writerow(["CalculationGridSpacing", 1.0, "m", "Default", "Max grid spacing for calculation points"])
            writer.writerow(["ReflectanceCeilingDefault", 0.7, "-", "Assumed", "Typical white ceiling"])
            writer.writerow(["ReflectanceWallDefault", 0.5, "-", "Assumed", "Typical light wall"])
            writer.writerow(["ReflectanceFloorDefault", 0.2, "-", "Assumed", "Typical floor"])
            writer.writerow(["EmergencyLightingRequired", "TRUE", "-", "Code", "Per building code"])
            writer.writerow(["CalculationMethod", "Direct+Indirect", "-", "DIALux", "Standard radiosity"])
            writer.writerow(["IncludeDaylight", "FALSE", "-", "Default", "Artificial lighting only"])
            writer.writerow(["IncludeObtrusiveLight", "FALSE", "-", "Default", "Internal spaces only"])

    def _export_surface_properties(self, output_path: str) -> None:
        """Export surface reflectance/transmittance properties for DIALux import."""
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "ElementGuid",
                "ElementName",
                "ElementClass",
                "SurfaceType",
                "Orientation",
                "Reflectance",
                "Transmittance",
                "GValue",
                "UValue",
                "MaterialName",
                "PhysicsConfidence",
                "PhysicsSource",
            ])

            for elem in self.sim.elements.values():
                # From material layersets
                for ls in elem.material_layersets:
                    for layer in ls.layers:
                        writer.writerow([
                            elem.ifc_guid,
                            elem.name or "",
                            elem.ifc_class,
                            "Layer",
                            "Vertical" if "wall" in (layer.category or "").lower() else "Horizontal",
                            layer.reflectance or 0.5,
                            layer.transmittance or 0.0,
                            layer.g_value or 0.0,
                            layer.u_value or 0.0,
                            layer.name or "",
                            layer.physics_confidence or "assumed",
                            layer.physics_source or "material_map",
                        ])

                # From individual layers
                for layer in elem.material_layers:
                    writer.writerow([
                        elem.ifc_guid,
                        elem.name or "",
                        elem.ifc_class,
                        "Layer",
                        "Vertical" if "wall" in (layer.category or "").lower() else "Horizontal",
                        layer.reflectance or 0.5,
                        layer.transmittance or 0.0,
                        layer.g_value or 0.0,
                        layer.u_value or 0.0,
                        layer.name or "",
                        layer.physics_confidence or "assumed",
                        layer.physics_source or "material_map",
                    ])

    def _export_room_surface_mapping(self, output_path: str) -> None:
        """Export IfcRelSpaceBoundary room-surface relationships."""
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "BoundaryGuid",
                "SpaceGuid",
                "SpaceName",
                "ElementGuid",
                "ElementName",
                "ElementClass",
                "Level",
                "PhysicalOrVirtual",
                "InternalOrExternal",
                "CorrespondingBoundaryGuid",
            ])

            for boundary in self.sim.space_boundaries:
                elem = self.sim.get_element(boundary.element_guid)
                writer.writerow([
                    boundary.ifc_guid,
                    boundary.space_guid,
                    self.sim.spaces.get(boundary.space_guid, {}).get("name", "") if hasattr(self.sim, "spaces") else "",
                    boundary.element_guid,
                    elem.name if elem else "",
                    elem.ifc_class if elem else "",
                    boundary.level or 1,
                    boundary.physical_or_virtual or "",
                    boundary.internal_or_external or "",
                    boundary.corresponding_boundary_guid or "",
                ])


def export_lighting_csv_from_sim(
    sim: SimModel,
    output_dir: str,
    *,
    en12464_config_path: str | None = None,
    progress_callback: callable | None = None,
) -> dict[str, Any]:
    """Convenience function to export all lighting CSV files from SIM."""
    exporter = LightingCsvExporter(sim, en12464_config_path=en12464_config_path)
    return exporter.export_all(output_dir, progress_callback=progress_callback)