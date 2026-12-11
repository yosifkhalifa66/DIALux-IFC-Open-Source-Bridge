"""Create a DIALux evo project with native buildings, storeys, and rooms."""

from __future__ import annotations

import json
import math
import os
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable

import ifcopenshell.geom

from .coordinate_transform import CoordinateTransform
from .dialux_bridge import find_dialux_executable
from .ifc_parser import IfcModelInspector
from .obj_exporter import DialuxObjExporter
from .utils import logger

ProgressCallback = Callable[[float, str], None]
NATIVE_HOST_NAME = "DialuxIfcNativeHost.exe"


def build_native_model_plan(
    inspector: IfcModelInspector | None,
    room_records: list[dict[str, Any]],
    *,
    coordinate_transform: CoordinateTransform | None = None,
    geometry_origin_m: tuple[float, float, float] | None = None,
    workplane_m: float = 0.85,
    include_native_geometry: bool = True,
    project_name: str | None = None,
    site_info: dict[str, Any] | None = None,
    building_contour_m: list[tuple[float, float]] | None = None,
    progress_callback: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
    # GAP-CAD-16, GAP-CAD-17: Height/level model improvements
    default_room_height_m: float = 3.0,
    slab_thickness_m: float = 0.2,
    exterior_wall_thickness_m: float = 0.25,
    interior_wall_thickness_m: float = 0.15,
    per_room_heights: dict[str, float] | None = None,  # room_name -> height_m
) -> dict[str, Any]:
    if not room_records:
        raise ValueError("The selected IFC storeys contain no rooms to create in DIALux.")
    if not math.isfinite(workplane_m) or workplane_m <= 0:
        raise ValueError("The room workplane must be a finite height greater than zero.")
    if not math.isfinite(default_room_height_m) or default_room_height_m <= workplane_m:
        raise ValueError("Default room height must be greater than workplane height.")

    if coordinate_transform is not None and geometry_origin_m is not None:
        raise ValueError("Pass a coordinate transform or an origin offset, not both.")
    if coordinate_transform is None:
        origin = geometry_origin_m if geometry_origin_m is not None else (0.0, 0.0, 0.0)
        coordinate_transform = CoordinateTransform(
            origin_offset_m=tuple(float(value) for value in origin)
        )
    building_contour = []
    if building_contour_m:
        if len(building_contour_m) < 3:
            raise ValueError("A native building outline requires at least three contour points.")
        building_contour = [
            list(coordinate_transform.to_project_xy((float(point[0]), float(point[1]))))
            for point in building_contour_m
        ]
        if any(not math.isfinite(value) for point in building_contour for value in point):
            raise ValueError("The native building outline contains non-finite coordinates.")

    room_records = canonicalize_room_storey_assignments(room_records)
    grouped: dict[str, list[dict[str, Any]]] = {}
    for room in room_records:
        storey_name = str(room.get("source_storey") or "Unassigned").strip()
        if not storey_name or storey_name.casefold() == "unassigned":
            raise ValueError(
                f"Room '{room.get('name') or 'Unnamed room'}' has no IFC storey assignment. "
                "Correct its IFC spatial containment before creating native levels."
            )
        grouped.setdefault(storey_name, []).append(
            {
                **room,
                "source_ifc_storey": str(
                    room.get("source_ifc_storey") or storey_name
                ),
            }
        )
    storeys: list[dict[str, Any]] = []
    for name, rooms in grouped.items():
        elevations = [
            float(room["source_storey_elevation_m"])
            for room in rooms
            if room.get("source_storey_elevation_m") is not None
        ]
        if elevations and not all(math.isfinite(value) for value in elevations):
            raise ValueError(f"Storey '{name}' contains a non-finite IFC elevation.")
        if elevations and max(elevations) - min(elevations) > 0.01:
            raise ValueError(f"Rooms assigned to '{name}' report inconsistent IFC storey elevations.")
        floor_heights = [float(room["floor_z_m"]) for room in rooms]
        room_heights = [float(room["height_m"]) for room in rooms]
        if not all(math.isfinite(value) for value in floor_heights + room_heights):
            raise ValueError(f"Storey '{name}' contains a room with invalid geometry measurements.")
        elevation = statistics.median(floor_heights)
        if max(floor_heights) - min(floor_heights) > 0.02:
            raise ValueError(
                f"Rooms assigned to '{name}' have floor elevations that vary by more than 2 cm. "
                "A single native DIALux storey would misplace some rooms; correct the IFC storey "
                "assignment or split rooms onto their actual levels."
            )
        source_elevation = elevations[0] if elevations else None
        if source_elevation is not None and abs(source_elevation - elevation) > 0.05:
            logger.warning(
                "Storey '%s' IFC elevation (%.4f m) differs from its room-floor geometry (%.4f m); "
                "using room geometry so native rooms align with the exported OBJ.",
                name,
                source_elevation,
                elevation,
            )
        height = statistics.median(room_heights)

        native_rooms = []
        for index, room in enumerate(rooms, start=1):
            raw_name = " ".join(str(room.get("name") or f"Room {index}").split()).strip()
            name_for_dialux = raw_name[:80].rstrip() or f"Room {index}"
            contour = room.get("contour_m")
            if not isinstance(contour, (list, tuple)) or len(contour) < 3:
                raise ValueError(f"Room '{raw_name or index}' has no usable closed floor contour.")
            points = []
            for point in contour:
                if len(point) != 2:
                    raise ValueError(f"Room '{raw_name or index}' has an invalid floor contour point.")
                x, y = coordinate_transform.to_project_xy(
                    (float(point[0]), float(point[1]))
                )
                if not math.isfinite(x) or not math.isfinite(y):
                    raise ValueError(f"Room '{raw_name or index}' has non-finite floor coordinates.")
                points.append([x, y])
            geometry_diagnostics = room.get("geometry_diagnostics") or {}

            # GAP-CAD-16: Per-room height override
            room_name = str(room.get("name") or name_for_dialux)
            if per_room_heights and room_name in per_room_heights:
                room_height_m = float(per_room_heights[room_name])
            else:
                room_height_m = float(room.get("height_m", default_room_height_m))

            native_rooms.append(
                {
                    "name": name_for_dialux,
                    "ifc_global_id": str(room.get("ifc_global_id") or ""),
                    "source_name": str(room.get("name") or name_for_dialux),
                    "source_ifc_storey": str(room["source_ifc_storey"]),
                    "floor_z_m": float(room["floor_z_m"]),
                    "height_m": room_height_m,
                    "geometry_diagnostics": geometry_diagnostics,
                    "contour": points,
                }
            )

        storeys.append(
            {
                "name": name[:80],
                "elevation_m": coordinate_transform.to_project_elevation(elevation),
                "source_elevation_m": (
                    coordinate_transform.to_project_elevation(source_elevation)
                    if source_elevation is not None
                    else None
                ),
                "elevation_basis": "room geometry",
                "height_m": height,
                "height_basis": "median_room_geometry",
                "rooms": native_rooms,
            }
        )

    storeys.sort(key=lambda storey: (storey["elevation_m"], storey["name"].casefold()))
    for index, storey in enumerate(storeys[:-1]):
        next_elevation = storeys[index + 1]["elevation_m"]
        floor_gap = next_elevation - storey["elevation_m"]
        if floor_gap > 0.05:
            storey["height_m"] = floor_gap
            storey["height_basis"] = "next_selected_storey_floor"
    for storey in storeys:
        if storey["height_m"] <= workplane_m:
            raise ValueError(
                f"Storey '{storey['name']}' has a height of {storey['height_m']:.3f} m, "
                f"not above the configured {workplane_m:.3f} m workplane."
            )
    used_room_names: set[str] = set()
    for storey in storeys:
        for room in storey["rooms"]:
            base_name = room["name"].strip() or "Room"
            candidate = base_name
            suffix = 2
            while candidate.casefold() in used_room_names:
                candidate = f"{base_name} ({suffix})"
                suffix += 1
            used_room_names.add(candidate.casefold())
            room["name"] = candidate
    native_elements: list[dict[str, Any]] = []
    native_geometry_warnings: list[str] = []
    if include_native_geometry:
        if inspector is None:
            raise ValueError("Native IFC meshes require an IFC model inspector.")
        native_elements, native_geometry_warnings = _build_native_elements(
            inspector, storeys, coordinate_transform,
            progress_callback=progress_callback, cancel_event=cancel_event,
        )
    return {
        "project_name": str(
            project_name or (inspector.project_name if inspector is not None else "DIALux Building")
        ).strip() or "DIALux Building",
        "site": site_info or (
            _ifc_site_info(inspector)
            if inspector is not None
            else {
                "location": "CAD import location",
                "latitude_degrees": None,
                "longitude_degrees": None,
            }
        ),
        "workplane_m": workplane_m,
        "coordinate_transform": coordinate_transform.to_metadata(),
        "geometry_warnings": [
            warning
            for room in room_records
            for warning in (room.get("geometry_diagnostics") or {}).get("warnings", [])
        ],
        "native_geometry_warnings": native_geometry_warnings,
        "native_elements": native_elements,
        "building_contour": building_contour,
        "storeys": storeys,
    }


