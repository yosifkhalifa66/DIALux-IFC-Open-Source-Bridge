"""Build Semantic Intermediate Model (SIM) from IfcModelInspector."""

from __future__ import annotations

import math
import os
from types import SimpleNamespace
from typing import Any
from uuid import uuid5, UUID

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element
import ifcopenshell.util.placement
import ifcopenshell.util.unit

from .entities import (
    SimModel,
    SimProject,
    SimSite,
    SimBuilding,
    SimStorey,
    SimSpace,
    SimElement,
    SimSpaceBoundary,
    SimMaterialLayer,
    SimMaterialLayerSet,
    SimPlacement,
    SimRelationships,
)
from .guid import ifc_guid_to_uuid
from .coordinates import extract_units, extract_coordinates
from .material_map import load_material_map, resolve_material_physics
from .en12464 import load_en12464_config, classify_room_en12464
from ..coordinate_transform import CoordinateTransform
from ..ifc_parser import IfcModelInspector
from ..utils import logger


# Deterministic namespace for synthetic UUIDs
_SIM_NAMESPACE = UUID("d1a1f1c0-2b3e-4f5a-8c9d-0e1f2a3b4c5d")


def _synthetic_uuid(key: str) -> UUID:
    """Generate deterministic UUID for synthetic/derived objects."""
    return uuid5(_SIM_NAMESPACE, key)


def _get_psets_safe(element: Any) -> dict[str, Any]:
    """Safely extract property sets."""
    try:
        return ifcopenshell.util.element.get_psets(element, should_inherit=True) or {}
    except Exception:
        return {}


def _get_qtos_safe(element: Any) -> dict[str, Any]:
    """Safely extract quantity sets."""
    try:
        return ifcopenshell.util.element.get_qtos(element, should_inherit=True) or {}
    except Exception:
        return {}


def _extract_material_layers(product: Any, psets: dict[str, Any], material_map: dict[str, Any]) -> tuple[list[SimMaterialLayerSet], list[SimMaterialLayer]]:
    """Extract material layer sets and resolved physics from IFC product."""
    layersets: list[SimMaterialLayerSet] = []
    flat_layers: list[SimMaterialLayer] = []

    try:
        materials = ifcopenshell.util.element.get_materials(product, should_inherit=True)
    except Exception:
        materials = []

    for mat in materials:
        if mat.is_a("IfcMaterialLayerSet"):
            ls = SimMaterialLayerSet(
                guid=str(getattr(mat, "GlobalId", "") or f"step-{mat.id()}"),
                name=str(getattr(mat, "Name", None) or "Unnamed LayerSet"),
                description=str(getattr(mat, "Description", None) or ""),
            )
            for layer in getattr(mat, "MaterialLayers", []) or []:
                mlayer = layer.Layer if hasattr(layer, "Layer") else None
                mname = str(getattr(mlayer, "Name", None) or "Unknown") if mlayer else "Unknown"
                mguid = str(getattr(mlayer, "GlobalId", "") or f"step-{mlayer.id()}") if mlayer else None
                thickness = float(layer.LayerThickness) if getattr(layer, "LayerThickness", None) is not None else None

                # Resolve physics
                physics = resolve_material_physics(
                    ifc_class=product.is_a(),
                    material_names=[mname],
                    psets=psets,
                    material_map=material_map,
                )

                sim_layer = SimMaterialLayer(
                    name=mname,
                    thickness_m=thickness,
                    material_guid=mguid,
                    reflectance=physics["reflectance"],
                    transmittance=physics["transmittance"],
                    g_value=physics["g_value"],
                    u_value=physics["u_value"],
                    physics_confidence=physics["confidence"],
                    physics_source=physics["source"],
                )
                ls.layers.append(sim_layer)
                flat_layers.append(sim_layer)

            if ls.layers:
                ls.total_thickness_m = sum(l.thickness_m or 0.0 for l in ls.layers)
            layersets.append(ls)

        elif mat.is_a("IfcMaterialLayerSetUsage"):
            # Get the layer set from usage
            if hasattr(mat, "ForLayerSet") and mat.ForLayerSet:
                # Will be handled when we encounter the layer set itself
                pass

        elif mat.is_a("IfcMaterial"):
            # Simple material - create a single layer
            mname = str(getattr(mat, "Name", None) or "Unknown")
            mguid = str(getattr(mat, "GlobalId", "") or f"step-{mat.id()}")

            physics = resolve_material_physics(
                ifc_class=product.is_a(),
                material_names=[mname],
                psets=psets,
                material_map=material_map,
            )

            sim_layer = SimMaterialLayer(
                name=mname,
                thickness_m=None,
                material_guid=mguid,
                reflectance=physics["reflectance"],
                transmittance=physics["transmittance"],
                g_value=physics["g_value"],
                u_value=physics["u_value"],
                physics_confidence=physics["confidence"],
                physics_source=physics["source"],
            )
            flat_layers.append(sim_layer)

    return layersets, flat_layers


