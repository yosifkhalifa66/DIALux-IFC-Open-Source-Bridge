"""Export luminaire data as DIALux ULD (luminaire data) files."""

from __future__ import annotations

import json
import math
import os
import threading
from datetime import date
from pathlib import Path
from typing import Any, Callable

from .sim import SimModel
from .utils import APP_VERSION, logger

ProgressCallback = Callable[[float, str], None]


class DialuxUldExporter:
    """Export luminaire definitions to DIALux ULD format."""

    def __init__(
        self,
        sim: SimModel,
        *,
        photometry_dir: str | None = None,
        project_name: str | None = None,
        source_file: str | None = None,
        source_format: str = "IFC",
    ) -> None:
        self.sim = sim
        self.photometry_dir = Path(photometry_dir) if photometry_dir else None
        self.project_name = project_name or sim.project.name if sim.project else "DIALux Project"
        self.source_file = source_file
        self.source_format = source_format

    def export(
        self,
        output_uld_path: str,
        *,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> dict[str, Any]:
        """Export luminaire data to ULD file."""
        if not output_uld_path.lower().endswith(".uld"):
            raise ValueError("Output must have .uld extension")

        # Collect luminaires from SIM
        luminaires = self._collect_luminaires()
        if not luminaires:
            logger.warning("No luminaires found in SIM")
            return {"uld_path": "", "luminaire_count": 0}

        output_path = Path(output_uld_path).resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)

        uld_content = self._build_uld(luminaires)
        uld_data = uld_content.encode("utf-8")

        # Write atomically
        temp_path = output_path.with_suffix(".uld.tmp")
        with open(temp_path, "wb") as f:
            f.write(uld_data)
        temp_path.replace(output_path)

        logger.info("Wrote %d luminaire definitions to %s", len(luminaires), output_path)
        return {
            "uld_path": str(output_path),
            "luminaire_count": len(luminaires),
        }

    def _collect_luminaires(self) -> list[dict[str, Any]]:
        """Collect unique luminaire types from SIM elements."""
        luminaire_types: dict[str, dict[str, Any]] = {}

        for elem in self.sim.elements.values():
            if elem.ifc_class not in ("IfcLightFixture", "IfcLightSource"):
                continue

            # Get photometry file reference
            photometry_file = self._get_photometry_file(elem)
            if not photometry_file:
                continue

            # Build type key
            type_key = f"{elem.name or 'Unnamed'}_{photometry_file}"
            if type_key in luminaire_types:
                luminaire_types[type_key]["instances"].append(elem.ifc_guid)
                continue

            # Get mounting type
            mounting = self._get_mounting_type(elem)

            # Get light distribution from photometry if available
            distribution = self._get_light_distribution(photometry_file)

            luminaire_types[type_key] = {
                "name": elem.name or f"LightFixture_{elem.ifc_guid[:8]}",
                "photometry_file": photometry_file,
                "mounting": mounting,
                "distribution": distribution,
                "lamp_lumens": elem.qtos.get("LuminousFlux", None),
                "power_watts": elem.qtos.get("Power", None),
                "instances": [elem.ifc_guid],
                "ifc_type_guid": elem.relationships.type_guid,
            }

        return list(luminaire_types.values())

    def _get_photometry_file(self, elem: Any) -> str | None:
        """Get photometry file path from element Psets or type."""
        # Check element Psets first
        for pset_name, pset_data in elem.psets.items():
            if "LightFixture" in pset_name or "LightSource" in pset_name:
                for prop_name, prop_val in pset_data.items():
                    if "photometry" in prop_name.lower() or "ldt" in prop_name.lower() or "ies" in prop_name.lower():
                        if isinstance(prop_val, str) and prop_val.strip():
                            return prop_val

        # Check type element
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
        """Determine mounting type from element."""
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

        # Check placement for hints
        if elem.placement:
            loc = elem.placement.location_m
            if loc and len(loc) >= 3:
                # If Z is near ceiling height, likely recessed/surface
                pass

        return "Recessed"  # Default

    def _get_light_distribution(self, photometry_file: str) -> dict[str, Any] | None:
        """Extract light distribution info from LDT/IES file."""
        # For now, return basic info - could parse actual LDT/IES files
        return {
            "type": "generic",
            "symmetry": "unknown",
        }

    def _build_uld(self, luminaires: list[dict[str, Any]]) -> str:
        """Build ULD file content."""
        lines = [
            "[ULD]",
            "Version=1.0",
            f"Date={date.today().isoformat()}",
            f"Application=DIALux IFC Bridge {APP_VERSION}",
            f"Project={self.project_name}",
            f"LuminaireCount={len(luminaires)}",
            "",
        ]

        for i, lum in enumerate(luminaires, 1):
            lines.extend([
                f"[LUMINAIRE.{i}]",
                f"Name={self._escape_uld(lum['name'])}",
                f"PhotometryFile={self._escape_uld(lum['photometry_file'])}",
                f"Mounting={lum['mounting']}",
                f"DistributionType={lum['distribution'].get('type', 'generic')}",
                f"Symmetry={lum['distribution'].get('symmetry', 'unknown')}",
                f"LampLumens={lum.get('lamp_lumens', 0) or 0}",
                f"PowerWatts={lum.get('power_watts', 0) or 0}",
                f"InstanceCount={len(lum['instances'])}",
                f"IfcTypeGuid={lum.get('ifc_type_guid', '') or ''}",
                "",
            ])

        return "\n".join(lines)

    @staticmethod
    def _escape_uld(value: str) -> str:
        """Escape special characters for ULD format."""
        return value.replace("\n", " ").replace("\r", " ").replace("=", "_").replace("[", "(").replace("]", ")")


# Convenience function for integration
def export_uld_from_sim(
    sim: SimModel,
    output_uld_path: str,
    *,
    photometry_dir: str | None = None,
    project_name: str | None = None,
    source_file: str | None = None,
    source_format: str = "IFC",
    progress_callback: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
) -> dict[str, Any]:
    """Export ULD from SIM model."""
    exporter = DialuxUldExporter(
        sim,
        photometry_dir=photometry_dir,
        project_name=project_name,
        source_file=source_file,
        source_format=source_format,
    )
    return exporter.export(
        output_uld_path,
        progress_callback=progress_callback,
        cancel_event=cancel_event,
    )