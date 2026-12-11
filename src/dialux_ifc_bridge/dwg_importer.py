"""Convert DWG/DXF floor plans into reviewed DIALux room and contour files."""

from __future__ import annotations

import copy
import math
import os
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Callable, Iterator, Optional

import ezdxf
from ezdxf import bbox
from ezdxf.disassemble import recursive_decompose
from ezdxf.path import make_path
from shapely import concave_hull, set_precision
from shapely.affinity import translate as translate_geometry
from shapely.geometry import LineString, Polygon
from shapely.ops import polygonize, unary_union

from .native_exporter import DialuxNativeProjectExporter
from .stf_exporter import DialuxStfExporter
from .cad_layer_profile import CADLayerProfile, load_layer_profile
from .cad.detection_improvements import (
    ImprovedDetector,
    DetectionConfig,
    WallPairer,
    GapCloser,
    HatchBoundaryExtractor,
    RoomLabelExtractor,
)
from .utils import logger, sanitize_filename

ProgressCallback = Callable[[float, str], None]
DWG_UNIT_TO_METERS = {
    "metres": 1.0,
    "millimetres": 0.001,
    "centimetres": 0.01,
    "feet": 0.3048,
    "inches": 0.0254,
}
DIALUX_SCALE_UNIT = {
    "metres": "Meter",
    "millimetres": "Millimeter",
    "centimetres": "Centimeter",
    "feet": "Foot",
    "inches": "Inch",
}
DXF_UNIT_CODE_TO_NAME = {
    1: "inches",
    2: "feet",
    4: "millimetres",
    5: "centimetres",
    6: "metres",
}
CAD_GEOMETRY_GRID_M = 0.001
MINIMUM_ROOM_WIDTH_M = 0.5
GEOMETRY_TYPES = {
    "LINE",
    "ARC",
    "CIRCLE",
    "ELLIPSE",
    "HATCH",
    "LWPOLYLINE",
    "POLYLINE",
    "SPLINE",
}