def _extract_placement(product: Any, length_scale: float) -> SimPlacement:
    """Extract object placement in world coordinates (metres)."""
    placement = getattr(product, "ObjectPlacement", None)
    if placement is None:
        return SimPlacement()

    try:
        matrix = ifcopenshell.util.placement.get_local_placement(placement)
        loc = matrix[:, 3][:3] * length_scale
        axis = matrix[:3, 2]
        ref = matrix[:3, 0]
        return SimPlacement(
            location_m=(float(loc[0]), float(loc[1]), float(loc[2])),
            axis_dir=(float(axis[0]), float(axis[1]), float(axis[2])),
            ref_dir=(float(ref[0]), float(ref[1]), float(ref[2])),
            ifc_placement=placement,
        )
    except Exception:
        return SimPlacement()


def _extract_relationships(product: Any, model: ifcopenshell.file) -> SimRelationships:
    """Extract all IFC relationships for a product."""
    rels = SimRelationships()
    prod_id = product.id()

    # Containment
    for rel in model.by_type("IfcRelContainedInSpatialStructure"):
        if prod_id in [e.id() for e in getattr(rel, "RelatedElements", []) or []]:
            structure = getattr(rel, "RelatingStructure", None)
            if structure:
                rels.container_guid = str(getattr(structure, "GlobalId", "") or f"step-{structure.id()}")

    # Voids (openings in this element)
    for rel in model.by_type("IfcRelVoidsElement"):
        host = getattr(rel, "RelatingBuildingElement", None)
        opening = getattr(rel, "RelatedOpeningElement", None)
        if host and host.id() == prod_id and opening:
            rels.voids_guids.append(str(getattr(opening, "GlobalId", "") or f"step-{opening.id()}"))

    # Fillings (this element fills an opening)
    for rel in model.by_type("IfcRelFillsElement"):
        filling = getattr(rel, "RelatedBuildingElement", None)
        opening = getattr(rel, "RelatingOpeningElement", None)
        if filling and filling.id() == prod_id and opening:
            rels.fills_guids.append(str(getattr(opening, "GlobalId", "") or f"step-{opening.id()}"))

    # Aggregates / Nests (parent)
    for rel in [*model.by_type("IfcRelAggregates"), *model.by_type("IfcRelNests")]:
        parent = getattr(rel, "RelatingObject", None)
        children = getattr(rel, "RelatedObjects", []) or []
        if any(c.id() == prod_id for c in children) and parent:
            rels.aggregate_guids.append(str(getattr(parent, "GlobalId", "") or f"step-{parent.id()}"))
        if parent and parent.id() == prod_id:
            for c in children:
                rels.component_guids.append(str(getattr(c, "GlobalId", "") or f"step-{c.id()}"))

    # Type
    for rel in model.by_type("IfcRelDefinesByType"):
        if prod_id in [e.id() for e in getattr(rel, "RelatedObjects", []) or []]:
            rel_type = getattr(rel, "RelatingType", None)
            if rel_type:
                rels.type_guid = str(getattr(rel_type, "GlobalId", "") or f"step-{rel_type.id()}")

    # Zones
    for rel in model.by_type("IfcRelAssignsToGroup"):
        group = getattr(rel, "RelatingGroup", None)
        if group and group.is_a("IfcZone") and prod_id in [e.id() for e in getattr(rel, "RelatedObjects", []) or []]:
            rels.zone_guids.append(str(getattr(group, "GlobalId", "") or f"step-{group.id()}"))

    # Systems
    for rel in model.by_type("IfcRelAssignsToGroup"):
        group = getattr(rel, "RelatingGroup", None)
        if group and group.is_a("IfcSystem") and prod_id in [e.id() for e in getattr(rel, "RelatedObjects", []) or []]:
            rels.system_guids.append(str(getattr(group, "GlobalId", "") or f"step-{group.id()}"))

    # Groups
    for rel in model.by_type("IfcRelAssignsToGroup"):
        group = getattr(rel, "RelatingGroup", None)
        if group and group.is_a("IfcGroup") and prod_id in [e.id() for e in getattr(rel, "RelatedObjects", []) or []]:
            rels.group_guids.append(str(getattr(group, "GlobalId", "") or f"step-{group.id()}"))

    return rels


def _extract_space_quantities(space: Any, psets: dict[str, Any], qtos: dict[str, Any]) -> dict[str, float | None]:
    """Extract space quantities from Qto_SpaceBaseQuantities and Psets."""
    result = {
        "net_floor_area": None,
        "gross_floor_area": None,
        "net_volume": None,
        "gross_volume": None,
        "height": None,
        "perimeter": None,
    }

    # Try Qto_SpaceBaseQuantities
    qto = qtos.get("Qto_SpaceBaseQuantities") or qtos.get("BaseQuantities")
    if qto:
        for key, target in [
            ("NetFloorArea", "net_floor_area"),
            ("GrossFloorArea", "gross_floor_area"),
            ("NetVolume", "net_volume"),
            ("GrossVolume", "gross_volume"),
            ("Height", "height"),
            ("Perimeter", "perimeter"),
        ]:
            if key in qto and qto[key] is not None:
                try:
                    result[target] = float(qto[key])
                except (ValueError, TypeError):
                    pass

    # Try Pset_SpaceCommon
    pset = psets.get("Pset_SpaceCommon")
    if pset:
        for key, target in [
            ("NetFloorArea", "net_floor_area"),
            ("GrossFloorArea", "gross_floor_area"),
        ]:
            if key in pset and pset[key] is not None and result[target] is None:
                try:
                    result[target] = float(pset[key])
                except (ValueError, TypeError):
                    pass

    return result