def _build_native_elements(
    inspector: IfcModelInspector,
    storeys: list[dict[str, Any]],
    transform: CoordinateTransform,
    *,
    progress_callback: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Tessellate selected IFC products for native DIALux generic geometry objects."""
    model = getattr(inspector, "ifc_file", None)
    settings_factory = getattr(inspector, "get_tessellation_settings", None)
    if model is None or not callable(settings_factory):
        return [], []
    storey_elevations = {
        storey["name"]: float(storey["elevation_m"])
        for storey in storeys
    }
    selected_storeys = set(storey_elevations)
    settings = settings_factory()
    material_resolver = DialuxObjExporter(inspector)
    result: list[dict[str, Any]] = []
    skipped: list[str] = []
    missing_representations: list[str] = []
    assignment_warnings: list[str] = []
    products = model.by_type("IfcProduct")
    candidates = []
    for product in products:
        if product.is_a("IfcSpace") or product.is_a("IfcOpeningElement"):
            continue
        if getattr(product, "Representation", None) is None:
            global_id = str(getattr(product, "GlobalId", "") or f"step-{product.id()}")
            assigned_storey = inspector.element_to_storey.get(global_id)
            visually_important = any(
                product.is_a(ifc_class)
                for ifc_class in (
                    "IfcWall",
                    "IfcSlab",
                    "IfcRoof",
                    "IfcDoor",
                    "IfcWindow",
                    "IfcCurtainWall",
                )
            )
            if visually_important and (
                assigned_storey in selected_storeys
                or assigned_storey in (None, "", "Unassigned")
            ):
                missing_representations.append(
                    f"{product.is_a()} {global_id}: no IFC representation; the element cannot be rendered."
                )
            continue
        assigned_storey = inspector.element_to_storey.get(
            str(getattr(product, "GlobalId", "") or f"step-{product.id()}")
        )
        if assigned_storey in selected_storeys or assigned_storey in (None, "", "Unassigned"):
            candidates.append(product)
    for product_index, product in enumerate(candidates, start=1):
        if cancel_event is not None and cancel_event.is_set():
            raise InterruptedError("Native IFC geometry conversion was cancelled.")
        if progress_callback and (product_index == 1 or product_index % 20 == 0):
            progress_callback(
                0.05 + 0.2 * product_index / max(1, len(candidates)),
                f"Tessellating native IFC geometry ({product_index:,}/{len(candidates):,})...",
            )
        guid = str(getattr(product, "GlobalId", "") or f"step-{product.id()}")
        storey_name = inspector.element_to_storey.get(guid)
        try:
            shape = ifcopenshell.geom.create_shape(settings, product)
            vertices = shape.geometry.verts
            faces = shape.geometry.faces
            if len(vertices) < 9 or len(vertices) % 3:
                raise ValueError("tessellation returned incomplete vertex coordinates")
            if not faces or len(faces) % 3:
                raise ValueError("tessellation returned no complete triangles")
            points = [
                transform.to_project_point_m(
                    tuple(float(vertices[index + axis]) * inspector.unit_scale_to_meters for axis in range(3))
                )
                for index in range(0, len(vertices), 3)
            ]
            if storey_name not in selected_storeys:
                base_z = min(point[2] for point in points)
                distances = {
                    name: abs(elevation - base_z)
                    for name, elevation in storey_elevations.items()
                }
                nearest_distance = min(distances.values())
                nearest_storeys = [
                    name for name, distance in distances.items()
                    if math.isclose(distance, nearest_distance, rel_tol=0.0, abs_tol=1e-6)
                ]
                if len(nearest_storeys) != 1:
                    raise ValueError(
                        "IFC storey is unassigned and geometry is equally close to multiple selected storeys"
                    )
                storey_name = nearest_storeys[0]
                assignment_warnings.append(
                    f"{product.is_a()} {guid}: IFC storey is unassigned; assigned to "
                    f"'{storey_name}' by lowest geometry elevation."
                )
            if any(not math.isfinite(value) for point in points for value in point):
                raise ValueError("tessellation returned non-finite coordinates")
            if storey_name not in selected_storeys:
                continue
            native_points = [
                (point[0], point[1], point[2] - storey_elevations[storey_name])
                for point in points
            ]
            geometry_materials = getattr(shape.geometry, "materials", ()) or ()
            face_material_ids = getattr(shape.geometry, "material_ids", ()) or ()
            has_face_material_ids = len(face_material_ids) == len(faces) // 3
            materials: list[dict[str, Any]] = []
            material_indices: dict[int, int] = {}
            triangle_material_ids: list[int] = []
            material_triangle_counts: dict[str, int] = {}
            fallback_material_id: int | None = None
            triangles = []
            world_triangle_points = []
            for index in range(0, len(faces), 3):
                tri_indices = [int(faces[index + axis]) for axis in range(3)]
                if any(vertex < 0 or vertex >= len(points) for vertex in tri_indices):
                    raise ValueError("invalid tessellation face index")
                triangle = [native_points[vertex] for vertex in tri_indices]
                edge_a = tuple(triangle[1][axis] - triangle[0][axis] for axis in range(3))
                edge_b = tuple(triangle[2][axis] - triangle[0][axis] for axis in range(3))
                cross = (
                    edge_a[1] * edge_b[2] - edge_a[2] * edge_b[1],
                    edge_a[2] * edge_b[0] - edge_a[0] * edge_b[2],
                    edge_a[0] * edge_b[1] - edge_a[1] * edge_b[0],
                )
                if sum(value * value for value in cross) <= 1e-24:
                    raise ValueError("tessellation contains a degenerate triangle")
                triangles.append(triangle)
                world_triangle_points.extend(points[vertex] for vertex in tri_indices)
                face_index = index // 3
                style_index = int(face_material_ids[face_index]) if has_face_material_ids else -1
                style = geometry_materials[style_index] if 0 <= style_index < len(geometry_materials) else None
                if style is None:
                    if fallback_material_id is None:
                        material_name, definition = material_resolver._resolve_material(product, str(product.is_a()))
                        fallback_material_id = len(materials)
                        materials.append(_native_material_record(material_name, definition))
                    material_id = fallback_material_id
                else:
                    material_id = material_indices.get(style_index, -1)
                    if material_id < 0:
                        material_name, definition = material_resolver._resolve_material(
                            product,
                            str(product.is_a()),
                            style=style,
                        )
                        material_id = len(materials)
                        material_indices[style_index] = material_id
                        materials.append(_native_material_record(material_name, definition))
                triangle_material_ids.append(material_id)
                material_name = str(materials[material_id]["name"])
                material_triangle_counts[material_name] = material_triangle_counts.get(material_name, 0) + 1
            if not triangles:
                raise ValueError("tessellation contains no valid triangles")
            raw_name = " ".join(str(getattr(product, "Name", None) or product.is_a()).split())
            identity_suffix = f" [{guid[:72]}]"
            display_name = f"{product.is_a()}: {raw_name}"
            result.append({
                "name": display_name[: 80 - len(identity_suffix)].rstrip() + identity_suffix,
                "storey": storey_name,
                "ifc_global_id": guid,
                "ifc_type": str(product.is_a()),
                "triangle_count": len(triangles),
                "materials": materials,
                "triangle_material_ids": triangle_material_ids,
                "material_triangle_counts": material_triangle_counts,
                "bounds_m": {
                    "min": [min(point[axis] for point in world_triangle_points) for axis in range(3)],
                    "max": [max(point[axis] for point in world_triangle_points) for axis in range(3)],
                },
                "storey_assignment_basis": (
                    "ifc_containment"
                    if inspector.element_to_storey.get(guid) == storey_name
                    else "lowest_geometry_elevation"
                ),
                "triangles": triangles,
            })
        except Exception as exc:
            reason = " ".join(str(exc).split())[:180]
            skipped.append(f"{product.is_a()} {guid}: {reason}")
    if skipped:
        logger.warning("Could not tessellate %d IFC products for native geometry; first: %s", len(skipped), skipped[0])
    if missing_representations:
        logger.warning(
            "Found %d visually important IFC products without geometry representations; first: %s",
            len(missing_representations),
            missing_representations[0],
        )
    return result, skipped + missing_representations + assignment_warnings


def _native_material_record(name: str, definition: dict[str, Any]) -> dict[str, Any]:
    color = definition.get("Kd", (0.75, 0.75, 0.75))
    if not isinstance(color, (tuple, list)) or len(color) != 3:
        raise ValueError(f"IFC material '{name}' has an invalid base color.")
    raw_diffuse = [float(channel) for channel in color]
    opacity = float(definition.get("d", 1.0))
    if not all(math.isfinite(channel) for channel in raw_diffuse) or not math.isfinite(opacity):
        raise ValueError(f"IFC material '{name}' has non-finite color or opacity values.")
    return {
        "name": name,
        "diffuse_rgb": [min(1.0, max(0.0, channel)) for channel in raw_diffuse],
        "transparency": 1.0 - min(1.0, max(0.0, opacity)),
        "index_of_refraction": 1.5,
    }


def canonicalize_room_storey_assignments(
    room_records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Move rooms to a unique level whose elevation matches their floor geometry.

    IFC spatial containment can be wrong even when an IfcSpace has usable geometry.
    Resolve those records before callers apply a selected-storey filter so a room
    assigned to a modeling-reference level is not silently omitted from its real level.
    """
    grouped: dict[str, list[dict[str, Any]]] = {}
    for index, room in enumerate(room_records):
        storey_name = str(room.get("source_storey") or "Unassigned").strip() or "Unassigned"
        grouped.setdefault(storey_name, []).append({**room, "__bridge_order": index})
    _reassign_misleveled_room_groups(grouped)
    canonical_records = [room for rooms in grouped.values() for room in rooms]
    canonical_records.sort(key=lambda room: int(room.pop("__bridge_order")))
    return canonical_records


def _reassign_misleveled_room_groups(grouped: dict[str, list[dict[str, Any]]]) -> None:
    group_levels: dict[str, tuple[float, float | None] | None] = {}
    for name, rooms in grouped.items():
        floors = [float(room["floor_z_m"]) for room in rooms]
        source_elevations = [
            float(room["source_storey_elevation_m"])
            for room in rooms
            if room.get("source_storey_elevation_m") is not None
        ]
        if not all(math.isfinite(value) for value in floors + source_elevations):
            group_levels[name] = None
            continue
        group_levels[name] = (
            statistics.median(floors),
            statistics.median(source_elevations) if source_elevations else None,
        )

    for name, rooms in list(grouped.items()):
        current = group_levels[name]
        if current is None:
            continue
        floor_elevation, source_elevation = current
        if source_elevation is None or abs(floor_elevation - source_elevation) <= 0.05:
            continue
        matches = [
            candidate
            for candidate, levels in group_levels.items()
            if candidate != name
            and levels is not None
            and levels[1] is not None
            and abs(levels[0] - levels[1]) <= 0.05
            and abs(levels[0] - floor_elevation) <= 0.02
        ]
        if len(matches) != 1:
            continue

        target = matches[0]
        target_source_elevation = group_levels[target][1]
        grouped[target].extend(
            {
                **room,
                "source_storey": target,
                "source_storey_elevation_m": target_source_elevation,
            }
            for room in rooms
        )
        del grouped[name]
        logger.warning(
            "Rooms assigned to IFC storey '%s' are at %.4f m, matching storey '%s' "
            "(%.4f m); placing them on that verified native level.",
            name,
            floor_elevation,
            target,
            target_source_elevation,
        )


def _ifc_site_info(inspector: IfcModelInspector) -> dict[str, Any]:
    location = "IFC import location"
    latitude = None
    longitude = None
    ifc_file = getattr(inspector, "ifc_file", None)
    if ifc_file is not None:
        sites = ifc_file.by_type("IfcSite")
        if sites:
            site = sites[0]
            location = str(getattr(site, "Name", None) or "").strip() or location
            latitude = _compound_angle_to_degrees(getattr(site, "RefLatitude", None), "latitude")
            longitude = _compound_angle_to_degrees(getattr(site, "RefLongitude", None), "longitude")
    return {
        "location": location,
        "latitude_degrees": latitude,
        "longitude_degrees": longitude,
    }


def _compound_angle_to_degrees(value: Any, label: str) -> float | None:
    if value is None:
        return None
    parts = [int(component) for component in value]
    if len(parts) != 4:
        raise ValueError(f"IFC site {label} must contain four DMS components.")
    if not 0 <= abs(parts[1]) < 60 or not 0 <= abs(parts[2]) < 60 or not 0 <= abs(parts[3]) < 1_000_000:
        raise ValueError(f"IFC site {label} contains invalid DMS components.")
    sign = -1 if next((part < 0 for part in parts if part != 0), False) else 1
    degrees, minutes, seconds, microseconds = (abs(part) for part in parts)
    result = sign * (degrees + minutes / 60 + (seconds + microseconds / 1_000_000) / 3600)
    limit = 90 if label == "latitude" else 180
    if not math.isfinite(result) or abs(result) > limit:
        raise ValueError(f"IFC site {label} is outside the valid geographic range.")
    return result


class DialuxNativeProjectExporter:
    """Runs the version-pinned native adapter and reload-verifies its .evo output."""

    def __init__(self, *, host_path: str | None = None, dialux_install: str | None = None) -> None:
        self.host_path = Path(host_path) if host_path else self._find_native_host()
        executable = find_dialux_executable()
        self.dialux_install = Path(dialux_install or (Path(executable).parent if executable else ""))

    def probe_drawing_scale(
        self,
        source_file: str,
        drawing_scale_unit: str,
        *,
        cancel_event: threading.Event | None = None,
    ) -> float:
        """Measure the scale DIALux actually applies before generating aligned geometry."""
        if not self.host_path.is_file():
            raise FileNotFoundError(
                "The native DIALux adapter is missing. Rebuild or reinstall DIALux IFC Bridge "
                "with its native helper."
            )
        if not self.dialux_install.is_dir() or not (self.dialux_install / "DIALux_x64.dll").is_file():
            raise FileNotFoundError(
                "A compatible DIALux evo installation was not found. The native project adapter "
                "uses the DIALux assemblies already installed on this computer."
            )
        if not Path(source_file).is_file():
            raise FileNotFoundError(f"The source CAD drawing does not exist: {source_file}")
        if drawing_scale_unit not in {"Meter", "Millimeter", "Centimeter", "Foot", "Inch"}:
            raise ValueError(f"Unsupported DIALux drawing scale unit: {drawing_scale_unit}")
        if cancel_event is not None and cancel_event.is_set():
            raise InterruptedError("Native DIALux drawing-scale measurement was cancelled.")

        probe_plan = {
            "project_name": "CAD scale probe",
            "site": {"location": "CAD scale probe", "latitude_degrees": None, "longitude_degrees": None},
            "workplane_m": 0.85,
            "building_contour": [[0, 0], [10, 0], [10, 10], [0, 10]],
            "storeys": [{
                "name": "Ground Floor",
                "elevation_m": 0,
                "height_m": 3,
                "rooms": [{
                    "name": "Scale probe room",
                    "contour": [[1, 1], [2, 1], [2, 2], [1, 2]],
                }],
            }],
        }
        with tempfile.TemporaryDirectory(prefix="dialux-cad-scale-") as directory:
            input_path = Path(directory) / "scale_probe.json"
            input_path.write_text(
                json.dumps(probe_plan, ensure_ascii=False, allow_nan=False),
                encoding="utf-8",
            )
            result = self._read_json_result(self._run_host(
                [
                    "probe-dwg-scale",
                    str(input_path),
                    str(Path(source_file).resolve()),
                    str(self.dialux_install),
                    drawing_scale_unit,
                ],
                cancel_event,
            ))
        try:
            scale_factor = float(result["drawing_scale_factor"])
        except (KeyError, TypeError, ValueError) as exc:
            raise RuntimeError("DIALux returned no usable CAD drawing scale.") from exc
        if not math.isfinite(scale_factor) or scale_factor <= 0:
            raise RuntimeError(f"DIALux returned an invalid CAD drawing scale: {scale_factor}.")
        logger.info("DIALux applies a CAD drawing scale factor of %.9g", scale_factor)
        return scale_factor

    def export(
        self,
        inspector: IfcModelInspector | None,
        room_records: list[dict[str, Any]],
        output_evo_path: str,
        *,
        source_file: str | None = None,
        source_format: str = "IFC",
        project_name: str | None = None,
        site_info: dict[str, Any] | None = None,
        drawing_scale_unit: str | None = None,
        drawing_scale_factor: float | None = None,
        building_contour_m: list[tuple[float, float]] | None = None,
        coordinate_transform: CoordinateTransform | None = None,
        geometry_origin_m: tuple[float, float, float] | None = None,
        workplane_m: float = 0.85,
        include_native_geometry: bool = True,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
        # GAP-CAD-16, GAP-CAD-17: Height/level model improvements
        default_room_height_m: float = 3.0,
        slab_thickness_m: float = 0.2,
        exterior_wall_thickness_m: float = 0.25,
        interior_wall_thickness_m: float = 0.15,
        per_room_heights: dict[str, float] | None = None,
    ) -> dict[str, Any]:
        if not self.host_path.is_file():
            raise FileNotFoundError(
                "The native DIALux adapter is missing. Rebuild or reinstall DIALux IFC Bridge "
                "with its native helper."
            )
        if not self.dialux_install.is_dir() or not (self.dialux_install / "DIALux_x64.dll").is_file():
            raise FileNotFoundError(
                "A compatible DIALux evo installation was not found. The native project adapter "
                "uses the DIALux assemblies already installed on this computer."
            )
        output_path = Path(output_evo_path).resolve()
        if output_path.suffix.lower() != ".evo":
            raise ValueError("The native DIALux project output must use the .evo extension.")
        if output_path.exists():
            raise FileExistsError(f"Refusing to overwrite an existing DIALux project: {output_path}")
        source_path = source_file or (inspector.file_path if inspector is not None else None)
        if not source_path:
            raise ValueError("A source file is required for the native project audit.")
        room_audit_path = output_path.with_name(output_path.stem + "_room_audit.json")
        if room_audit_path.exists():
            raise FileExistsError(
                f"Refusing to overwrite an existing native room audit: {room_audit_path}"
            )
        output_path.parent.mkdir(parents=True, exist_ok=True)
        if progress_callback:
            progress_callback(0.02, "Preparing native DIALux building and extracting IFC geometry...")
        plan = build_native_model_plan(
            inspector,
            room_records,
            coordinate_transform=coordinate_transform,
            geometry_origin_m=geometry_origin_m,
            workplane_m=workplane_m,
            include_native_geometry=include_native_geometry,
            project_name=project_name,
            site_info=site_info,
            building_contour_m=building_contour_m,
            progress_callback=progress_callback,
            cancel_event=cancel_event,
            default_room_height_m=default_room_height_m,
            slab_thickness_m=slab_thickness_m,
            exterior_wall_thickness_m=exterior_wall_thickness_m,
            interior_wall_thickness_m=interior_wall_thickness_m,
            per_room_heights=per_room_heights,
        )
        if drawing_scale_unit is not None:
            if not source_path or Path(source_path).suffix.casefold() not in {".dwg", ".dxf"}:
                raise ValueError("Embedding a DIALux CAD drawing requires a DWG or DXF source file.")
            if drawing_scale_unit not in {
                "Meter",
                "Millimeter",
                "Centimeter",
                "Foot",
                "Inch",
            }:
                raise ValueError(f"Unsupported DIALux drawing scale unit: {drawing_scale_unit}")
            plan["source_drawing"] = {
                "file_name": Path(source_path).name,
                "scale_unit": drawing_scale_unit,
            }
            if drawing_scale_factor is not None:
                if not math.isfinite(drawing_scale_factor) or drawing_scale_factor <= 0:
                    raise ValueError("The measured DIALux drawing scale factor must be positive and finite.")
                plan["source_drawing"]["scale_factor"] = drawing_scale_factor

        token = uuid.uuid4().hex
        staged_project = output_path.with_name(f".{output_path.stem}.{token}.evo")
        staged_audit = room_audit_path.with_name(f".{room_audit_path.stem}.{token}.json")
        project_committed = False
        audit_committed = False
        try:
            if cancel_event is not None and cancel_event.is_set():
                raise InterruptedError("Native DIALux project creation was cancelled.")

            with tempfile.TemporaryDirectory(prefix="dialux-ifc-native-") as directory:
                input_path = Path(directory) / "native_model.json"
                input_path.write_text(json.dumps(plan, ensure_ascii=False, allow_nan=False), encoding="utf-8")
                if drawing_scale_unit is None:
                    create_arguments = [
                        "create",
                        str(input_path),
                        str(staged_project),
                        str(self.dialux_install),
                    ]
                else:
                    create_arguments = [
                        "create-dwg",
                        str(input_path),
                        str(source_path),
                        str(staged_project),
                        str(self.dialux_install),
                        drawing_scale_unit,
                    ]
                create_text = self._run_host(create_arguments, cancel_event)
                create_readback = self._read_json_result(create_text)
                if progress_callback:
                    progress_callback(0.7, "Reload-verifying the saved DIALux project...")
                readback_text = self._run_host(
                    ["inspect", str(staged_project), str(self.dialux_install)],
                    cancel_event,
                )

            readback = self._read_json_result(readback_text)
            storeys = self._verify_readback(plan, readback, create_readback=create_readback)
            self._write_room_audit(
                staged_audit,
                inspector,
                output_path,
                plan,
                storeys,
                source_file=source_path,
                source_format=source_format,
            )

            if output_path.exists() or room_audit_path.exists():
                raise FileExistsError("The native project or room audit path was created by another process.")
            os.replace(staged_project, output_path)
            project_committed = True
            os.replace(staged_audit, room_audit_path)
            audit_committed = True

            room_count = sum(len(storey["rooms"]) for storey in storeys)
            logger.info(
                "Created native DIALux project %s with %d storeys and %d rooms",
                output_path,
                len(storeys),
                room_count,
            )
            if progress_callback:
                progress_callback(1.0, "Native DIALux project created and verified.")
            return {
                "project_path": str(output_path),
                "storey_count": len(storeys),
                "room_count": room_count,
                "storeys": storeys,
                "site": plan["site"],
                "readback": readback,
                "native_counts": readback.get("native_counts", {}),
                "native_geometry_warnings": plan["native_geometry_warnings"],
                "geometry_warnings": plan["geometry_warnings"],
                "room_audit_path": str(room_audit_path),
            }
        except Exception:
            if project_committed and output_path.exists():
                output_path.unlink()
            if audit_committed and room_audit_path.exists():
                room_audit_path.unlink()
            raise
        finally:
            for temporary_path in (staged_project, staged_audit):
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError:
                    logger.warning("Could not remove incomplete native export artifact %s", temporary_path)

    def export_room_records(
        self,
        source_file: str,
        source_format: str,
        project_name: str,
        room_records: list[dict[str, Any]],
        output_evo_path: str,
        *,
        workplane_m: float = 0.85,
        building_contour_m: list[tuple[float, float]] | None = None,
        drawing_scale_unit: str | None = None,
        drawing_scale_factor: float | None = None,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
        # GAP-CAD-16, GAP-CAD-17: Height/level model improvements
        default_room_height_m: float = 3.0,
        slab_thickness_m: float = 0.2,
        exterior_wall_thickness_m: float = 0.25,
        interior_wall_thickness_m: float = 0.15,
        per_room_heights: dict[str, float] | None = None,
    ) -> dict[str, Any]:
        """Create a verified native DIALux building from external room contours."""
        return self.export(
            None,
            room_records,
            output_evo_path,
            source_file=source_file,
            source_format=source_format,
            project_name=project_name,
            site_info={
                "location": f"{source_format} import location",
                "latitude_degrees": None,
                "longitude_degrees": None,
            },
            building_contour_m=building_contour_m,
            drawing_scale_unit=drawing_scale_unit,
            drawing_scale_factor=drawing_scale_factor,
            workplane_m=workplane_m,
            include_native_geometry=False,
            progress_callback=progress_callback,
            cancel_event=cancel_event,
            default_room_height_m=default_room_height_m,
            slab_thickness_m=slab_thickness_m,
            exterior_wall_thickness_m=exterior_wall_thickness_m,
            interior_wall_thickness_m=interior_wall_thickness_m,
            per_room_heights=per_room_heights,
        )

    @staticmethod
    def _write_room_audit(
        audit_path: Path,
        inspector: IfcModelInspector | None,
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
                rooms.append(
                    {
                        "ifc_global_id": room["ifc_global_id"],
                        "source_name": room["source_name"],
                        "source_ifc_storey": room["source_ifc_storey"],
                        "native_storey": storey["name"],
                        "native_name": room["name"],
                        "source_floor_z_m": room["floor_z_m"],
                        "height_m": room["height_m"],
                        "geometry_diagnostics": room["geometry_diagnostics"],
                        "native_contour_xy_m": room["contour"],
                    }
                )
        audit = {
            "format": (
                "DIALux IFC Bridge native room audit"
                if inspector is not None
                else "DIALux Bridge native room audit"
            ),
            "format_version": 1,
            "source_file": source_file or (
                inspector.file_path if inspector is not None else ""
            ),
            "source_format": source_format,
            "source_schema": inspector.schema if inspector is not None else None,
            "native_project": str(project_path),
            "coordinate_transform": plan["coordinate_transform"],
            "verified_storeys": verified_storeys,
            "native_geometry_counts": {
                "room_count": sum(len(storey.get("rooms", [])) for storey in verified_storeys),
                "ifc_mesh_element_count": len(plan.get("native_elements", [])),
                "ifc_mesh_triangle_count": sum(
                    len(element["triangles"]) for element in plan.get("native_elements", [])
                ),
                "ifc_mesh_global_ids": [element["ifc_global_id"] for element in plan.get("native_elements", [])],
                "native_meshes": [
                    {
                        "ifc_global_id": element["ifc_global_id"],
                        "ifc_type": element["ifc_type"],
                        "native_name": element["name"],
                        "native_storey": element["storey"],
                        "storey_assignment_basis": element["storey_assignment_basis"],
                        "triangle_count": len(element["triangles"]),
                        "material_triangle_counts": element["material_triangle_counts"],
                    }
                    for element in plan.get("native_elements", [])
                ],
                "boundary_element_count": sum(
                    len(storey.get("storey_elements", [])) for storey in verified_storeys
                ),
                "boundary_contour_count": sum(
                    int(element.get("contour_count", 0))
                    for storey in verified_storeys
                    for element in storey.get("storey_elements", [])
                ),
                "boundary_associated_space_count": sum(
                    int(element.get("associated_space_count", 0))
                    for storey in verified_storeys
                    for element in storey.get("storey_elements", [])
                ),
            },
            "geometry_warnings": plan["geometry_warnings"],
            "native_geometry_warnings": plan.get("native_geometry_warnings", []),
            "rooms": rooms,
        }
        temporary_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=audit_path.parent,
                prefix=audit_path.name + ".",
                suffix=".tmp",
                delete=False,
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

    @staticmethod
    def open_project(project_path: str) -> None:
        executable = find_dialux_executable()
        if not executable:
            raise FileNotFoundError("DIALux evo is not installed or its executable could not be located.")
        if not Path(project_path).is_file():
            raise FileNotFoundError(f"The native DIALux project does not exist: {project_path}")
        subprocess.Popen([executable, str(Path(project_path).resolve())], shell=False)

    @staticmethod
    def _find_native_host() -> Path:
        roots = [Path(sys.executable).resolve().parent]
        if getattr(sys, "frozen", False):
            roots.append(Path(getattr(sys, "_MEIPASS", roots[0])))
        project_root = Path(__file__).resolve().parents[1]
        roots.extend(
            [
                project_root,
                project_root / "build" / "nativehost",
                project_root / "dist" / "DialuxIFCBridge",
                project_root / "native" / "bin" / "Release" / "net8.0-windows",
                project_root / "native" / "bin" / "Release" / "net8.0-windows" / "win-x64",
            ]
        )
        candidates: list[Path] = []
        for root in roots:
            candidate = root / "native" / NATIVE_HOST_NAME
            if candidate.is_file():
                candidates.append(candidate)
            candidate = root / NATIVE_HOST_NAME
            if candidate.is_file():
                candidates.append(candidate)
        for candidate in candidates:
            if DialuxNativeProjectExporter._is_self_contained_native_host(candidate):
                return candidate
        if candidates:
            raise RuntimeError(
                "The installed native DIALux adapter requires a separate .NET runtime. "
                "Rebuild it with the self-contained Windows publish settings."
            )
        return roots[0] / "native" / NATIVE_HOST_NAME

    @staticmethod
    def _is_self_contained_native_host(host_path: Path) -> bool:
        runtime_config = host_path.with_name("DialuxIfcNativeHost.runtimeconfig.json")
        try:
            runtime_options = json.loads(runtime_config.read_text(encoding="utf-8"))["runtimeOptions"]
        except (OSError, KeyError, json.JSONDecodeError):
            return False
        return bool(runtime_options.get("includedFrameworks")) and all(
            (host_path.parent / name).is_file()
            for name in ("coreclr.dll", "hostfxr.dll", "hostpolicy.dll")
        )

    def _run_host(self, arguments: list[str], cancel_event: threading.Event | None) -> str:
        command = [str(self.host_path), *arguments]
        log_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(mode="w+", encoding="utf-8", delete=False) as log:
                log_path = log.name
                creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                process = subprocess.Popen(
                    command,
                    cwd=str(self.dialux_install),
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    text=True,
                    creationflags=creation_flags,
                )
                deadline = time.monotonic() + 900
                while process.poll() is None:
                    if cancel_event is not None and cancel_event.is_set():
                        process.terminate()
                        try:
                            process.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            process.kill()
                            process.wait()
                        raise InterruptedError("Native DIALux project creation was cancelled.")
                    if time.monotonic() >= deadline:
                        process.kill()
                        process.wait()
                        raise TimeoutError("The native DIALux adapter timed out after 15 minutes.")
                    time.sleep(0.1)
                log.flush()
                log.seek(0)
                output = log.read()
            if process.returncode:
                detail = output.strip() or f"Native DIALux adapter exited with code {process.returncode}."
                raise RuntimeError(f"Native DIALux project operation failed: {detail}")
            return output
        finally:
            if log_path:
                try:
                    os.unlink(log_path)
                except OSError:
                    logger.warning("Could not remove native adapter log %s", log_path, exc_info=True)

    @staticmethod
    def _read_json_result(output: str) -> dict[str, Any]:
        for line in reversed(output.splitlines()):
            try:
                result = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(result, dict):
                return result
        raise RuntimeError("The native DIALux adapter returned no project readback.")

    @staticmethod
    def _verify_readback(
        plan: dict[str, Any],
        readback: dict[str, Any],
        *,
        create_readback: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        if not isinstance(readback.get("location"), str) or not readback["location"].strip():
            raise RuntimeError("The saved DIALux project has no site location for Construction mode.")
        expected_site = plan["site"]
        if readback.get("location") != expected_site["location"]:
            raise RuntimeError("The saved DIALux project did not preserve the IFC site location label.")
        for field in ("latitude_degrees", "longitude_degrees"):
            expected_value = expected_site[field]
            if expected_value is not None and abs(float(readback[field]) - expected_value) > 1e-7:
                raise RuntimeError(f"The saved DIALux project did not preserve the IFC site {field}.")
        expected = {storey["name"]: storey for storey in plan["storeys"]}
        actual = [
            storey
            for building in readback.get("buildings", [])
            for storey in building.get("storeys", [])
        ]
        if len(actual) != len(expected):
            raise RuntimeError(
                f"The saved DIALux project contains {len(actual)} storeys; "
                f"{len(expected)} were requested."
            )
        by_name = {storey.get("name"): storey for storey in actual}
        for name, storey in expected.items():
            saved = by_name.get(name)
            if saved is None:
                raise RuntimeError(f"The saved DIALux project is missing storey '{name}'.")
            if abs(float(saved["elevation_m"]) - storey["elevation_m"]) > 0.005:
                raise RuntimeError(
                    f"Storey '{name}' reloaded at {saved['elevation_m']:.4f} m instead of "
                    f"{storey['elevation_m']:.4f} m."
                )
            if "height_m" not in saved or abs(float(saved["height_m"]) - storey["height_m"]) > 0.005:
                raise RuntimeError(
                    f"Storey '{name}' reloaded at height "
                    f"{saved.get('height_m', 'unknown')} m instead of {storey['height_m']:.4f} m."
                )
            actual_room_count = len(saved.get("rooms", []))
            expected_room_count = len(storey["rooms"])
            if actual_room_count != expected_room_count:
                raise RuntimeError(
                    f"Storey '{name}' reloaded with {actual_room_count} rooms; "
                    f"{expected_room_count} were requested."
                )
            if "storey_elements" in saved:
                boundary_contours = sum(
                    int(element.get("contour_count", 0))
                    for element in saved["storey_elements"]
                )
                boundary_spaces = sum(
                    int(element.get("associated_space_count", 0))
                    for element in saved["storey_elements"]
                )
                if boundary_contours < expected_room_count or boundary_spaces != expected_room_count:
                    raise RuntimeError(
                        f"Storey '{name}' reloaded {boundary_contours} native room-boundary contours "
                        f"associated with {boundary_spaces} spaces; expected at least "
                        f"{expected_room_count} contours and exactly {expected_room_count} spaces."
                    )
            expected_meshes = [
                element for element in plan.get("native_elements", [])
                if element["storey"] == name
            ]
            expected_mesh_count = len(expected_meshes)
            expected_mesh_names = [str(element.get("name") or "") for element in expected_meshes]
            if any(not mesh_name for mesh_name in expected_mesh_names):
                raise RuntimeError(f"Storey '{name}' contains a native IFC mesh without a stable identity name.")
            if len(set(expected_mesh_names)) != len(expected_mesh_names):
                raise RuntimeError(f"Storey '{name}' contains duplicate native IFC mesh identity names.")
            actual_meshes = [
                element for element in saved.get("contained_elements", [])
                if element.get("is_generic_geometry") is True
            ]
            actual_mesh_count = len(actual_meshes)
            if actual_mesh_count != expected_mesh_count:
                raise RuntimeError(
                    f"Storey '{name}' reloaded {actual_mesh_count} native IFC mesh elements; "
                    f"{expected_mesh_count} were requested. Create-time readback reports "
                    f"{(create_readback or {}).get('native_counts', {}).get('generic_geometry_element_count', 'unknown')} "
                    "generic geometry elements."
                )
            expected_drawing = plan.get("source_drawing")
            if expected_drawing:
                actual_drawings = saved.get("drawings", [])
                if not actual_drawings:
                    raise RuntimeError(
                        f"Storey '{name}' did not retain the imported CAD drawing after save/reload."
                    )
                expected_file = str(expected_drawing["file_name"]).casefold()
                drawing_files = {
                    str(drawing.get("file_name") or "").casefold()
                    for drawing in actual_drawings
                }
                if expected_file not in drawing_files:
                    raise RuntimeError(
                        f"Storey '{name}' reloaded without the original CAD drawing "
                        f"'{expected_drawing['file_name']}'."
                    )
                expected_scale = expected_drawing.get("scale_factor")
                if expected_scale is not None:
                    actual_scales = [
                        float(drawing["scale_factor"])
                        for drawing in actual_drawings
                        if str(drawing.get("file_name") or "").casefold() == expected_file
                        and drawing.get("scale_factor") is not None
                    ]
                    if not any(abs(scale - float(expected_scale)) <= 1e-9 for scale in actual_scales):
                        raise RuntimeError(
                            f"Storey '{name}' reloaded the CAD drawing at a different scale than "
                            "the one used to generate room and shell geometry."
                        )
                if not any(drawing.get("saved_in_project") is True for drawing in actual_drawings):
                    raise RuntimeError(
                        f"Storey '{name}' did not embed the original CAD drawing in the DIALux project."
                    )
            actual_mesh_names = {
                str(element.get("name") or "") for element in actual_meshes
            }
            missing_mesh_names = set(expected_mesh_names) - actual_mesh_names
            if missing_mesh_names:
                raise RuntimeError(
                    f"Storey '{name}' is missing {len(missing_mesh_names)} native IFC mesh object(s) "
                    "after save/reload; first missing identity: "
                    f"'{sorted(missing_mesh_names)[0]}'."
                )
            actual_mesh_by_name = {
                str(element.get("name") or ""): element for element in actual_meshes
            }
            for expected_mesh in expected_meshes:
                mesh_name = str(expected_mesh["name"])
                saved_mesh = actual_mesh_by_name[mesh_name]
                expected_triangle_count = int(expected_mesh["triangle_count"])
                actual_triangle_count = int(saved_mesh.get("triangle_count", -1))
                if actual_triangle_count != expected_triangle_count:
                    raise RuntimeError(
                        f"Native IFC mesh '{mesh_name}' reloaded with {actual_triangle_count} triangles; "
                        f"{expected_triangle_count} were requested."
                    )
                expected_bounds = expected_mesh["bounds_m"]
                actual_bounds = saved_mesh.get("world_bounds_m")
                if not isinstance(actual_bounds, dict):
                    raise RuntimeError(
                        f"Native IFC mesh '{mesh_name}' has no usable world-space bounds after save/reload."
                    )
                for bound in ("min", "max"):
                    expected_point = expected_bounds[bound]
                    actual_point = actual_bounds.get(bound)
                    if (
                        not isinstance(actual_point, list)
                        or len(actual_point) != 3
                        or any(
                            abs(float(actual_point[axis]) - float(expected_point[axis])) > 0.005
                            for axis in range(3)
                        )
                    ):
                        raise RuntimeError(
                            f"Native IFC mesh '{mesh_name}' reloaded with incorrect world-space "
                            f"{bound} bounds."
                        )
                expected_material_counts = expected_mesh.get("material_triangle_counts", {})
                if expected_material_counts:
                    actual_materials = saved_mesh.get("materials")
                    if not isinstance(actual_materials, list):
                        raise RuntimeError(
                            f"Native IFC mesh '{mesh_name}' has no material readback after save/reload."
                        )
                    actual_material_counts = {
                        str(material.get("name") or ""): int(material.get("triangle_count", -1))
                        for material in actual_materials
                    }
                    for material_name, expected_count in expected_material_counts.items():
                        actual_count = actual_material_counts.get(material_name)
                        if actual_count != expected_count:
                            raise RuntimeError(
                                f"Native IFC mesh '{mesh_name}' reloaded {actual_count} triangles with "
                                f"material '{material_name}'; {expected_count} were requested."
                            )
                    actual_material_by_name = {
                        str(material.get("name") or ""): material for material in actual_materials
                    }
                    for expected_material in expected_mesh["materials"]:
                        saved_material = actual_material_by_name.get(expected_material["name"])
                        actual_transparency = (
                            saved_material.get("transparency") if saved_material else None
                        )
                        if (
                            not isinstance(actual_transparency, (float, int))
                            or abs(float(actual_transparency) - float(expected_material["transparency"])) > 0.01
                        ):
                            raise RuntimeError(
                                f"Native IFC mesh '{mesh_name}' did not preserve transparency for "
                                f"material '{expected_material['name']}'."
                            )
            room_elevations = saved.get("room_floor_elevations_m")
            if room_elevations is not None and any(
                abs(float(room_elevation) - storey["elevation_m"]) > 0.005
                for room_elevation in room_elevations
            ):
                raise RuntimeError(
                    f"Rooms on storey '{name}' did not reload at the storey elevation; "
                    "the native room geometry may not align with the exported OBJ."
                )
            saved["source_elevation_m"] = storey["source_elevation_m"]
            saved["elevation_basis"] = storey["elevation_basis"]
            saved["height_basis"] = storey["height_basis"]
        if plan.get("building_contour"):
            floor_count = int(readback.get("native_counts", {}).get("floor_slab_count", 0))
            if floor_count < 1:
                raise RuntimeError(
                    "The saved CAD project has no native floor slab for its detected building outline."
                )
        return actual