class DwgRoomImporter:
    """Create a native one-storey DIALux project and review files."""

    def __init__(
        self,
        *,
        source_unit: str = "metres",
        room_height_m: float = 3.0,
        workplane_m: float = 0.85,
        minimum_room_area_m2: float = 0.5,
        layer_profile: Optional[CADLayerProfile] = None,
        layer_profile_name: str = "default",
        override_unit: Optional[str] = None,  # GAP-CAD-02: explicit unit override
    ) -> None:
        if source_unit not in DWG_UNIT_TO_METERS:
            raise ValueError(f"Unsupported DWG source unit: {source_unit}")
        if not math.isfinite(workplane_m) or workplane_m <= 0:
            raise ValueError("Workplane height must be a positive finite number.")
        if not math.isfinite(room_height_m) or room_height_m <= workplane_m:
            raise ValueError("Room height must be greater than the workplane height.")
        if not math.isfinite(minimum_room_area_m2) or minimum_room_area_m2 <= 0:
            raise ValueError("Minimum room area must be a positive finite number.")
        if override_unit is not None and override_unit not in DWG_UNIT_TO_METERS:
            raise ValueError(f"Unsupported override unit: {override_unit}")

        self.source_unit = source_unit
        self.override_unit = override_unit
        self.scale_to_meters = DWG_UNIT_TO_METERS[source_unit]
        self.geometry_scale_to_meters = self.scale_to_meters
        self.room_height_m = room_height_m
        self.workplane_m = workplane_m
        self.minimum_room_area_m2 = minimum_room_area_m2

        # Layer profile for architectural layer detection
        if layer_profile is not None:
            self.layer_profile = layer_profile
        else:
            self.layer_profile = load_layer_profile(layer_profile_name)

    def export(
        self,
        source_path: str,
        output_dir: str,
        *,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
        use_improved_detector: bool = False,
    ) -> dict[str, Any]:
        source = os.path.abspath(source_path)
        if not os.path.isfile(source):
            raise FileNotFoundError(f"The selected CAD file does not exist: {source}")
        extension = os.path.splitext(source)[1].casefold()
        if extension not in {".dwg", ".dxf"}:
            raise ValueError("Choose a .dwg or .dxf floor-plan file.")
        if cancel_event is not None and cancel_event.is_set():
            raise InterruptedError("DWG room generation was cancelled.")

        os.makedirs(output_dir, exist_ok=True)
        base_name = sanitize_filename(Path(source).stem) or "Building"
        stage_dir = tempfile.mkdtemp(prefix=f".{base_name}_", dir=os.path.abspath(output_dir))
        try:
            if extension == ".dwg":
                dxf_path = self._convert_dwg(source, stage_dir, cancel_event)
            else:
                dxf_path = source

            native_exporter = DialuxNativeProjectExporter()

            # GAP-CAD-02: Read $INSUNITS from DXF header and apply override
            self._report(progress_callback, 0.15, "Reading DXF header units...")
            declared_unit = self._read_dxf_units(dxf_path)
            if self.override_unit:
                effective_unit = self.override_unit
                self.scale_to_meters = DWG_UNIT_TO_METERS[self.override_unit]
                logger.info(f"Unit override applied: {self.override_unit} (header declared: {declared_unit})")
            else:
                effective_unit = declared_unit if declared_unit in DWG_UNIT_TO_METERS else self.source_unit
                self.scale_to_meters = DWG_UNIT_TO_METERS[effective_unit]
                if declared_unit != self.source_unit:
                    logger.warning(f"DXF header declares {declared_unit}, but source_unit is {self.source_unit}. Using header: {effective_unit}")

            self.geometry_scale_to_meters = self.scale_to_meters

            self._report(progress_callback, 0.18, "Measuring the CAD scale used by DIALux...")
            self.geometry_scale_to_meters = native_exporter.probe_drawing_scale(
                source,
                DIALUX_SCALE_UNIT[effective_unit],
                cancel_event=cancel_event,
            )
            self._report(progress_callback, 0.2, "Reading CAD layers and floor-plan geometry...")
            rooms, boundary, drawing_info = self._extract_rooms(
                dxf_path,
                progress_callback=progress_callback,
                cancel_event=cancel_event,
                use_improved_detector=use_improved_detector,
            )
            if extension == ".dwg":
                Path(dxf_path).unlink(missing_ok=True)
                Path(stage_dir, "convert.scr").unlink(missing_ok=True)
            if not rooms:
                raise ValueError(
                    f"No room-sized closed regions were detected at DIALux's measured drawing scale "
                    f"({self.geometry_scale_to_meters:g}). Check that the selected minimum room area "
                    "is appropriate and that architectural room boundaries form closed loops."
                )
            DialuxStfExporter._validate_no_overlapping_room_footprints(rooms)
            if len(boundary) != 1:
                raise ValueError(
                    "The detected plan has multiple disconnected exterior contours; "
                    "the native DIALux workflow currently supports one building outline."
                )
            preview_rooms = copy.deepcopy(rooms)
            building_contour_m = [
                (float(x), float(y))
                for x, y in list(boundary[0].exterior.coords)[:-1]
            ]

            evo_name = f"{base_name}.evo"
            source_format = "DWG" if extension == ".dwg" else "DXF"
            native_result = native_exporter.export_room_records(
                source,
                source_format,
                base_name,
                rooms,
                os.path.join(stage_dir, evo_name),
                workplane_m=self.workplane_m,
                building_contour_m=building_contour_m,
                drawing_scale_unit=DIALUX_SCALE_UNIT[self.source_unit],
                drawing_scale_factor=self.geometry_scale_to_meters,
                progress_callback=lambda fraction, description: self._report(
                    progress_callback, 0.65 + fraction * 0.2, description
                ),
                cancel_event=cancel_event,
                default_room_height_m=self.room_height_m,
                # slab_thickness_m, exterior_wall_thickness_m, interior_wall_thickness_m
                # could be added as constructor parameters in the future
            )

            stf_name = f"{base_name}_rooms.stf"
            metadata_name = f"{base_name}_rooms.json"
            preview_name = f"{base_name}_rooms_preview.dxf"
            writer = DialuxStfExporter(
                None,
                project_name=base_name,
                source_file=source,
                source_format=source_format,
                source_unit=self.source_unit,
                source_unit_to_meters=self.geometry_scale_to_meters,
            )
            stf_result = writer.export_room_records(
                os.path.join(stage_dir, stf_name),
                rooms,
                metadata_path=os.path.join(stage_dir, metadata_name),
                progress_callback=lambda fraction, description: self._report(
                    progress_callback, 0.75 + fraction * 0.15, description
                ),
                cancel_event=cancel_event,
            )
            preview_path = os.path.join(stage_dir, preview_name)
            self._write_preview_dxf(preview_path, preview_rooms, boundary)
            if cancel_event is not None and cancel_event.is_set():
                raise InterruptedError("DWG room generation was cancelled.")

            final_dir = self._allocate_output_dir(os.path.abspath(output_dir), base_name)
            os.replace(stage_dir, final_dir)
            stage_dir = ""
            self._report(progress_callback, 1.0, "DWG rooms and building-contour preview created.")
            logger.info("Generated %d DIALux rooms from %s", len(rooms), source)
            return {
                "source_file": source,
                "output_dir": final_dir,
                "project_path": os.path.join(final_dir, evo_name),
                "room_audit_path": os.path.join(
                    final_dir, Path(native_result["room_audit_path"]).name
                ),
                "stf_path": os.path.join(final_dir, stf_name),
                "preview_dxf_path": os.path.join(final_dir, preview_name),
                "metadata_path": os.path.join(final_dir, metadata_name),
                "room_count": len(rooms),
                "building_contour_count": len(boundary),
                "source_unit": self.source_unit,
                "drawing_scale_to_meters": self.geometry_scale_to_meters,
                "room_height_m": self.room_height_m,
                "drawing_info": drawing_info,
                "layer_profile": {
                    "name": getattr(self.layer_profile, "_name", "default"),
                    "version": self.layer_profile.version,
                    "wall_layers": self.layer_profile.wall_layers.patterns,
                    "door_layers": self.layer_profile.door_layers.patterns,
                    "window_layers": self.layer_profile.window_layers.patterns,
                    "label_layers": self.layer_profile.label_layers.patterns,
                },
                "manual_actions": [
                    "Open the generated EVO directly; the original CAD drawing, detected rooms, and contour shell are already included.",
                    "Review the companion preview DXF and room audit because room detection and the exterior contour are estimates; detailed doors, windows, and interior walls are not reconstructed.",
                ],
            }
        finally:
            if stage_dir and os.path.isdir(stage_dir):
                shutil.rmtree(stage_dir)

    @staticmethod
    def _allocate_output_dir(output_dir: str, base_name: str) -> str:
        candidate = os.path.join(output_dir, f"{base_name}_DIALux")
        suffix = 2
        while os.path.exists(candidate):
            candidate = os.path.join(output_dir, f"{base_name}_DIALux_{suffix}")
            suffix += 1
        return candidate

    @staticmethod
    def _find_accoreconsole() -> str | None:
        configured = os.environ.get("AUTOCAD_CORE_CONSOLE")
        candidates: list[Path] = []
        if configured:
            candidates.append(Path(configured))
        for root_name in ("ProgramFiles", "ProgramFiles(x86)"):
            root = os.environ.get(root_name)
            if root:
                candidates.extend(sorted((Path(root) / "Autodesk").glob("AutoCAD */accoreconsole.exe"), reverse=True))
        for candidate in candidates:
            if candidate.is_file():
                return str(candidate)
        return shutil.which("accoreconsole.exe")

    def _convert_dwg(
        self,
        source_path: str,
        work_dir: str,
        cancel_event: threading.Event | None,
    ) -> str:
        executable = self._find_accoreconsole()
        if executable is None:
            raise RuntimeError(
                "DWG conversion requires AutoCAD Core Console. Install AutoCAD or set "
                "AUTOCAD_CORE_CONSOLE to accoreconsole.exe, or save the drawing as DXF and retry."
            )
        output_path = os.path.join(work_dir, "source.dxf")
        script_path = os.path.join(work_dir, "convert.scr")
        script = "\n".join(
            (
                "_.FILEDIA",
                "0",
                "_.CMDECHO",
                "0",
                "_.SAVEAS",
                "DXF",
                "16",
                f'"{output_path}"',
                "",
            )
        )
        with open(script_path, "w", encoding="ascii", newline="\n") as script_file:
            script_file.write(script)

        process = subprocess.Popen(
            [executable, "/i", source_path, "/s", script_path],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        started = time.monotonic()
        output = b""
        try:
            while True:
                if cancel_event is not None and cancel_event.is_set():
                    if process.poll() is None:
                        process.terminate()
                    process.wait(timeout=10)
                    raise InterruptedError("DWG conversion was cancelled.")
                try:
                    output, _ = process.communicate(timeout=0.5)
                    break
                except subprocess.TimeoutExpired:
                    if time.monotonic() - started > 300:
                        if process.poll() is None:
                            process.terminate()
                        process.wait(timeout=10)
                        raise TimeoutError("AutoCAD did not finish converting the DWG within five minutes.")
        except Exception:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)
            raise

        if process.returncode != 0 or not os.path.isfile(output_path):
            details = self._decode_console_output(output)[-1200:].strip()
            raise RuntimeError(
                "AutoCAD Core Console could not convert this DWG to DXF."
                + (f"\n\nAutoCAD details:\n{details}" if details else "")
            )
        return output_path

    @staticmethod
    def _decode_console_output(data: bytes) -> str:
        if data.count(b"\x00") > len(data) // 4:
            return data.decode("utf-16-le", errors="replace")
        return data.decode("utf-8", errors="replace")

    def _extract_rooms(
        self,
        dxf_path: str,
        *,
        progress_callback: ProgressCallback | None,
        cancel_event: threading.Event | None,
        use_improved_detector: bool = False,
    ) -> tuple[list[dict[str, Any]], list[Polygon], dict[str, Any]]:
        # Use improved detector if enabled
        if use_improved_detector:
            return self._extract_rooms_improved(dxf_path, progress_callback, cancel_event)

        # Original implementation (fallback)
        try:
            document = ezdxf.readfile(dxf_path)
        except (OSError, ezdxf.DXFError) as exc:
            raise ValueError(f"Could not read the CAD drawing: {exc}") from exc

        drawing_origin_x, drawing_origin_y = self._drawing_origin_xy(document)
        drawing_offset_x_m = -drawing_origin_x * self.geometry_scale_to_meters
        drawing_offset_y_m = -drawing_origin_y * self.geometry_scale_to_meters
        entities = self._iter_plan_entities(document)
        line_segments: list[LineString] = []
        wall_segments: list[LineString] = []
        processed = 0
        for entity in entities:
            processed += 1
            if processed % 500 == 0:
                if cancel_event is not None and cancel_event.is_set():
                    raise InterruptedError("DWG room generation was cancelled.")
                self._report(
                    progress_callback,
                    min(0.65, 0.2 + processed / max(processed + 10_000, 1) * 0.45),
                    f"Analyzing CAD geometry ({processed:,} entities)...",
                )
            if entity.dxftype() not in GEOMETRY_TYPES:
                continue
            try:
                path = make_path(entity)
                points = [
                    (
                        float(vertex.x) * self.geometry_scale_to_meters,
                        float(vertex.y) * self.geometry_scale_to_meters,
                    )
                    for vertex in path.flattening(
                        max(0.01 / self.geometry_scale_to_meters, 1e-5),
                        segments=12,
                    )
                ]
            except (ArithmeticError, AttributeError, TypeError, ValueError, ezdxf.DXFError):
                continue
            if len(points) < 2:
                continue
            path_line = LineString(points)
            if path_line.length < 0.3:
                continue
            is_wall_layer = self._is_architectural_wall_layer(entity.dxf.layer.casefold())
            for start, end in zip(points, points[1:]):
                segment = LineString((start, end))
                if segment.length >= 0.15:
                    line_segments.append(segment)
                    if is_wall_layer:
                        wall_segments.append(segment)
            if path_line.is_ring and path_line.is_simple and path_line.length > 1.0:
                closing_segment = LineString((points[-1], points[0]))
                line_segments.append(closing_segment)
                if is_wall_layer:
                    wall_segments.append(closing_segment)

        if not line_segments:
            raise ValueError("The drawing contains no usable 2D plan linework.")
        snapped_segments = [
            set_precision(segment, grid_size=CAD_GEOMETRY_GRID_M)
            for segment in line_segments
        ]
        noded_lines = unary_union(snapped_segments)
        polygons = list(polygonize(noded_lines))
        candidates = [
            polygon
            for polygon in polygons
            if self._is_room_candidate(polygon)
        ]
        if not candidates:
            return [], [], {
                "dxf_version": document.dxfversion,
                "declared_insunits": int(document.header.get("$INSUNITS", 0) or 0),
                "entity_count": processed,
                "polygon_count": len(polygons),
            }

        candidates.sort(key=lambda polygon: (polygon.centroid.y, polygon.centroid.x, polygon.area))
        if wall_segments:
            outline_source = "architectural wall linework"
            outline_geometry = unary_union(
                [
                    set_precision(segment, grid_size=CAD_GEOMETRY_GRID_M)
                    for segment in wall_segments
                ]
            )
        else:
            outline_source = "selected architectural plan linework"
            outline_geometry = unary_union(
                [
                    set_precision(segment, grid_size=CAD_GEOMETRY_GRID_M)
                    for segment in line_segments
                ]
            )
        boundary_shape = concave_hull(outline_geometry, ratio=0.1, allow_holes=False)
        boundary_polygons = (
            list(boundary_shape.geoms)
            if boundary_shape.geom_type == "MultiPolygon"
            else [boundary_shape]
        )
        boundary_polygons = [polygon for polygon in boundary_polygons if polygon.geom_type == "Polygon"]
        boundary_polygons = [
            translate_geometry(
                polygon,
                xoff=drawing_offset_x_m,
                yoff=drawing_offset_y_m,
            )
            for polygon in boundary_polygons
        ]

        rooms: list[dict[str, Any]] = []
        for index, polygon in enumerate(candidates, start=1):
            contour = [
                (x + drawing_offset_x_m, y + drawing_offset_y_m)
                for x, y in self._room_contour(polygon)
            ]
            if len(contour) < 3:
                continue
            rooms.append(
                {
                    "ifc_global_id": f"DWG-{index:06d}",
                    "name": f"Room {index:03d}",
                    "source_storey": "Ground Floor",
                    "source_storey_elevation_m": 0.0,
                    "floor_z_m": 0.0,
                    "height_m": self.room_height_m,
                    "contour_m": contour,
                    "ifc_properties": {
                        "source_format": "DWG/DXF",
                        "candidate_area_m2": round(polygon.area, 4),
                    },
                    "source_offset_xy_m": [0.0, 0.0],
                }
            )
        declared_insunits = int(document.header.get("$INSUNITS", 0) or 0)
        declared_unit = DXF_UNIT_CODE_TO_NAME.get(declared_insunits)
        effective_unit = self.override_unit if self.override_unit else (declared_unit if declared_unit in DWG_UNIT_TO_METERS else self.source_unit)
        return rooms, boundary_polygons, {
            "dxf_version": document.dxfversion,
            "declared_insunits": declared_insunits,
            "declared_unit": declared_unit,
            "effective_unit": effective_unit,
            "unit_override_applied": self.override_unit is not None,
            "override_unit": self.override_unit,
            "selected_unit_matches_header": declared_unit == self.source_unit,
            "drawing_scale_to_meters": self.geometry_scale_to_meters,
            "drawing_source_origin": [drawing_origin_x, drawing_origin_y],
            "drawing_coordinate_offset_m": [
                -drawing_origin_x * self.geometry_scale_to_meters,
                -drawing_origin_y * self.geometry_scale_to_meters,
            ],
            "drawing_alignment_basis": "DIALux CAD drawing lower-left origin",
            "entity_count": processed,
            "polygon_count": len(polygons),
            "room_candidate_count": len(rooms),
            "geometry_snap_grid_m": CAD_GEOMETRY_GRID_M,
            "minimum_room_width_m": MINIMUM_ROOM_WIDTH_M,
            "building_contour_method": f"concave hull of {outline_source}",
            "building_contour_area_m2": sum(polygon.area for polygon in boundary_polygons),
            "candidate_area_range_m2": [
                min((polygon.area for polygon in candidates), default=0.0),
                max((polygon.area for polygon in candidates), default=0.0),
            ],
        }

    def _extract_rooms_improved(
        self,
        dxf_path: str,
        progress_callback: ProgressCallback | None,
        cancel_event: threading.Event | None,
    ) -> tuple[list[dict[str, Any]], list[Polygon], dict[str, Any]]:
        """Extract rooms using improved detector with wall pairing, gap closing, etc."""
        try:
            document = ezdxf.readfile(dxf_path)
        except (OSError, ezdxf.DXFError) as exc:
            raise ValueError(f"Could not read the CAD drawing: {exc}") from exc

        drawing_origin_x, drawing_origin_y = self._drawing_origin_xy(document)
        drawing_offset_x_m = -drawing_origin_x * self.geometry_scale_to_meters
        drawing_offset_y_m = -drawing_origin_y * self.geometry_scale_to_meters

        # Create detection config from instance settings
        config = DetectionConfig(
            gap_close_enabled=True,
            gap_close_tolerance_m=0.05,
            wall_pair_enabled=True,
            wall_pair_tolerance_m=0.3,
            use_hatch_boundaries=False,
            extract_room_labels=False,
            snap_grid_m=CAD_GEOMETRY_GRID_M,
            min_room_area_m2=self.minimum_room_area_m2,
            min_room_width_m=MINIMUM_ROOM_WIDTH_M,
        )

        detector = ImprovedDetector(config)
        detected_rooms = detector.detect_rooms(document, self.geometry_scale_to_meters)

        # Also compute boundary using the original method (wall segments) for compatibility
        entities = self._iter_plan_entities(document)
        line_segments: list[LineString] = []
        wall_segments: list[LineString] = []
        for entity in entities:
            if entity.dxftype() not in GEOMETRY_TYPES:
                continue
            try:
                path = make_path(entity)
                points = [
                    (
                        float(vertex.x) * self.geometry_scale_to_meters,
                        float(vertex.y) * self.geometry_scale_to_meters,
                    )
                    for vertex in path.flattening(
                        max(0.01 / self.geometry_scale_to_meters, 1e-5),
                        segments=12,
                    )
                ]
            except (ArithmeticError, AttributeError, TypeError, ValueError, ezdxf.DXFError):
                continue
            if len(points) < 2:
                continue
            path_line = LineString(points)
            if path_line.length < 0.3:
                continue
            is_wall_layer = self._is_architectural_wall_layer(entity.dxf.layer.casefold())
            for start, end in zip(points, points[1:]):
                segment = LineString((start, end))
                if segment.length >= 0.15:
                    line_segments.append(segment)
                    if is_wall_layer:
                        wall_segments.append(segment)
            if path_line.is_ring and path_line.is_simple and path_line.length > 1.0:
                closing_segment = LineString((points[-1], points[0]))
                line_segments.append(closing_segment)
                if is_wall_layer:
                    wall_segments.append(closing_segment)

        # Compute boundary using wall segments (or all segments if no walls)
        if wall_segments:
            outline_geometry = unary_union(
                [
                    set_precision(segment, grid_size=CAD_GEOMETRY_GRID_M)
                    for segment in wall_segments
                ]
            )
        else:
            outline_geometry = unary_union(
                [
                    set_precision(segment, grid_size=CAD_GEOMETRY_GRID_M)
                    for segment in line_segments
                ]
            )
        boundary_shape = concave_hull(outline_geometry, ratio=0.1, allow_holes=False)
        boundary_polygons = (
            list(boundary_shape.geoms)
            if boundary_shape.geom_type == "MultiPolygon"
            else [boundary_shape]
        )
        boundary_polygons = [polygon for polygon in boundary_polygons if polygon.geom_type == "Polygon"]
        boundary_polygons = [
            translate_geometry(
                polygon,
                xoff=drawing_offset_x_m,
                yoff=drawing_offset_y_m,
            )
            for polygon in boundary_polygons
        ]

        # Convert to our room format
        rooms: list[dict[str, Any]] = []
        for index, room in enumerate(detected_rooms, start=1):
            contour = [
                (x + drawing_offset_x_m, y + drawing_offset_y_m)
                for x, y in room["contour"]
            ]
            if len(contour) < 3:
                continue
            rooms.append({
                "ifc_global_id": f"DWG-{index:06d}",
                "name": room["name"],
                "source_storey": "Ground Floor",
                "source_storey_elevation_m": 0.0,
                "floor_z_m": room.get("floor_z", 0.0),
                "height_m": room.get("height", self.room_height_m),
                "contour_m": contour,
                "ifc_properties": {
                    "source_format": "DWG/DXF",
                    "candidate_area_m2": round(room.get("area", 0.0), 4),
                },
                "source_offset_xy_m": [0.0, 0.0],
            })

        declared_insunits = int(document.header.get("$INSUNITS", 0) or 0)
        declared_unit = DXF_UNIT_CODE_TO_NAME.get(declared_insunits)
        effective_unit = self.override_unit if self.override_unit else (declared_unit if declared_unit in DWG_UNIT_TO_METERS else self.source_unit)
        return rooms, boundary_polygons, {
            "dxf_version": document.dxfversion,
            "declared_insunits": declared_insunits,
            "declared_unit": declared_unit,
            "effective_unit": self.override_unit if self.override_unit else (declared_unit if declared_unit in DWG_UNIT_TO_METERS else self.source_unit),
            "unit_override_applied": self.override_unit is not None,
            "override_unit": self.override_unit,
            "selected_unit_matches_header": declared_unit == self.source_unit,
            "drawing_scale_to_meters": self.geometry_scale_to_meters,
            "drawing_source_origin": [drawing_origin_x, drawing_origin_y],
            "drawing_coordinate_offset_m": [
                -drawing_origin_x * self.geometry_scale_to_meters,
                -drawing_origin_y * self.geometry_scale_to_meters,
            ],
            "drawing_alignment_basis": "DIALux CAD drawing lower-left origin",
            "entity_count": len(detected_rooms),
            "polygon_count": len(detected_rooms),
            "room_candidate_count": len(detected_rooms),
            "geometry_snap_grid_m": CAD_GEOMETRY_GRID_M,
            "minimum_room_width_m": MINIMUM_ROOM_WIDTH_M,
            "building_contour_method": "improved detector",
            "building_contour_area_m2": 0.0,
            "candidate_area_range_m2": [0.0, 0.0],
        }

    @staticmethod
    def _drawing_origin_xy(document: ezdxf.document.Drawing) -> tuple[float, float]:
        bounds_min = document.header.get("$EXTMIN")
        bounds_max = document.header.get("$EXTMAX")
        if bounds_min is not None and bounds_max is not None:
            min_x, min_y = float(bounds_min[0]), float(bounds_min[1])
            max_x, max_y = float(bounds_max[0]), float(bounds_max[1])
            if all(math.isfinite(value) for value in (min_x, min_y, max_x, max_y)):
                if max_x > min_x and max_y > min_y:
                    return min_x, min_y

        entities = list(recursive_decompose(list(document.modelspace())))
        bounds = bbox.extents(entities, fast=False)
        if not bounds.has_data:
            raise ValueError("The CAD drawing has no measurable model-space bounds for alignment.")
        min_x, min_y = float(bounds.extmin.x), float(bounds.extmin.y)
        if not math.isfinite(min_x) or not math.isfinite(min_y):
            raise ValueError("The CAD drawing has invalid model-space bounds for alignment.")
        return min_x, min_y

    def _read_dxf_units(self, dxf_path: str) -> str:
        """Read $INSUNITS from DXF header and return unit name."""
        try:
            document = ezdxf.readfile(dxf_path)
            insunits = int(document.header.get("$INSUNITS", 0) or 0)
            return DXF_UNIT_CODE_TO_NAME.get(insunits, "metres")
        except Exception as e:
            logger.warning(f"Could not read $INSUNITS from DXF: {e}")
            return self.source_unit

    def _iter_plan_entities(self, document: ezdxf.document.Drawing) -> Iterator[Any]:
        modelspace = document.modelspace()

        # Get all layer names from modelspace
        all_layers = {entity.dxf.layer for entity in modelspace}

        # Get architectural layers from profile
        arch_layers = self.layer_profile.get_architectural_layer_names(list(all_layers))

        # Also include layer "0" (default layer) and any explicitly non-excluded layers
        selected_layers = set()
        for layer in all_layers:
            layer_lower = layer.casefold()
            if layer_lower == "0":
                selected_layers.add(layer)
            elif self.layer_profile.is_architectural(layer):
                selected_layers.add(layer)
            elif not self.layer_profile.is_excluded(layer):
                # Include non-excluded layers as fallback
                selected_layers.add(layer)

        if not selected_layers:
            # Fallback: use all layers if profile excludes everything
            selected_layers = all_layers

        # Filter entities
        selected_entities = [
            entity
            for entity in modelspace
            if entity.dxf.layer in selected_layers
        ]

        if not selected_entities:
            yield from recursive_decompose(list(modelspace))
            return

        roots: list[Any] = selected_entities
        for entity in recursive_decompose(roots):
            layer = entity.dxf.layer.casefold()
            # Include if architectural, or layer "0", or not explicitly excluded
            if (self.layer_profile.is_architectural(entity.dxf.layer) or
                layer == "0" or
                not self.layer_profile.is_excluded(entity.dxf.layer)):
                yield entity

    def _is_room_candidate(self, polygon: Polygon) -> bool:
        if not polygon.is_valid or polygon.interiors:
            return False
        area = polygon.area
        if not self.minimum_room_area_m2 <= area <= 250.0:
            return False
        if len(polygon.exterior.coords) > 1024:
            return False
        rectangle = polygon.minimum_rotated_rectangle
        edges = [
            math.dist(rectangle.exterior.coords[index], rectangle.exterior.coords[index + 1])
            for index in range(4)
        ]
        return bool(edges) and min(edges) >= MINIMUM_ROOM_WIDTH_M

    def _is_architectural_wall_layer(self, layer: str) -> bool:
        """Check if a layer is an architectural wall layer using the profile."""
        layer_lower = layer.casefold()
        # Check if it's a wall layer per profile
        if self.layer_profile.wall_layers.matches(layer):
            return True
        # Fallback: legacy heuristic
        return "wall" in layer_lower and not any(
            marker in layer_lower for marker in ("patt", "pattern", "hatch", "fill")
        )

    @staticmethod
    def _room_contour(polygon: Polygon) -> list[tuple[float, float]]:
        simplified = polygon.simplify(0.01, preserve_topology=True)
        contour = [(float(x), float(y)) for x, y in list(simplified.exterior.coords)[:-1]]
        if len(contour) > 512:
            raise ValueError(
                f"A detected room has {len(contour)} boundary points; simplify the CAD walls and retry."
            )
        if len(contour) < 3 or not Polygon(contour).is_valid:
            return []
        signed_area = sum(
            contour[index][0] * contour[(index + 1) % len(contour)][1]
            - contour[(index + 1) % len(contour)][0] * contour[index][1]
            for index in range(len(contour))
        )
        if signed_area < 0:
            contour.reverse()
        return contour

    def _write_preview_dxf(
        self,
        path: str,
        rooms: list[dict[str, Any]],
        boundary_polygons: list[Polygon],
    ) -> None:
        document = ezdxf.new("R2018")
        document.header["$INSUNITS"] = 6
        for name, color in (("ROOM_BOUNDARIES", 4), ("BUILDING_CONTOUR", 1), ("ROOM_LABELS", 7)):
            document.layers.new(name, dxfattribs={"color": color})
        modelspace = document.modelspace()
        for room in rooms:
            points = [(x, y) for x, y in room["contour_m"]]
            modelspace.add_lwpolyline(points, close=True, dxfattribs={"layer": "ROOM_BOUNDARIES"})
            centroid = Polygon(points).representative_point()
            modelspace.add_text(
                room["name"],
                height=0.2,
                dxfattribs={
                    "layer": "ROOM_LABELS",
                    "insert": (centroid.x, centroid.y),
                },
            )
        for polygon in boundary_polygons:
            points = [(x, y) for x, y in polygon.exterior.coords[:-1]]
            modelspace.add_lwpolyline(points, close=True, dxfattribs={"layer": "BUILDING_CONTOUR"})
        document.saveas(path)

    @staticmethod
    def _report(
        callback: ProgressCallback | None,
        fraction: float,
        description: str,
    ) -> None:
        if callback is not None:
            callback(fraction, description)