def _compute_space_contours(space: Any, inspector: IfcModelInspector, transform: CoordinateTransform) -> tuple[list[tuple[float, float]], list[list[tuple[float, float]]]]:
    """Compute outer and inner contours for a space from its geometry or boundaries."""
    outer: list[tuple[float, float]] = []
    inners: list[list[tuple[float, float]]] = []

    settings = inspector.get_tessellation_settings()

    try:
        shape = ifcopenshell.geom.create_shape(settings, space)
        geom = shape.geometry
        verts = geom.verts
        faces = geom.faces

        if len(verts) < 9 or len(faces) < 3:
            return outer, inners

        scale = inspector.unit_scale_to_meters
        points = [
            transform.to_project_xy((
                float(verts[i]) * scale,
                float(verts[i + 1]) * scale,
            ))
            for i in range(0, len(verts), 3)
        ]

        # Find bottom face (minimum Z)
        z_values = [float(verts[i + 2]) * scale for i in range(0, len(verts), 3)]
        z_min = min(z_values)

        # Collect triangles at bottom Z
        bottom_polys: list[list[tuple[float, float]]] = []
        for i in range(0, len(faces), 3):
            tri_inds = [int(faces[i + j]) for j in range(3)]
            if any(idx < 0 or idx >= len(points) for idx in tri_inds):
                continue
            tri_z = [z_values[idx] for idx in tri_inds]
            if all(abs(z - z_min) < 0.01 for z in tri_z):
                bottom_polys.append([points[idx] for idx in tri_inds])

        if bottom_polys:
            from shapely.geometry import Polygon
            from shapely.ops import unary_union

            polys = [Polygon(p) for p in bottom_polys if len(p) >= 3]
            if polys:
                union = unary_union(polys)
                if union.geom_type == "Polygon":
                    outer = [(float(x), float(y)) for x, y in union.exterior.coords[:-1]]
                    inners = [[(float(x), float(y)) for x, y in interior.coords[:-1]] for interior in union.interiors]
                elif union.geom_type == "MultiPolygon":
                    # Take largest as outer
                    largest = max(union.geoms, key=lambda p: p.area)
                    outer = [(float(x), float(y)) for x, y in largest.exterior.coords[:-1]]
                    inners = [[(float(x), float(y)) for x, y in interior.coords[:-1]] for interior in largest.interiors]
                    # Add other polygons as inners? No, they're separate spaces

    except Exception as e:
        logger.debug(f"Could not compute contours for space {getattr(space, 'GlobalId', '')}: {e}")

    return outer, inners


