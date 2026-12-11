"""Write DIALux calculation results back to IFC as Psets + CSV + BCF."""

from __future__ import annotations

import csv
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.api.owner.settings
import ifcopenshell.guid
import ifcopenshell.util.element

from .sim import SimModel
from .utils import logger


class ResultsWriteback:
    """Write DIALux calculation results back to IFC file."""

    def __init__(
        self,
        sim: SimModel,
        *,
        results_dir: str,
        source_ifc_path: str,
        output_ifc_path: str,
    ) -> None:
        self.sim = sim
        self.results_dir = Path(results_dir)
        self.source_ifc_path = Path(source_ifc_path)
        self.output_ifc_path = Path(output_ifc_path)
        self.model: Optional[ifcopenshell.file] = None

    def run(self) -> dict[str, Any]:
        """Execute the write-back process."""
        # Load source IFC
        self.model = ifcopenshell.open(str(self.source_ifc_path))
        
        # Load results from CSV files
        room_results = self._load_room_results()
        luminaire_results = self._load_luminaire_results()
        
        # Create Pset_DIALuxLightingResult on spaces
        self._write_room_psets(room_results)
        
        # Create Pset_DIALuxLuminaireResult on light fixtures
        self._write_luminaire_psets(luminaire_results)
        
        # Write consolidated CSV
        csv_path = self._write_consolidated_csv(room_results, luminaire_results)
        
        # Generate BCF topics for issues
        bcf_path = self._write_bcf_topics(room_results)
        
        # Save modified IFC
        self.model.write(str(self.output_ifc_path))
        
        logger.info("Results write-back complete. Output: %s", self.output_ifc_path)
        return {
            "output_ifc": str(self.output_ifc_path),
            "csv_path": str(csv_path),
            "bcf_path": str(bcf_path),
            "rooms_updated": len(room_results),
            "luminaires_updated": len(luminaire_results),
        }

    def _load_room_results(self) -> dict[str, dict[str, Any]]:
        """Load room calculation results from CSV."""
        results = {}
        csv_path = self.results_dir / "room_lighting_results.csv"
        if not csv_path.exists():
            logger.warning("Room results CSV not found: %s", csv_path)
            return results
        
        with open(csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                space_guid = row.get("SpaceGuid", "").strip()
                if space_guid:
                    results[space_guid] = row
        return results

    def _load_luminaire_results(self) -> dict[str, dict[str, Any]]:
        """Load luminaire calculation results from CSV."""
        results = {}
        csv_path = self.results_dir / "luminaire_results.csv"
        if not csv_path.exists():
            logger.warning("Luminaire results CSV not found: %s", csv_path)
            return results
        
        with open(csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                elem_guid = row.get("ElementGuid", "").strip()
                if elem_guid:
                    results[elem_guid] = row
        return results

    def _write_room_psets(self, room_results: dict[str, dict[str, Any]]) -> int:
        """Create Pset_DIALuxLightingResult on IfcSpace elements."""
        count = 0
        for space in self.model.by_type("IfcSpace"):
            space_guid = ifcopenshell.guid.split(space.GlobalId)[0] if space.GlobalId else ""
            if not space_guid:
                continue
            
            # Find matching result (case-insensitive)
            result = None
            for guid, data in self.sim.spaces.items():
                if guid.lower() == space_guid.lower():
                    result = data
                    break
            
            if not result:
                continue
            
            # Create Pset_DIALuxLightingResult
            pset = self._create_room_result_pset(result)
            if pset:
                ifcopenshell.api.run("pset.add_pset", self.model, product=space, name="Pset_DIALuxLightingResult", properties=pset)
                count += 1
        
        logger.info("Created Pset_DIALuxLightingResult on %d spaces", count)
        return count

    def _create_room_result_pset(self, room_result: dict[str, Any]) -> dict[str, Any]:
        """Create Pset properties from room calculation results."""
        pset = {
            "CalculationDate": datetime.now().isoformat(),
            "SoftwareVersion": "DIALux evo",
            "CalculationMethod": "Radiosity",
        }
        
        # Map CSV fields to Pset properties
        field_map = {
            "TargetEmLux": ("Em", float, "lux"),
            "AchievedEmLux": ("Em_Achieved", float, "lux"),
            "MinEmLux": ("Em_Min", float, "lux"),
            "MaxEmLux": ("Em_Max", float, "lux"),
            "Uniformity": ("Uo", float, "-"),
            "UGR": ("UGR", float, "-"),
            "MaintenanceFactor": ("MaintenanceFactor", float, "-"),
            "CalcGridSpacing": ("CalcGridSpacing", float, "m"),
            "CalculationStatus": ("Status", str, "-"),
            "LuminaireScheduleHash": ("LuminaireScheduleHash", str, "-"),
        }
        
        for csv_field, (pset_name, converter, unit) in field_map.items():
            value = room_result.get(csv_field, "").strip()
            if value:
                try:
                    pset[pset_name] = converter(value)
                except (ValueError, TypeError):
                    pset[pset_name] = value
        
        # Add metadata
        pset["CalculationDate"] = datetime.now().strftime("%Y-%m-%d")
        pset["SourceFile"] = "DIALux IFC Bridge"
        
        return pset

    def _write_luminaire_psets(self, luminaire_results: dict[str, dict[str, Any]]) -> int:
        """Create Pset_DIALuxLuminaireResult on IfcLightFixture elements."""
        count = 0
        for fixture in self.model.by_type("IfcLightFixture"):
            fixture_guid = ifcopenshell.guid.split(fixture.GlobalId)[0] if fixture.GlobalId else ""
            if not fixture_guid or fixture_guid not in luminaire_results:
                continue
            
            result = luminaire_results[fixture_guid]
            pset = self._create_luminaire_result_pset(result)
            if pset:
                ifcopenshell.api.run("pset.add_pset", self.model, product=fixture, name="Pset_DIALuxLuminaireResult", properties=pset)
                count += 1
        
        logger.info("Created Pset_DIALuxLuminaireResult on %d luminaires", count)
        return count

    def _create_luminaire_result_pset(self, result: dict[str, Any]) -> dict[str, Any]:
        """Create Pset properties from luminaire calculation results."""
        pset = {
            "CalculationDate": datetime.now().isoformat(),
            "SoftwareVersion": "DIALux evo",
        }
        
        field_map = {
            "LuminousFlux": ("LampLumens", float, "lm"),
            "Power": ("Power", float, "W"),
            "Efficacy": ("Efficacy", float, "lm/W"),
            "UGR": ("UGR", float, "-"),
            "MaintainedEm": ("Em_Maintained", float, "lux"),
        }
        
        for csv_field, (pset_name, converter, unit) in field_map.items():
            value = result.get(csv_field, "").strip()
            if value:
                try:
                    pset[pset_name] = converter(value)
                except (ValueError, TypeError):
                    pset[pset_name] = value
        
        pset["CalculationDate"] = datetime.now().strftime("%Y-%m-%d")
        return pset

    def _write_consolidated_csv(self, room_results: dict, luminaire_results: dict) -> Path:
        """Write consolidated results CSV."""
        csv_path = self.results_dir / "dialux_results_consolidated.csv"
        
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "ElementGuid", "ElementType", "ElementName",
                "PropertyName", "PropertyValue", "Unit",
                "CalculationDate", "Status"
            ])
            
            for guid, result in room_results.items():
                for key, value in result.items():
                    if key not in ("SpaceGuid", "SpaceName", "SpaceLongName", "StoreyName", "MatchedRoomType", "MatchMethod", "Confidence", "IfcOccupancyType", "IfcCompositionType"):
                        writer.writerow([guid, "IfcSpace", result.get("SpaceName", ""), key, value, "", datetime.now().isoformat(), "calculated"])
            
            for guid, result in luminaire_results.items():
                for key, value in result.items():
                    if key not in ("ElementGuid", "ElementName", "IfcTypeGuid", "ElementType", "PhotometryFile", "MountingType"):
                        writer.writerow([guid, "IfcLightFixture", result.get("ElementName", ""), key, value, "", datetime.now().isoformat(), "calculated"])
        
        logger.info("Consolidated CSV written to %s", csv_path)
        return csv_path

    def _write_bcf_topics(self, room_results: dict[str, dict[str, Any]]) -> Path:
        """Generate BCF topics for rooms with issues."""
        import xml.etree.ElementTree as ET
        
        bcf_path = self.results_dir / "dialux_issues.bcf"
        
        # Simple BCF XML structure
        root = ET.Element("BCF", version="2.1")
        topics = ET.SubElement(root, "Topics")
        
        topic_id = 0
        for guid, result in room_results.items():
            issues = []
            
            # Check for issues
            target_em = result.get("TargetEmLux", "")
            achieved_em = result.get("AchievedEmLux", "")
            uniformity = result.get("Uniformity", "")
            ugr = result.get("UGR", "")
            ugr_limit = result.get("UGRLimit", "")
            status = result.get("CalculationStatus", "")
            
            if status and status.lower() not in ("ok", "passed", "success", "calculated"):
                issues.append(f"Calculation status: {status}")
            
            if target_em and achieved_em:
                try:
                    if float(achieved_em) < float(target_em) * 0.9:
                        issues.append(f"Achieved Em ({achieved_em} lux) below target ({target_em} lux)")
                except (ValueError, TypeError):
                    pass
            
            if uniformity:
                try:
                    if float(uniformity) < 0.6:
                        issues.append(f"Uniformity ({uniformity}) below minimum (0.6)")
                except (ValueError, TypeError):
                    pass
            
            if ugr and ugr_limit:
                try:
                    if float(ugr) > float(ugr_limit):
                        issues.append(f"UGR ({ugr}) exceeds limit ({ugr_limit})")
                except (ValueError, TypeError):
                    pass
            
            if issues:
                topic_id += 1
                topic = ET.SubElement(topics, "Topic")
                topic.set("Guid", str(uuid.uuid4()))
                ET.SubElement(topic, "TopicType").text = "Issue"
                ET.SubElement(topic, "TopicStatus").text = "Open"
                ET.SubElement(topic, "Title").text = f"Room {result.get('SpaceName', guid)} - Lighting Issues"
                ET.SubElement(topic, "Priority").text = "High"
                ET.SubElement(topic, "CreationDate").text = datetime.now().isoformat()
                ET.SubElement(topic, "CreatedBy").text = "DIALux IFC Bridge"
                
                markup = ET.SubElement(topic, "Markup")
                viewpoint = ET.SubElement(markup, "Viewpoint")
                ET.SubElement(viewpoint, "Guid").text = str(uuid.uuid4())
                ET.SubElement(viewpoint, "Index").text = "1"
                
                comment = ET.SubElement(markup, "Comment")
                ET.SubElement(comment, "Date").text = datetime.now().isoformat()
                ET.SubElement(comment, "Author").text = "DIALux IFC Bridge"
                ET.SubElement(comment, "Text").text = "; ".join(issues)
                
                related = ET.SubElement(topic, "RelatedElements")
                ET.SubElement(related, "IfcGuid").text = guid
        
        tree = ET.ElementTree(root)
        tree.write(str(bcf_path), encoding="utf-8", xml_declaration=True)
        
        logger.info("BCF topics written to %s (%d topics)", bcf_path, topic_id)
        return bcf_path


def write_results_to_ifc(
    sim: SimModel,
    results_dir: str,
    source_ifc_path: str,
    output_ifc_path: str,
) -> dict[str, Any]:
    """Convenience function for results write-back."""
    writer = ResultsWriteback(sim, results_dir=results_dir, source_ifc_path=source_ifc_path, output_ifc_path=output_ifc_path)
    return writer.run()