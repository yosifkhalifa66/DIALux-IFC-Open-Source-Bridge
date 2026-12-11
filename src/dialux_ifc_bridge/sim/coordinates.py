"""IFC unit, georeferencing (IfcMapConversion, IfcProjectedCRS, RefElevation, true north), and MVD extraction."""

from __future__ import annotations

import math
from typing import Any

import ifcopenshell.util.unit

from .guid import ifc_guid_to_uuid


def _compound_angle_to_degrees(value: Any) -> float | None:
    if not value or not isinstance(value, (list, tuple)):
        return None
    parts = [float(item) for item in value]
    sign = -1.0 if any(part < 0 for part in parts) else 1.0
    parts = [abs(part) for part in parts]
    deg = parts[0] if len(parts) > 0 else 0.0
    minutes = parts[1] if len(parts) > 1 else 0.0
    seconds = parts[2] if len(parts) > 2 else 0.0
    micro = parts[3] if len(parts) > 3 else 0.0
    return sign * (deg + minutes / 60.0 + (seconds + micro / 1_000_000.0) / 3600.0)


def extract_mvd(ifc_file: Any) -> str:
    """Extract declared Model View Definition (MVD) from IFC header file_description."""
    try:
        desc = list(getattr(ifc_file.header.file_description, "description", ()) or ())
        for item in desc:
            text = str(item)
            if "ViewDefinition" in text:
                return text
        return "; ".join(str(item) for item in desc) if desc else "Unknown"
    except Exception:
        return "Unknown"


def extract_units(ifc_file: Any) -> dict[str, Any]:
    """Extract length, angle, area, and volume units and SI conversion scales."""
    length_scale = float(ifcopenshell.util.unit.calculate_unit_scale(ifc_file, "LENGTHUNIT"))
    if not math.isfinite(length_scale) or length_scale <= 0:
        raise ValueError(f"IFC contains an invalid length-unit scale: {length_scale!r}")

    try:
        angle_scale = float(ifcopenshell.util.unit.calculate_unit_scale(ifc_file, "PLANEANGLEUNIT"))
        if not math.isfinite(angle_scale) or angle_scale <= 0:
            angle_scale = 1.0
    except Exception:
        angle_scale = 1.0

    try:
        area_scale = float(ifcopenshell.util.unit.calculate_unit_scale(ifc_file, "AREAUNIT"))
        if not math.isfinite(area_scale) or area_scale <= 0:
            area_scale = length_scale ** 2
    except Exception:
        area_scale = length_scale ** 2

    try:
        volume_scale = float(ifcopenshell.util.unit.calculate_unit_scale(ifc_file, "VOLUMEUNIT"))
        if not math.isfinite(volume_scale) or volume_scale <= 0:
            volume_scale = length_scale ** 3
    except Exception:
        volume_scale = length_scale ** 3

    def _unit_label(unit_type: str, default_label: str) -> str:
        for assignment in ifc_file.by_type("IfcUnitAssignment"):
            for unit in getattr(assignment, "Units", ()) or ():
                if getattr(unit, "UnitType", None) == unit_type:
                    if unit.is_a("IfcSIUnit"):
                        prefix = getattr(unit, "Prefix", None) or ""
                        name = getattr(unit, "Name", default_label) or default_label
                        return f"{prefix}{name}".upper()
                    return str(getattr(unit, "Name", None) or unit.is_a())
        return default_label

    return {
        "length_unit": _unit_label("LENGTHUNIT", "UNKNOWN"),
        "length_scale_to_meters": length_scale,
        "angle_unit": _unit_label("PLANEANGLEUNIT", "RADIAN"),
        "angle_scale_to_radians": angle_scale,
        "area_unit": _unit_label("AREAUNIT", "SQUARE_METRE"),
        "area_scale_to_sq_meters": area_scale,
        "volume_unit": _unit_label("VOLUMEUNIT", "CUBIC_METRE"),
        "volume_scale_to_cu_meters": volume_scale,
    }


def extract_coordinates(ifc_file: Any, length_scale_to_meters: float) -> dict[str, Any]:
    """Extract site geolocation, RefElevation, true north, IfcMapConversion, and IfcProjectedCRS."""
    sites = ifc_file.by_type("IfcSite")
    site = sites[0] if sites else None
    site_guid = str(getattr(site, "GlobalId", "") or f"step-{site.id()}") if site else None
    site_uuid = ifc_guid_to_uuid(site_guid) if site_guid else None
    site_name = str(getattr(site, "Name", None) or "IFC import location") if site else "IFC import location"
    lat = _compound_angle_to_degrees(getattr(site, "RefLatitude", None)) if site else None
    lon = _compound_angle_to_degrees(getattr(site, "RefLongitude", None)) if site else None
    ref_elev_raw = getattr(site, "RefElevation", None) if site else None
    ref_elev_m = float(ref_elev_raw) * length_scale_to_meters if ref_elev_raw is not None else None

    true_north_deg = 0.0
    for ctx in ifc_file.by_type("IfcGeometricRepresentationContext"):
        tn = getattr(ctx, "TrueNorth", None)
        if tn is not None:
            ratios = list(getattr(tn, "DirectionRatios", ()) or ())
            if len(ratios) >= 2:
                # TrueNorth vector (x, y); in DIALux/BIM north = +Y (0, 1) -> atan2(x, y)
                true_north_deg = math.degrees(math.atan2(float(ratios[0]), float(ratios[1])))
                break

    map_conversion: dict[str, Any] | None = None
    projected_crs: dict[str, Any] | None = None
    if getattr(ifc_file, "schema", "IFC2X3") != "IFC2X3":
        try:
            conversions = ifc_file.by_type("IfcMapConversion")
            if conversions:
                mc = conversions[0]
                map_conversion = {
                    "eastings": float(getattr(mc, "Eastings", 0.0) or 0.0),
                    "northings": float(getattr(mc, "Northings", 0.0) or 0.0),
                    "orthogonal_height": float(getattr(mc, "OrthogonalHeight", 0.0) or 0.0),
                    "x_axis_abscissa": float(getattr(mc, "XAxisAbscissa", 1.0) or 1.0),
                    "x_axis_ordinate": float(getattr(mc, "XAxisOrdinate", 0.0) or 0.0),
                    "scale": float(getattr(mc, "Scale", 1.0) or 1.0),
                }
        except Exception:
            map_conversion = None
        try:
            crs_list = ifc_file.by_type("IfcProjectedCRS")
            if crs_list:
                crs = crs_list[0]
                projected_crs = {
                    "name": getattr(crs, "Name", None),
                    "description": getattr(crs, "Description", None),
                    "geodetic_datum": getattr(crs, "GeodeticDatum", None),
                    "vertical_datum": getattr(crs, "VerticalDatum", None),
                    "map_projection": getattr(crs, "MapProjection", None),
                    "map_zone": getattr(crs, "MapZone", None),
                }
        except Exception:
            projected_crs = None

    return {
        "site_guid": site_guid,
        "site_uuid": site_uuid,
        "site_name": site_name,
        "latitude_deg": lat,
        "longitude_deg": lon,
        "ref_elevation_m": ref_elev_m,
        "true_north_deg": true_north_deg,
        "map_conversion": map_conversion,
        "projected_crs": projected_crs,
        "project_base_point_m": [0.0, 0.0, 0.0],
    }