def _derive_rooms_from_shell(
    inspector: IfcModelInspector,
    transform: CoordinateTransform,
    material_map: dict[str, Any],
    storeys: dict[str, SimStorey],
    en12464_config: dict[str, Any],
) -> list[SimSpace]:
    """
    Derive rooms from slab + wall footprint when no IfcSpace exists.
    
    Strategy:
    1. Find all IfcSlab elements per storey
    2. Find all IfcWall/IfcWallStandardCase elements per storey  
    3. Use slab boundaries as floor plates, walls as vertical boundaries
    4. Compute room polygons from slab minus wall thicknesses
    5. Flag as derived=True with low confidence
    """
    from shapely.geometry import Polygon, LineString
    from shapely.ops import unary_union, polygonize
    import math
    
    model = inspector.ifc_file
    derived_spaces: list[SimSpace] = []
    scale = inspector.unit_scale_to_meters
    settings = inspector.get_tessellation_settings()
    
    # Group slabs and walls by storey
    slabs_by_storey: dict[str, list] = {}
    walls_by_storey: dict[str, list] = {}
    
    for product in model.by_type("IfcSlab"):
        guid = str(getattr(product, "GlobalId", "") or f"step-{product.id()}")
        storey_name = inspector.element_to_storey.get(guid, "Unassigned")
        if storey_name not in slabs_by_storey:
            slabs_by_storey[storey_name] = []
        slabs_by_storey[storey_name].append(product)
    
    for ifc_class in ("IfcWall", "IfcWallStandardCase"):
        for product in model.by_type(ifc_class):
            guid = str(getattr(product, "GlobalId", "") or f"step-{product.id()}")
            storey_name = inspector.element_to_storey.get(guid, "Unassigned")
            if storey_name not in walls_by_storey:
                walls_by_storey[storey_name] = []
            walls_by_storey[storey_name].append(product)
    
    for storey_name, slabs in slabs_by_storey.items():
        storey = storeys.get(next((sg for sg, s in storeys.items() if s.name == storey_name), None))
        if not storey:
            continue
            
        storey_guid = storey.ifc_guid
        walls = walls_by_storey.get(storey_name, [])
        
        if not slabs:
            continue
            
        # Get slab footprints
        slab_polygons = []
        for slab in slabs:
            try:
                shape = ifcopenshell.geom.create_shape(settings, slab)
                geom = shape.geometry
                verts = geom.verts
                faces = geom.faces
                
                if len(verts) < 9:
                    continue
                    
                points = [
                    transform.to_project_xy((
                        float(verts[i]) * scale,
                        float(verts[i + 1]) * scale,
                    ))
                    for i in range(0, len(verts), 3)
                ]
                
                z_vals = [float(verts[i + 2]) * scale for i in range(0, len(verts), 3)]
                z_min = min(z_vals)
                
                # Find bottom face triangles
                bottom_tris = []
                for i in range(0, len(faces), 3):
                    tri_inds = [int(faces[i + j]) for j in range(3)]
                    if any(idx < 0 or idx >= len(points) for idx in tri_inds):
                        continue
                    tri_z = [z_vals[idx] for idx in tri_inds]
                    if all(abs(z - z_min) < 0.01 for z in tri_z):
                        bottom_tris.append([points[idx] for idx in tri_inds])
                
                if bottom_tris:
                    polys = [Polygon(tri) for tri in bottom_tris if len(tri) >= 3]
                    if polys:
                        union = unary_union(polys)
                        if union.geom_type == "Polygon":
                            slab_polygons.append(union)
                        elif union.geom_type == "MultiPolygon":
                            slab_polygons.extend(list(union.geoms))
                            
            except Exception as e:
                logger.debug(f"Could not get slab footprint for {guid}: {e}")
        
        if not slab_polygons:
            continue
            
        # Get wall centerlines for subdivision
        wall_lines = []
        for wall in walls:
            try:
                shape = ifcopenshell.geom.create_shape(settings, wall)
                geom = shape.geometry
                verts = geom.verts
                faces = geom.faces
                
                if len(verts) < 9:
                    continue
                    
                z_vals = [float(verts[i + 2]) * scale for i in range(0, len(verts), 3)]
                z_min = min(z_vals)
                
                # Get bottom edge
                for i in range(0, len(faces), 3):
                    tri_inds = [int(faces[i + j]) for j in range(3)]
                    if any(idx < 0 or idx >= len(verts)//3 for idx in tri_inds):
                        continue
                    tri_z = [z_vals[idx] for idx in tri_inds]
                    if all(abs(z - z_min) < 0.01 for z in tri_z):
                        # Get edge points
                        tri_pts = [
                            (float(verts[tri_inds[0]*3]) * scale, float(verts[tri_inds[0]*3+1]) * scale),
                            (float(verts[tri_inds[1]*3]) * scale, float(verts[tri_inds[1]*3+1]) * scale),
                            (float(verts[tri_inds[2]*3]) * scale, float(verts[tri_inds[2]*3+1]) * scale),
                        ]
                        # Add edges
                        for a, b in [(0,1), (1,2), (2,0)]:
                            p1 = transform.to_project_xy(tri_pts[a])
                            p2 = transform.to_project_xy(tri_pts[b])
                            wall_lines.append(LineString([p1, p2]))
            except Exception:
                pass
        
        # Union all slab polygons
        total_floor = unary_union(slab_polygons) if slab_polygons else None
        if not total_floor or total_floor.is_empty:
            continue
            
        # Buffer wall lines to create wall polygons for subtraction
        wall_polys = []
        for line in wall_lines:
            if line.length > 0.5:
                wall_polys.append(line.buffer(0.15))  # ~15cm half-thickness
        
        if wall_polys:
            wall_union = unary_union(wall_polys)
            # Subtract walls from floor
            rooms_geom = total_floor.difference(wall_union)
        else:
            rooms_geom = total_floor
            
        # Polygonize the result
        if rooms_geom.geom_type == "Polygon":
            room_polys = [rooms_geom]
        elif rooms_geom.geom_type == "MultiPolygon":
            room_polys = list(rooms_geom.geoms)
        else:
            room_polys = []
            
        # Filter by minimum area
        min_area = 2.0  # m²
        room_polys = [p for p in room_polys if p.area >= min_area]
        
        # Create SimSpace for each derived room
        for i, poly in enumerate(room_polys):
            if not poly.is_valid or poly.area < min_area:
                continue
                
            outer = [(float(x), float(y)) for x, y in poly.exterior.coords[:-1]]
            inners = [[(float(x), float(y)) for x, y in interior.coords[:-1]] for interior in poly.interiors]
            
            # Find floor Z from slabs
            floor_z = storey.elevation_m
            for slab in slabs:
                try:
                    shape = ifcopenshell.geom.create_shape(settings, slab)
                    z_vals = [float(shape.geometry.verts[i+2]) * scale for i in range(0, len(shape.geometry.verts), 3)]
                    floor_z = min(z_vals)
                    break
                except Exception:
                    pass
            
            # Classify derived room
            en12464 = classify_room_en12464(
                SimpleNamespace(PredefinedType="SPACE", Name=f"Derived Room {i+1}"),
                {},
                en12464_config,
            )
            
            derived_spaces.append(SimSpace(
                ifc_guid=f"DERIVED-{storey_guid[:8]}-{i:03d}",
                uuid=_synthetic_uuid(f"DERIVED-{storey_guid}-{i}"),
                name=f"Derived Room {i+1} ({storey.name})",
                long_name=f"Derived from slab/wall geometry on {storey.name}",
                ifc_class="IfcSpace",
                predefined_type="SPACE",
                storey_guid=storey_guid,
                composition_type="ELEMENT",
                interior_or_exterior="INTERNAL",
                floor_z_m=floor_z,
                height_m=2.8,  # Default ceiling height
                contour_outer_m=outer,
                contour_inner_m=inners,
                net_floor_area_m2=poly.area,
                gross_floor_area_m2=poly.area,
                derived=True,
                occupancy_type=en12464["room_type"],
                target_em_lux=en12464.get("target_em_lux"),
                maintenance_factor=en12464.get("maintenance_factor"),
                calc_grid_spacing_m=en12464.get("calc_grid_spacing_m"),
                ugr_limit=en12464.get("ugr_limit"),
                emergency_lighting=en12464.get("emergency_lighting"),
                geometry_diagnostics={"source": "slab_wall_fallback", "confidence": "low", "en12464": en12464},
            ))
    
    if derived_spaces:
        logger.info(f"Derived {len(derived_spaces)} rooms from shell geometry (no IfcSpace)")
    
    return derived_spaces


def build_sim_from_inspector(
    inspector: IfcModelInspector,
    *,
    coordinate_transform: CoordinateTransform | None = None,
    include_native_geometry: bool = True,
    validation_tolerance_pct: float = 2.0,
    max_skip_threshold: int = 10,
) -> SimModel:
    """
    Build complete Semantic Intermediate Model from IfcModelInspector.

    This is the SINGLE semantic extraction point - all exporters consume the SIM.
    """
    model = inspector.ifc_file
    if model is None:
        raise RuntimeError("Inspector has no loaded IFC model")

    # Load material map
    material_map = load_material_map()
    en12464_config = load_en12464_config()

    # Extract units and coordinates
    units = extract_units(model)
    coords = extract_coordinates(model, units["length_scale_to_meters"])

    # Create coordinate transform if not provided
    if coordinate_transform is None:
        room_contours = []
        for space in model.by_type("IfcSpace"):
            outer, _ = _compute_space_contours(space, inspector, CoordinateTransform(
                source_unit_to_meters=inspector.unit_scale_to_meters,
                origin_offset_m=(0.0, 0.0, 0.0),
            ))
            if outer:
                room_contours.append(outer)
        if room_contours:
            coordinate_transform = CoordinateTransform.centered_on_room_contours(
                room_contours,
                source_unit_to_meters=inspector.unit_scale_to_meters,
                output_units_per_meter=1.0,
            )
        else:
            coordinate_transform = CoordinateTransform(
                source_unit_to_meters=inspector.unit_scale_to_meters,
                origin_offset_m=(0.0, 0.0, 0.0),
            )

    sim = SimModel()
    sim.units = units
    sim.coordinates = coords

    # ============================================================
    # 1. PROJECT
    # ============================================================
    projects = model.by_type("IfcProject")
    if projects:
        proj = projects[0]
        sim.project = SimProject(
            ifc_guid=str(getattr(proj, "GlobalId", "") or f"step-{proj.id()}"),
            uuid=UUID(ifc_guid_to_uuid(str(getattr(proj, "GlobalId", "") or f"step-{proj.id()}"))),
            name=str(getattr(proj, "Name", None) or "Unnamed Project"),
            description=str(getattr(proj, "Description", None) or ""),
            authoring_app=inspector.authoring_app,
            ifc_schema=inspector.schema,
            mvd=coords.get("mvd", "Unknown"),
            psets=_get_psets_safe(proj),
            qtos=_get_qtos_safe(proj),
            placement=_extract_placement(proj, inspector.unit_scale_to_meters),
        )

    # ============================================================
    # 2. SITE
    # ============================================================
    sites = model.by_type("IfcSite")
    if sites:
        site = sites[0]
        site_guid = str(getattr(site, "GlobalId", "") or f"step-{site.id()}")
        sim.site = SimSite(
            ifc_guid=site_guid,
            uuid=UUID(ifc_guid_to_uuid(site_guid)),
            name=str(getattr(site, "Name", None) or "IFC import location"),
            description=str(getattr(site, "Description", None) or ""),
            latitude_deg=coords["latitude_deg"],
            longitude_deg=coords["longitude_deg"],
            ref_elevation_m=coords["ref_elevation_m"],
            true_north_deg=coords["true_north_deg"],
            map_conversion=coords["map_conversion"],
            projected_crs=coords["projected_crs"],
            project_base_point_m=coords["project_base_point_m"],
            psets=_get_psets_safe(site),
            qtos=_get_qtos_safe(site),
            placement=_extract_placement(site, inspector.unit_scale_to_meters),
        )

    # ============================================================
    # 3. BUILDINGS
    # ============================================================
    buildings = model.by_type("IfcBuilding")
    for bldg in buildings:
        bguid = str(getattr(bldg, "GlobalId", "") or f"step-{bldg.id()}")
        sim.buildings[bguid] = SimBuilding(
            ifc_guid=bguid,
            uuid=UUID(ifc_guid_to_uuid(bguid)),
            name=str(getattr(bldg, "Name", None) or "Unnamed Building"),
            description=str(getattr(bldg, "Description", None) or ""),
            site_guid=sim.site.ifc_guid if sim.site else None,
            psets=_get_psets_safe(bldg),
            qtos=_get_qtos_safe(bldg),
            placement=_extract_placement(bldg, inspector.unit_scale_to_meters),
        )
        if sim.site:
            sim.site.building_guids.append(bguid)

    # ============================================================
    # 4. STOREYS - compute heights from next storey or room geometry
    # ============================================================
    storey_entities = list(model.by_type("IfcBuildingStorey"))
    # Sort by elevation
    storey_entities.sort(key=lambda s: float(getattr(s, "Elevation", 0) or 0))
    
    for idx, storey in enumerate(storey_entities):
        sguid = str(getattr(storey, "GlobalId", "") or f"step-{storey.id()}")
        elev_raw = getattr(storey, "Elevation", None)
        elev_m = float(elev_raw) * inspector.unit_scale_to_meters if elev_raw is not None else 0.0
        elev_defined = elev_raw is not None

        # Compute storey height: next storey elevation - this elevation, or median room height
        height_m = None
        if idx + 1 < len(storey_entities):
            next_elev_raw = getattr(storey_entities[idx + 1], "Elevation", None)
            if next_elev_raw is not None:
                next_elev_m = float(next_elev_raw) * inspector.unit_scale_to_meters
                height_m = next_elev_m - elev_m
                if height_m < 0.5:  # Sanity check
                    height_m = None
        
        sim_storey = SimStorey(
            ifc_guid=sguid,
            uuid=UUID(ifc_guid_to_uuid(sguid)),
            name=str(getattr(storey, "Name", None) or "Unnamed Storey"),
            building_guid=list(sim.buildings.keys())[0] if sim.buildings else None,
            elevation_m=elev_m,
            elevation_defined=elev_defined,
            height_m=height_m,
            psets=_get_psets_safe(storey),
            qtos=_get_qtos_safe(storey),
            placement=_extract_placement(storey, inspector.unit_scale_to_meters),
        )
        sim.storeys[sguid] = sim_storey

        # Link to building
        for bldg in sim.buildings.values():
            bldg.storey_guids.append(sguid)

    # ============================================================
    # 5. SPACES (IfcSpace) - Rooms with full semantics
    # ============================================================
    spaces = model.by_type("IfcSpace")
    for space in spaces:
        sguid = str(getattr(space, "GlobalId", "") or f"step-{space.id()}")
        storey_name = inspector.element_to_storey.get(sguid, "Unassigned")
        storey_guid = next((sg for sg, s in sim.storeys.items() if s.name == storey_name), None)

        # Compute contours (outer + inner)
        outer, inners = _compute_space_contours(space, inspector, coordinate_transform)

        # Quantities
        psets = _get_psets_safe(space)
        qtos = _get_qtos_safe(space)
        quantities = _extract_space_quantities(space, psets, qtos)

        # Materials
        layersets, flat_layers = _extract_material_layers(space, psets, material_map)

        # Separate floor/ceiling/wall materials from coverings/boundaries
        # (simplified - will enhance with boundary analysis)
        floor_layers = []
        ceiling_layers = []
        wall_layers = []
        for layer in flat_layers:
            name_lower = layer.name.lower()
            if any(k in name_lower for k in ["floor", "slab", "carpet", "tile", "screed"]):
                floor_layers.append(layer)
            elif any(k in name_lower for k in ["ceiling", "plaster", "acoustic"]):
                ceiling_layers.append(layer)
            elif any(k in name_lower for k in ["wall", "gypsum", "plaster", "brick", "concrete", "block"]):
                wall_layers.append(layer)

        sim_space = SimSpace(
            ifc_guid=sguid,
            uuid=UUID(ifc_guid_to_uuid(sguid)),
            name=str(getattr(space, "Name", None) or "Unnamed Room"),
            long_name=str(getattr(space, "LongName", None) or ""),
            ifc_class="IfcSpace",
            predefined_type=str(getattr(space, "PredefinedType", None) or ""),
            type_guid=None,  # Would need IfcRelDefinesByType lookup
            storey_guid=storey_guid,
            composition_type=str(getattr(space, "CompositionType", None) or ""),
            interior_or_exterior=str(getattr(space, "InteriorOrExteriorSpace", None) or ""),
            floor_z_m=0.0,  # Will be set from geometry
            height_m=quantities["height"] or 0.0,
            contour_outer_m=outer,
            contour_inner_m=inners,
            net_floor_area_m2=quantities["net_floor_area"],
            gross_floor_area_m2=quantities["gross_floor_area"],
            net_volume_m3=quantities["net_volume"],
            gross_volume_m3=quantities["gross_volume"],
            perimeter_m=quantities["perimeter"],
            floor_material_layers=floor_layers,
            ceiling_material_layers=ceiling_layers,
            wall_material_layers=wall_layers,
            psets=psets,
            qtos=qtos,
            material_layersets=layersets,
            relationships=_extract_relationships(space, model),
            placement=_extract_placement(space, inspector.unit_scale_to_meters),
            geometry_diagnostics={},
        )
        
        # EN 12464-1 classification
        en12464 = classify_room_en12464(space, psets, en12464_config)
        sim_space.occupancy_type = en12464["room_type"]
        sim_space.target_em_lux = en12464.get("target_em_lux")
        sim_space.maintenance_factor = en12464.get("maintenance_factor")
        sim_space.calc_grid_spacing_m = en12464.get("calc_grid_spacing_m")
        sim_space.ugr_limit = en12464.get("ugr_limit")
        sim_space.emergency_lighting = en12464.get("emergency_lighting")
        sim_space.geometry_diagnostics["en12464"] = {
            "room_type": en12464["room_type"],
            "classification_source": en12464["classification_source"],
            "confidence": en12464["confidence"],
            "target_em_lux": en12464.get("target_em_lux"),
            "ugr_limit": en12464.get("ugr_limit"),
            "emergency_lighting": en12464.get("emergency_lighting"),
        }

        # Compute per-room floor_z and height from geometry (no storey median!)
        if outer:
            try:
                settings = inspector.get_tessellation_settings()
                shape = ifcopenshell.geom.create_shape(settings, space)
                verts = shape.geometry.verts
                scale = inspector.unit_scale_to_meters
                z_vals = [float(verts[i + 2]) * scale for i in range(0, len(verts), 3)]
                floor_z = min(z_vals)
                ceiling_z = max(z_vals)
                sim_space.floor_z_m = floor_z
                geom_height = ceiling_z - floor_z
                # Use geometry height if Qto height not available or significantly different
                if sim_space.height_m == 0.0 or (sim_space.height_m > 0 and abs(sim_space.height_m - geom_height) > 0.1):
                    sim_space.height_m = geom_height
            except Exception:
                pass

        # Link to storey
        if storey_guid and storey_guid in sim.storeys:
            sim.storeys[storey_guid].space_guids.append(sguid)

        sim.spaces[sguid] = sim_space

    # ============================================================
    # 6. SPACE BOUNDARIES (IfcRelSpaceBoundary)
    # ============================================================
    for boundary in model.by_type("IfcRelSpaceBoundary"):
        space = getattr(boundary, "RelatingSpace", None)
        element = getattr(boundary, "RelatedBuildingElement", None)
        if space and element:
            sguid = str(getattr(space, "GlobalId", "") or f"step-{space.id()}")
            eguid = str(getattr(element, "GlobalId", "") or f"step-{element.id()}")
            bg = str(getattr(boundary, "GlobalId", "") or f"step-{boundary.id()}")

            sim.space_boundaries.append(SimSpaceBoundary(
                ifc_guid=bg,
                space_guid=sguid,
                element_guid=eguid,
                level=None,  # 1st/2nd level not directly available
                physical_or_virtual=str(getattr(boundary, "PhysicalOrVirtualBoundary", None) or ""),
                internal_or_external=str(getattr(boundary, "InternalOrExternalBoundary", None) or ""),
                corresponding_boundary_guid=(
                    str(getattr(getattr(boundary, "CorrespondingBoundary", None), "GlobalId", "") or "")
                    or None
                ),
            ))

    # ============================================================
    # 7. ELEMENTS (all other IfcProduct)
    # ============================================================
    relevant_classes = [
        "IfcWall", "IfcWallStandardCase", "IfcCurtainWall",
        "IfcSlab", "IfcRoof", "IfcPlate", "IfcCovering",
        "IfcDoor", "IfcWindow", "IfcOpeningElement",
        "IfcColumn", "IfcBeam", "IfcMember", "IfcPlate",
        "IfcStair", "IfcStairFlight", "IfcRamp", "IfcRampFlight",
        "IfcRailing", "IfcFooting", "IfcPile",
        "IfcFurnishingElement", "IfcBuildingElementProxy",
        "IfcLightFixture", "IfcFlowTerminal", "IfcFlowController",
    ]

    # Get all products that are relevant (skip classes not in schema)
    products = []
    for ifc_class in relevant_classes:
        try:
            products.extend(model.by_type(ifc_class))
        except RuntimeError:
            pass  # Class not in this schema

    # Also get any product not already captured
    for product in model.by_type("IfcProduct"):
        if product.is_a("IfcSpace") or product.is_a("IfcBuildingStorey") or product.is_a("IfcBuilding") or product.is_a("IfcSite") or product.is_a("IfcProject"):
            continue
        if product not in products:
            products.append(product)

    skipped_count = 0

    for product in products:
        try:
            guid = str(getattr(product, "GlobalId", "") or f"step-{product.id()}")

            # Skip if already processed as space/storey/building/site
            if guid in sim.spaces or guid in sim.storeys or guid in sim.buildings or (sim.site and guid == sim.site.ifc_guid):
                continue

            ifc_class = str(product.is_a())
            storey_name = inspector.element_to_storey.get(guid, "Unassigned")
            storey_guid = next((sg for sg, s in sim.storeys.items() if s.name == storey_name), None)

            psets = _get_psets_safe(product)
            qtos = _get_qtos_safe(product)
            layersets, flat_layers = _extract_material_layers(product, psets, material_map)

            # Determine native carrier hint based on Phase 0 capability matrix
            native_carrier = None
            native_carrier_reason = None
            if ifc_class in ("IfcWall", "IfcWallStandardCase", "IfcCurtainWall"):
                native_carrier = "IStoreyElement + GenericGeometryElement"
                native_carrier_reason = "Storey.CreateWall crashes on reload; use storey element contours + tracked mesh"
            elif ifc_class in ("IfcSlab", "IfcRoof", "IfcCovering"):
                native_carrier = "FloorSlabBuilder"
                native_carrier_reason = "Storey.CreateFloorSlab verified working"
            elif ifc_class in ("IfcColumn", "IfcBeam"):
                native_carrier = "RoomElementBuilder (IColumn/IBeam)"
                native_carrier_reason = "IRoomElementOperations verified working"
            elif ifc_class in ("IfcStair", "IfcStairFlight", "IfcRamp", "IfcRampFlight"):
                native_carrier = "RoomElementBuilder (IStep/IRamp)"
                native_carrier_reason = "IRoomElementOperations verified working"
            elif ifc_class in ("IfcCovering",):
                native_carrier = "RoomElementBuilder (ISuspendedCeiling)"
                native_carrier_reason = "CreateSuspendedCeiling verified working"
            elif ifc_class in ("IfcDoor", "IfcWindow", "IfcOpeningElement"):
                native_carrier = "GenericGeometryElement (explicit ObjectGuid)"
                native_carrier_reason = "FillingBuilder/OpeningBuilder failed; geometric cutout with physics from Pset"
            elif ifc_class in ("IfcLightFixture",):
                native_carrier = "GenericGeometryElement (explicit ObjectGuid) + STF/ULD fallback"
                native_carrier_reason = "ILuminaireOperations needs ILightScene; photometry via sidecar"
            else:
                native_carrier = "GenericGeometryElement (explicit ObjectGuid)"
                native_carrier_reason = "Fallback for unclassified elements"

            sim_element = SimElement(
                ifc_guid=guid,
                uuid=UUID(ifc_guid_to_uuid(guid)),
                name=str(getattr(product, "Name", None) or ifc_class),
                ifc_class=ifc_class,
                predefined_type=str(getattr(product, "PredefinedType", None) or ""),
                type_guid=None,
                storey_guid=storey_guid,
                bounds_m=None,  # Could compute from tessellation
                material_layersets=layersets,
                material_layers=flat_layers,
                psets=psets,
                qtos=qtos,
                relationships=_extract_relationships(product, model),
                placement=_extract_placement(product, inspector.unit_scale_to_meters),
                native_carrier=native_carrier,
                native_carrier_reason=native_carrier_reason,
            )

            sim.elements[guid] = sim_element

            if storey_guid and storey_guid in sim.storeys:
                sim.storeys[storey_guid].element_guids.append(guid)

        except Exception as e:
            skipped_count += 1
            reason = str(e)[:180]
            sim.skipped_products.append({
                "guid": str(getattr(product, "GlobalId", "") or f"step-{product.id()}"),
                "class": str(product.is_a()),
                "reason": reason,
            })
            logger.warning(f"Skipped product {guid} ({product.is_a()}): {reason}")

    # ============================================================
    # 8. ROOM FALLBACK (if no IfcSpace)
    # ============================================================
    if not sim.spaces:
        derived = _derive_rooms_from_shell(inspector, coordinate_transform, material_map, sim.storeys, en12464_config)
        for ds in derived:
            sim.spaces[ds.ifc_guid] = ds
            if ds.storey_guid and ds.storey_guid in sim.storeys:
                sim.storeys[ds.storey_guid].space_guids.append(ds.ifc_guid)

    # ============================================================
    # 9. VALIDATION GATE (quantity validation)
    # ============================================================
    validation_results = {"spaces_checked": 0, "warnings": [], "failures": []}
    for space in sim.spaces.values():
        if space.net_floor_area_m2 is not None and space.contour_outer_m:
            from shapely.geometry import Polygon
            try:
                poly = Polygon(space.contour_outer_m)
                for inner in space.contour_inner_m:
                    if len(inner) >= 3:
                        poly = poly.difference(Polygon(inner))
                computed_area = poly.area
                if space.net_floor_area_m2 > 0:
                    diff_pct = abs(computed_area - space.net_floor_area_m2) / space.net_floor_area_m2 * 100
                    if diff_pct > validation_tolerance_pct:
                        validation_results["warnings"].append(
                            f"Space {space.ifc_guid} ({space.name}): computed area {computed_area:.2f} vs Qto {space.net_floor_area_m2:.2f} = {diff_pct:.1f}% diff"
                        )
                        if diff_pct > validation_tolerance_pct * 5:  # 10% = failure
                            validation_results["failures"].append(
                                f"Space {space.ifc_guid} ({space.name}): area mismatch >10%"
                            )
            except Exception:
                pass
        validation_results["spaces_checked"] += 1

    sim.validation_results = validation_results

    # Log summary
    logger.info(
        f"SIM built: 1 project, {1 if sim.site else 0} site, {len(sim.buildings)} buildings, "
        f"{len(sim.storeys)} storeys, {len(sim.spaces)} spaces, {len(sim.elements)} elements, "
        f"{len(sim.space_boundaries)} space boundaries, {skipped_count} skipped"
    )
    if validation_results["warnings"]:
        logger.warning(f"Quantity validation: {len(validation_results['warnings'])} warnings, {len(validation_results['failures'])} failures")

    return sim