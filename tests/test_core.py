from __future__ import annotations

import csv
import json
import math
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest import mock
import threading

import ifcopenshell
import ezdxf

from dialux_ifc_bridge.architecture_inventory import IfcArchitectureInventoryExporter
from dialux_ifc_bridge.app import DialuxIFCApp
from dialux_ifc_bridge.coordinate_transform import CoordinateTransform
from dialux_ifc_bridge.dialux_bridge import find_dialux_executable, send_to_dialux
from dialux_ifc_bridge.dxf_exporter import DialuxDxfExporter
from dialux_ifc_bridge.dwg_importer import DwgRoomImporter
from dialux_ifc_bridge.ifc_parser import IfcModelInspector
from dialux_ifc_bridge.native_exporter import (
    DialuxNativeProjectExporter,
    _compound_angle_to_degrees,
    build_native_model_plan,
)
from dialux_ifc_bridge.obj_exporter import DialuxObjExporter
from dialux_ifc_bridge.stf_exporter import DialuxStfExporter


class DwgRoomImporterTests(unittest.TestCase):
    def test_creates_stf_rooms_and_a_review_dxf_from_closed_plan_regions(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            source = os.path.join(temp_dir, "floor plan.dxf")
            output = os.path.join(temp_dir, "exports")
            document = ezdxf.new("R2018")
            document.header["$INSUNITS"] = 6
            modelspace = document.modelspace()
            wall_layer = {"layer": "A-WALL"}
            modelspace.add_lwpolyline(
                [(42.5, 42.8), (46.5, 42.8), (46.5, 47.8), (42.5, 47.8)],
                close=True,
                dxfattribs=wall_layer,
            )
            modelspace.add_lwpolyline(
                [(46.5, 42.8), (52.5, 42.8), (52.5, 47.8), (46.5, 47.8)],
                close=True,
                dxfattribs=wall_layer,
            )
            document.saveas(source)

            def create_native_project(
                source_file: str,
                source_format: str,
                project_name: str,
                room_records: list[dict[str, Any]],
                output_evo_path: str,
                **_kwargs: Any,
            ) -> dict[str, str]:
                with open(output_evo_path, "wb") as project_file:
                    project_file.write(b"test evo")
                audit_path = os.path.splitext(output_evo_path)[0] + "_room_audit.json"
                with open(audit_path, "w", encoding="utf-8") as audit_file:
                    audit_file.write("{}")
                return {"room_audit_path": audit_path}

            with mock.patch.object(
                DialuxNativeProjectExporter,
                "probe_drawing_scale",
                return_value=1.0,
            ), mock.patch.object(
                DialuxNativeProjectExporter,
                "export_room_records",
                side_effect=create_native_project,
            ) as native_export:
                result = DwgRoomImporter(
                    source_unit="metres",
                    room_height_m=3.0,
                    minimum_room_area_m2=4.0,
                ).export(source, output)

            self.assertEqual(result["room_count"], 2)
            self.assertEqual(result["building_contour_count"], 1)
            self.assertTrue(os.path.isfile(result["project_path"]))
            self.assertTrue(os.path.isfile(result["room_audit_path"]))
            self.assertTrue(os.path.isfile(result["stf_path"]))
            self.assertTrue(os.path.isfile(result["preview_dxf_path"]))
            self.assertTrue(os.path.isfile(result["metadata_path"]))
            self.assertIn("Open the generated EVO directly", result["manual_actions"][0])
            self.assertNotIn("import this file in DIALux evo", result["manual_actions"][0])
            with open(result["stf_path"], encoding="latin-1") as stf_file:
                stf_text = stf_file.read()
            self.assertIn("NrRooms=2", stf_text)
            preview = ezdxf.readfile(result["preview_dxf_path"])
            room_polylines = preview.modelspace().query('LWPOLYLINE[layer=="ROOM_BOUNDARIES"]')
            self.assertEqual(len(room_polylines), 2)
            preview_points = [point for polyline in room_polylines for point in polyline.get_points("xy")]
            self.assertAlmostEqual(min(point[0] for point in preview_points), 0.0)
            self.assertAlmostEqual(max(point[0] for point in preview_points), 10.0)
            self.assertAlmostEqual(min(point[1] for point in preview_points), 0.0)
            self.assertAlmostEqual(max(point[1] for point in preview_points), 5.0)
            self.assertEqual(len(preview.modelspace().query('LWPOLYLINE[layer=="BUILDING_CONTOUR"]')), 1)
            with open(result["metadata_path"], encoding="utf-8") as metadata_file:
                metadata = json.load(metadata_file)
            self.assertEqual(metadata["source_format"], "DXF")
            self.assertEqual(metadata["source_to_meters"], 1.0)
            self.assertIn("2D CAD linework", metadata["limitations"][0])
            self.assertEqual(os.path.basename(result["metadata_path"]), "floor plan_rooms.json")
            native_export.assert_called_once()
            self.assertEqual(native_export.call_args.args[1], "DXF")
            self.assertEqual(len(native_export.call_args.args[3]), 2)
            self.assertEqual(native_export.call_args.kwargs["drawing_scale_unit"], "Meter")
            self.assertEqual(result["drawing_info"]["drawing_source_origin"], [42.5, 42.8])
            self.assertEqual(result["drawing_info"]["drawing_coordinate_offset_m"], [-42.5, -42.8])
            self.assertEqual(
                result["drawing_info"]["drawing_alignment_basis"],
                "DIALux CAD drawing lower-left origin",
            )
            building_contour = native_export.call_args.kwargs["building_contour_m"]
            contour_area = abs(sum(
                building_contour[index][0] * building_contour[(index + 1) % len(building_contour)][1]
                - building_contour[(index + 1) % len(building_contour)][0] * building_contour[index][1]
                for index in range(len(building_contour))
            )) / 2
            self.assertAlmostEqual(contour_area, 50.0)

    def test_detected_rooms_use_the_scale_applied_by_dialux(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            source = os.path.join(temp_dir, "scaled-plan.dxf")
            document = ezdxf.new("R2018")
            document.header["$INSUNITS"] = 6
            modelspace = document.modelspace()
            modelspace.add_lwpolyline([(0, 0), (40, 0), (40, 50), (0, 50)], close=True)
            modelspace.add_lwpolyline([(40, 0), (100, 0), (100, 50), (40, 50)], close=True)
            document.saveas(source)

            importer = DwgRoomImporter(source_unit="metres", minimum_room_area_m2=4.0)
            importer.geometry_scale_to_meters = 0.1
            rooms, boundary, info = importer._extract_rooms(
                source,
                progress_callback=None,
                cancel_event=None,
            )

        self.assertEqual(len(rooms), 2)
        self.assertAlmostEqual(rooms[0]["ifc_properties"]["candidate_area_m2"], 20.0)
        room_points = [point for room in rooms for point in room["contour_m"]]
        self.assertAlmostEqual(max(point[0] for point in room_points), 10.0)
        self.assertAlmostEqual(max(point[1] for point in room_points), 5.0)
        self.assertEqual(len(boundary), 1)
        self.assertAlmostEqual(boundary[0].area, 50.0)
        self.assertEqual(info["building_contour_method"], "concave hull of selected architectural plan linework")

    def test_detects_small_room_and_snaps_submillimeter_wall_gaps(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            source = os.path.join(temp_dir, "small-room.dxf")
            document = ezdxf.new("R2018")
            modelspace = document.modelspace()
            wall_layer = {"layer": "A-WALL"}
            modelspace.add_line((0, 0), (0.8, 0), dxfattribs=wall_layer)
            modelspace.add_line((0.8, 0), (0.8, 0.8), dxfattribs=wall_layer)
            modelspace.add_line((0.8, 0.8), (0, 0.8), dxfattribs=wall_layer)
            modelspace.add_line((0, 0.8), (0, 0.0004), dxfattribs=wall_layer)
            document.saveas(source)

            rooms, boundary, info = DwgRoomImporter()._extract_rooms(
                source,
                progress_callback=None,
                cancel_event=None,
            )

        self.assertEqual(len(rooms), 1)
        self.assertAlmostEqual(rooms[0]["ifc_properties"]["candidate_area_m2"], 0.64)
        self.assertEqual(len(boundary), 1)
        self.assertAlmostEqual(boundary[0].area, 0.64)
        self.assertEqual(info["geometry_snap_grid_m"], 0.001)
        self.assertEqual(info["building_contour_method"], "concave hull of architectural wall linework")

    def test_alignment_origin_falls_back_to_flattened_modelspace_bounds(self) -> None:
        document = ezdxf.new("R2018")
        document.header["$EXTMIN"] = (1e20, 1e20, 1e20)
        document.header["$EXTMAX"] = (-1e20, -1e20, -1e20)
        document.modelspace().add_lwpolyline(
            [(40, 50), (45, 50), (45, 55), (40, 55)],
            close=True,
        )

        origin = DwgRoomImporter._drawing_origin_xy(document)

        self.assertEqual(origin, (40.0, 50.0))

    def test_nested_nonarchitectural_layers_are_excluded_from_room_linework(self) -> None:
        document = ezdxf.new("R2018")
        block = document.blocks.new("Architectural plan")
        block.add_line((0, 0), (5, 0), dxfattribs={"layer": "A-WALL"})
        block.add_line((0, 0), (0, 5), dxfattribs={"layer": "A-CEILING"})
        document.modelspace().add_blockref(
            "Architectural plan",
            (0, 0),
            dxfattribs={"layer": "A-WALL"},
        )

        entities = list(DwgRoomImporter()._iter_plan_entities(document))

        self.assertIn("a-wall", {entity.dxf.layer.casefold() for entity in entities})
        self.assertNotIn("a-ceiling", {entity.dxf.layer.casefold() for entity in entities})

    def test_rejects_unknown_units_and_non_positive_area_threshold(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unsupported DWG source unit"):
            DwgRoomImporter(source_unit="yards")
        with self.assertRaisesRegex(ValueError, "Minimum room area"):
            DwgRoomImporter(minimum_room_area_m2=0)

    def test_dwgs_require_a_local_autocad_converter_or_a_dxf_export(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            source = os.path.join(temp_dir, "plan.dwg")
            with open(source, "wb") as source_file:
                source_file.write(b"test")
            with mock.patch.object(DwgRoomImporter, "_find_accoreconsole", return_value=None):
                with self.assertRaisesRegex(RuntimeError, "save the drawing as DXF"):
                    DwgRoomImporter()._convert_dwg(source, temp_dir, None)

    def test_dwg_conversion_quotes_output_paths_with_spaces(self) -> None:
        with tempfile.TemporaryDirectory(prefix="dwg conversion ") as temp_dir:
            source = os.path.join(temp_dir, "plan.dwg")
            Path(source).write_bytes(b"test")

            class FinishedProcess:
                returncode = 0

                @staticmethod
                def poll() -> int:
                    return 0

                @staticmethod
                def communicate(timeout: float) -> tuple[bytes, None]:
                    return b"", None

            def finish_conversion(arguments: list[str], **_kwargs: Any) -> FinishedProcess:
                script_path = arguments[arguments.index("/s") + 1]
                script_lines = Path(script_path).read_text(encoding="ascii").splitlines()
                output_path = script_lines[-1].strip('"')
                self.assertEqual(script_lines[-1], f'"{output_path}"')
                Path(output_path).write_bytes(b"converted")
                return FinishedProcess()

            with mock.patch.object(
                DwgRoomImporter,
                "_find_accoreconsole",
                return_value="accoreconsole.exe",
            ), mock.patch(
                "dialux_ifc_bridge.dwg_importer.subprocess.Popen",
                side_effect=finish_conversion,
            ):
                result = DwgRoomImporter()._convert_dwg(source, temp_dir, None)

            self.assertTrue(os.path.isfile(result))


def create_minimal_ifc(path: str, include_storey: bool = True) -> None:
    model = ifcopenshell.file(schema="IFC4")
    millimetre = model.create_entity(
        "IfcSIUnit",
        UnitType="LENGTHUNIT",
        Prefix="MILLI",
        Name="METRE",
    )
    units = model.create_entity("IfcUnitAssignment", Units=[millimetre])
    model.create_entity(
        "IfcProject",
        GlobalId="0000000000000000000001",
        Name="Scaling Test",
        UnitsInContext=units,
    )
    storey = None
    if include_storey:
        storey = model.create_entity(
            "IfcBuildingStorey",
            GlobalId="0000000000000000000002",
            Name="Level 1",
            Elevation=3000.0,
        )
    wall = model.create_entity(
        "IfcWall",
        GlobalId="0000000000000000000003",
        Name="Test wall",
    )
    space = model.create_entity(
        "IfcSpace",
        GlobalId="0000000000000000000004",
        Name="Room 101",
        LongName="Meeting room",
        CompositionType="ELEMENT",
    )
    model.create_entity(
        "IfcZone",
        GlobalId="0000000000000000000007",
        Name="Lighting zone",
    )
    if storey is not None:
        model.create_entity(
            "IfcRelContainedInSpatialStructure",
            GlobalId="0000000000000000000005",
            RelatedElements=[space],
            RelatingStructure=storey,
        )
        model.create_entity(
            "IfcRelContainedInSpatialStructure",
            GlobalId="0000000000000000000008",
            RelatedElements=[wall],
            RelatingStructure=space,
        )
    model.create_entity(
        "IfcRelSpaceBoundary",
        GlobalId="0000000000000000000006",
        RelatingSpace=space,
        RelatedBuildingElement=wall,
        PhysicalOrVirtualBoundary="PHYSICAL",
        InternalOrExternalBoundary="INTERNAL",
    )
    model.write(path)


def create_mm_geometry_ifc(path: str) -> None:
    model = ifcopenshell.file(schema="IFC4")
    length_unit = model.create_entity(
        "IfcSIUnit",
        UnitType="LENGTHUNIT",
        Prefix="MILLI",
        Name="METRE",
    )
    units = model.create_entity("IfcUnitAssignment", Units=[length_unit])
    origin = model.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
    z_axis = model.create_entity("IfcDirection", DirectionRatios=(0.0, 0.0, 1.0))
    x_axis = model.create_entity("IfcDirection", DirectionRatios=(1.0, 0.0, 0.0))
    axis = model.create_entity("IfcAxis2Placement3D", Location=origin, Axis=z_axis, RefDirection=x_axis)
    context = model.create_entity(
        "IfcGeometricRepresentationContext",
        ContextIdentifier=None,
        ContextType="Model",
        CoordinateSpaceDimension=3,
        Precision=1e-5,
        WorldCoordinateSystem=axis,
        TrueNorth=None,
    )
    body_context = model.create_entity(
        "IfcGeometricRepresentationSubContext",
        ContextIdentifier="Body",
        ContextType="Model",
        ParentContext=context,
        TargetScale=None,
        TargetView="MODEL_VIEW",
        UserDefinedTargetView=None,
    )
    model.create_entity(
        "IfcProject",
        GlobalId="0000000000000000000001",
        Name="Millimetre geometry",
        RepresentationContexts=[context],
        UnitsInContext=units,
    )
    points = model.create_entity(
        "IfcCartesianPointList2D",
        CoordList=((0.0, 0.0), (0.0, 200.0), (6000.0, 200.0), (6000.0, 0.0), (0.0, 0.0)),
    )
    curve = model.create_entity("IfcIndexedPolyCurve", Points=points, Segments=None, SelfIntersect=False)
    profile = model.create_entity(
        "IfcArbitraryClosedProfileDef",
        ProfileType="AREA",
        ProfileName=None,
        OuterCurve=curve,
    )
    solid = model.create_entity(
        "IfcExtrudedAreaSolid",
        SweptArea=profile,
        Position=axis,
        ExtrudedDirection=z_axis,
        Depth=3000.0,
    )
    representation = model.create_entity(
        "IfcShapeRepresentation",
        ContextOfItems=body_context,
        RepresentationIdentifier="Body",
        RepresentationType="SweptSolid",
        Items=[solid],
    )
    product_shape = model.create_entity(
        "IfcProductDefinitionShape",
        Name=None,
        Description=None,
        Representations=[representation],
    )
    placement = model.create_entity("IfcLocalPlacement", PlacementRelTo=None, RelativePlacement=axis)
    model.create_entity(
        "IfcWall",
        GlobalId="0000000000000000000002",
        Name="Six metre wall",
        ObjectPlacement=placement,
        Representation=product_shape,
    )
    model.write(path)


def create_geometry_ifc(
    path: str,
    unit: str,
    prefix: str | None,
    dimensions: tuple[float, float, float],
    ifc_class: str = "IfcWall",
) -> None:
    model = ifcopenshell.file(schema="IFC4")
    if unit == "FOOT":
        metre = model.create_entity(
            "IfcSIUnit",
            UnitType="LENGTHUNIT",
            Prefix=None,
            Name="METRE",
        )
        ratio = model.create_entity(
            "IfcMeasureWithUnit",
            ValueComponent=model.create_entity("IfcReal", 0.3048),
            UnitComponent=metre,
        )
        length_unit = model.create_entity(
            "IfcConversionBasedUnit",
            Dimensions=None,
            UnitType="LENGTHUNIT",
            Name="FOOT",
            ConversionFactor=ratio,
        )
    else:
        length_unit = model.create_entity(
            "IfcSIUnit",
            UnitType="LENGTHUNIT",
            Prefix=prefix,
            Name=unit,
        )
    units = model.create_entity("IfcUnitAssignment", Units=[length_unit])
    origin = model.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
    z_axis = model.create_entity("IfcDirection", DirectionRatios=(0.0, 0.0, 1.0))
    x_axis = model.create_entity("IfcDirection", DirectionRatios=(1.0, 0.0, 0.0))
    axis = model.create_entity("IfcAxis2Placement3D", Location=origin, Axis=z_axis, RefDirection=x_axis)
    context = model.create_entity(
        "IfcGeometricRepresentationContext",
        ContextIdentifier=None,
        ContextType="Model",
        CoordinateSpaceDimension=3,
        Precision=1e-5,
        WorldCoordinateSystem=axis,
        TrueNorth=None,
    )
    body_context = model.create_entity(
        "IfcGeometricRepresentationSubContext",
        ContextIdentifier="Body",
        ContextType="Model",
        ParentContext=context,
        TargetScale=None,
        TargetView="MODEL_VIEW",
        UserDefinedTargetView=None,
    )
    model.create_entity(
        "IfcProject",
        GlobalId="0000000000000000000001",
        Name="Unit geometry",
        RepresentationContexts=[context],
        UnitsInContext=units,
    )
    length, thickness, height = dimensions
    points = model.create_entity(
        "IfcCartesianPointList2D",
        CoordList=(
            (0.0, 0.0),
            (0.0, thickness),
            (length, thickness),
            (length, 0.0),
            (0.0, 0.0),
        ),
    )
    curve = model.create_entity("IfcIndexedPolyCurve", Points=points, Segments=None, SelfIntersect=False)
    profile = model.create_entity(
        "IfcArbitraryClosedProfileDef",
        ProfileType="AREA",
        ProfileName=None,
        OuterCurve=curve,
    )
    solid = model.create_entity(
        "IfcExtrudedAreaSolid",
        SweptArea=profile,
        Position=axis,
        ExtrudedDirection=z_axis,
        Depth=height,
    )
    representation = model.create_entity(
        "IfcShapeRepresentation",
        ContextOfItems=body_context,
        RepresentationIdentifier="Body",
        RepresentationType="SweptSolid",
        Items=[solid],
    )
    product_shape = model.create_entity(
        "IfcProductDefinitionShape",
        Name=None,
        Description=None,
        Representations=[representation],
    )
    placement = model.create_entity("IfcLocalPlacement", PlacementRelTo=None, RelativePlacement=axis)
    if ifc_class == "IfcSpace":
        room = model.create_entity(
            "IfcSpace",
            GlobalId="0000000000000000000002",
            Name="Meeting room",
            LongName="Meeting room",
            CompositionType="ELEMENT",
            PredefinedType="INTERNAL",
            ObjectPlacement=placement,
            Representation=product_shape,
        )
        storey = model.create_entity(
            "IfcBuildingStorey",
            GlobalId="0000000000000000000003",
            Name="Ground Floor",
            Elevation=0.0,
        )
        model.create_entity(
            "IfcRelContainedInSpatialStructure",
            GlobalId="0000000000000000000004",
            RelatedElements=[room],
            RelatingStructure=storey,
        )
    else:
        model.create_entity(
            ifc_class,
            GlobalId="0000000000000000000002",
            Name="Test dimension wall",
            ObjectPlacement=placement,
            Representation=product_shape,
        )
    model.write(path)


class TaskbarIconTests(unittest.TestCase):
    def test_sets_only_the_large_windows_icon_for_the_taskbar(self) -> None:
        shell32 = SimpleNamespace(
            SetCurrentProcessExplicitAppUserModelID=mock.Mock(return_value=0)
        )
        load_image = mock.Mock(return_value=12345)
        send_message = mock.Mock(side_effect=[67890, 0, 0])
        get_ancestor = mock.Mock(return_value=789)
        user32 = SimpleNamespace(
            LoadImageW=load_image,
            SendMessageW=send_message,
            GetAncestor=get_ancestor,
        )
        app = mock.Mock()
        app.winfo_id.return_value = 456

        with mock.patch("dialux_ifc_bridge.app.ctypes.WinDLL", side_effect=[shell32, user32]):
            DialuxIFCApp._set_taskbar_icon(app)

        shell32.SetCurrentProcessExplicitAppUserModelID.assert_called_once_with(
            "DIALuxIFCBridge.DIALuxIFCBridge.3.0"
        )
        get_ancestor.assert_called_once_with(456, 2)
        self.assertEqual(send_message.call_count, 3)
        self.assertEqual(send_message.call_args_list[0].args, (789, 0x007F, 0, 0))
        self.assertEqual(send_message.call_args_list[1].args, (789, 0x0080, 0, 67890))
        self.assertEqual(send_message.call_args_list[2].args, (789, 0x0080, 1, 12345))
        self.assertEqual(app._taskbar_icon_handle, 12345)


class IfcParserTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.ifc_path = os.path.join(self.temp_dir.name, "minimal_mm.ifc")
        create_minimal_ifc(self.ifc_path)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_tessellation_settings_keep_opening_subtractions_and_refine_curves(self) -> None:
        class FakeSettings:
            USE_WORLD_COORDS = 1
            WELD_VERTICES = 2
            DISABLE_OPENING_SUBTRACTIONS = 3
            CONVERT_BACK_UNITS = 4
            APPLY_DEFAULT_MATERIALS = 5
            MESHER_LINEAR_DEFLECTION = 6
            MESHER_ANGULAR_DEFLECTION = 7
            CIRCLE_SEGMENTS = 8

            def __init__(self) -> None:
                self.values = {}

            def set(self, key: int, value: object) -> None:
                self.values[key] = value

        fake_settings = FakeSettings()
        with mock.patch("dialux_ifc_bridge.ifc_parser.ifcopenshell.geom.settings", return_value=fake_settings):
            IfcModelInspector(self.ifc_path).get_tessellation_settings()

        self.assertIs(fake_settings.values[FakeSettings.DISABLE_OPENING_SUBTRACTIONS], False)
        self.assertAlmostEqual(fake_settings.values[FakeSettings.MESHER_LINEAR_DEFLECTION], 0.001)
        self.assertAlmostEqual(fake_settings.values[FakeSettings.MESHER_ANGULAR_DEFLECTION], 0.1)
        self.assertEqual(fake_settings.values[FakeSettings.CIRCLE_SEGMENTS], 24)

    def test_reads_units_storeys_spaces_and_boundaries(self) -> None:
        inspector = IfcModelInspector(self.ifc_path).load()
        summary = inspector.get_summary()
        self.assertEqual(summary["schema"], "IFC4")
        self.assertEqual(summary["detected_unit"], "MILLIMETRE")
        self.assertAlmostEqual(summary["unit_scale_to_meters"], 0.001)
        self.assertEqual(summary["storeys"][0]["name"], "Level 1")
        self.assertAlmostEqual(summary["storeys"][0]["elevation"], 3.0)
        self.assertEqual(summary["category_counts"]["IfcWall"], 1)
        self.assertEqual(summary["category_counts"]["IfcSpace"], 1)
        self.assertEqual(summary["category_counts"]["IfcZone"], 1)
        self.assertEqual(inspector.element_to_storey["0000000000000000000003"], "Level 1")
        self.assertEqual(summary["rooms"][0]["name"], "Room 101")
        self.assertEqual(summary["rooms"][0]["storey"], "Level 1")
        self.assertEqual(summary["space_boundaries_count"], 1)

    def test_maps_spaces_aggregated_under_storeys(self) -> None:
        path = os.path.join(self.temp_dir.name, "aggregated_space.ifc")
        create_minimal_ifc(path)
        model = ifcopenshell.open(path)
        space = model.by_type("IfcSpace")[0]
        storey = model.by_type("IfcBuildingStorey")[0]
        for relation in model.by_type("IfcRelContainedInSpatialStructure"):
            if space in (relation.RelatedElements or ()):
                model.remove(relation)
        model.create_entity(
            "IfcRelAggregates",
            GlobalId="0000000000000000000009",
            RelatingObject=storey,
            RelatedObjects=[space],
        )
        model.write(path)

        inspector = IfcModelInspector(path).load()
        self.assertEqual(inspector.rooms[0]["storey"], "Level 1")
        self.assertEqual(inspector.element_to_storey["0000000000000000000004"], "Level 1")

    def test_marks_missing_storey_elevation_for_geometry_fallback(self) -> None:
        inspector = IfcModelInspector(self.ifc_path).load()
        inspector.ifc_file.by_type("IfcBuildingStorey")[0].Elevation = None
        inspector._index_spatial_structure()
        storey = next(item for item in inspector.storeys if item["name"] == "Level 1")
        self.assertFalse(storey["elevation_defined"])
        self.assertIsNone(DialuxStfExporter(inspector)._storey_elevation("Level 1"))

    def test_reports_missing_file(self) -> None:
        with self.assertRaises(FileNotFoundError):
            IfcModelInspector(os.path.join(self.temp_dir.name, "missing.ifc")).load()

    def test_assigns_uncontained_elements_when_storey_is_missing(self) -> None:
        path = os.path.join(self.temp_dir.name, "no_storey.ifc")
        create_minimal_ifc(path, include_storey=False)
        inspector = IfcModelInspector(path).load()
        self.assertEqual(inspector.storeys[0]["name"], "All Levels")
        self.assertEqual(set(inspector.element_to_storey.values()), {"All Levels"})
        self.assertEqual(inspector.rooms[0]["storey"], "All Levels")


class ArchitectureInventoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.ifc_path = os.path.join(self.temp_dir.name, "architecture.ifc")
        create_minimal_ifc(self.ifc_path)
        model = ifcopenshell.open(self.ifc_path)
        wall = model.by_type("IfcWall")[0]
        opening = model.create_entity(
            "IfcOpeningElement",
            GlobalId="0000000000000000000009",
            Name="Door opening",
        )
        door = model.create_entity(
            "IfcDoor",
            GlobalId="0000000000000000000010",
            Name="Door 101",
        )
        model.create_entity(
            "IfcRelVoidsElement",
            GlobalId="0000000000000000000011",
            RelatingBuildingElement=wall,
            RelatedOpeningElement=opening,
        )
        model.create_entity(
            "IfcRelFillsElement",
            GlobalId="0000000000000000000012",
            RelatingOpeningElement=opening,
            RelatedBuildingElement=door,
        )
        model.write(self.ifc_path)
        self.inspector = IfcModelInspector(self.ifc_path).load()

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_exports_exact_opening_host_and_filling_relations(self) -> None:
        output_path = os.path.join(self.temp_dir.name, "architecture.json")
        transform = CoordinateTransform(
            source_unit_to_meters=self.inspector.unit_scale_to_meters,
            origin_offset_m=(1.0, 2.0, 0.0),
        )
        result = IfcArchitectureInventoryExporter(self.inspector).export(
            output_path,
            coordinate_transform=transform,
        )
        inventory = json.loads(Path(output_path).read_text(encoding="utf-8"))
        relation = inventory["relationships"][0]
        self.assertEqual(relation["opening"]["global_id"], "0000000000000000000009")
        self.assertEqual(relation["hosts"][0]["global_id"], "0000000000000000000003")
        self.assertEqual(relation["fillings"][0]["global_id"], "0000000000000000000010")
        self.assertEqual(inventory["summary"]["opening_count"], 1)
        self.assertEqual(inventory["summary"]["opening_count_with_hosts"], 1)
        self.assertEqual(inventory["summary"]["opening_count_with_fillings"], 1)
        self.assertEqual(result["element_count"], 3)
        self.assertEqual(inventory["coordinate_transform"]["origin_offset_m"], [1.0, 2.0, 0.0])

    def test_refuses_to_overwrite_an_existing_inventory(self) -> None:
        output_path = os.path.join(self.temp_dir.name, "architecture.json")
        Path(output_path).write_text("preserve", encoding="utf-8")
        transform = CoordinateTransform(
            source_unit_to_meters=self.inspector.unit_scale_to_meters,
        )
        with self.assertRaisesRegex(FileExistsError, "Refusing to overwrite"):
            IfcArchitectureInventoryExporter(self.inspector).export(
                output_path,
                coordinate_transform=transform,
            )

    def test_geometry_bounds_follow_shared_project_transform(self) -> None:
        geometry_path = os.path.join(self.temp_dir.name, "wall_geometry.ifc")
        create_geometry_ifc(geometry_path, "METRE", None, (6.0, 0.2, 3.0))
        inspector = IfcModelInspector(geometry_path).load()
        transform = CoordinateTransform(
            source_unit_to_meters=inspector.unit_scale_to_meters,
            origin_offset_m=(1.0, 2.0, 0.0),
        )
        output_path = os.path.join(self.temp_dir.name, "wall_inventory.json")
        IfcArchitectureInventoryExporter(inspector).export(
            output_path,
            coordinate_transform=transform,
        )
        inventory = json.loads(Path(output_path).read_text(encoding="utf-8"))
        wall = next(element for element in inventory["elements"] if element["ifc_type"] == "IfcWall")
        bounds = wall["geometry_bounds"]
        self.assertAlmostEqual(bounds["world_min_m"][0], 0.0)
        self.assertAlmostEqual(bounds["world_max_m"][0], 6.0)
        self.assertAlmostEqual(bounds["project_min_m"][0], -1.0)
        self.assertAlmostEqual(bounds["project_min_m"][1], -2.0)
        self.assertAlmostEqual(bounds["project_max_m"][0], 5.0)
        self.assertAlmostEqual(bounds["project_max_m"][1], -1.8)

    def test_inventory_extracts_geometry_for_native_tier_elements(self) -> None:
        for ifc_class in ("IfcColumn", "IfcFurnishingElement"):
            with self.subTest(ifc_class=ifc_class):
                geometry_path = os.path.join(self.temp_dir.name, f"{ifc_class}.ifc")
                create_geometry_ifc(
                    geometry_path,
                    "METRE",
                    None,
                    (0.4, 0.3, 3.0),
                    ifc_class=ifc_class,
                )
                inspector = IfcModelInspector(geometry_path).load()
                output_path = os.path.join(self.temp_dir.name, f"{ifc_class}_inventory.json")
                IfcArchitectureInventoryExporter(inspector).export(
                    output_path,
                    coordinate_transform=CoordinateTransform(
                        source_unit_to_meters=inspector.unit_scale_to_meters,
                        origin_offset_m=(1.0, 2.0, 0.0),
                    ),
                )
                inventory = json.loads(Path(output_path).read_text(encoding="utf-8"))
                element = next(
                    item
                    for item in inventory["elements"]
                    if item["ifc_type"] == ifc_class
                )
                self.assertIsNotNone(element["geometry_bounds"])
                self.assertAlmostEqual(element["geometry_bounds"]["world_max_m"][2], 3.0)
                self.assertEqual(element["geometry_bounds"]["vertex_count"], 8)

    def test_inventory_preserves_curtain_wall_assembly_components(self) -> None:
        model = ifcopenshell.open(self.ifc_path)
        curtain_wall = model.create_entity(
            "IfcCurtainWall",
            GlobalId="0000000000000000000013",
            Name="Curtain system",
        )
        panel = model.create_entity(
            "IfcPlate",
            GlobalId="0000000000000000000014",
            Name="Glazed panel",
        )
        mullion = model.create_entity(
            "IfcMember",
            GlobalId="0000000000000000000015",
            Name="Mullion",
        )
        model.create_entity(
            "IfcRelAggregates",
            GlobalId="0000000000000000000016",
            RelatingObject=curtain_wall,
            RelatedObjects=[panel, mullion],
        )
        model.write(self.ifc_path)
        inspector = IfcModelInspector(self.ifc_path).load()
        output_path = os.path.join(self.temp_dir.name, "assembly_inventory.json")
        transform = CoordinateTransform(
            source_unit_to_meters=inspector.unit_scale_to_meters,
        )
        IfcArchitectureInventoryExporter(inspector).export(
            output_path,
            coordinate_transform=transform,
        )
        inventory = json.loads(Path(output_path).read_text(encoding="utf-8"))
        assembly = next(
            item
            for item in inventory["assemblies"]
            if item["parent"]["global_id"] == "0000000000000000000013"
        )
        self.assertEqual(
            {component["ifc_type"] for component in assembly["components"]},
            {"IfcMember", "IfcPlate"},
        )
        self.assertEqual(inventory["summary"]["curtain_wall_assembly_count"], 1)
        self.assertEqual(
            inventory["summary"]["curtain_wall_component_counts_by_ifc_type"],
            {"IfcMember": 1, "IfcPlate": 1},
        )


class CoordinateTransformTests(unittest.TestCase):
    def test_room_bounds_center_is_a_valid_shared_origin(self) -> None:
        transform = CoordinateTransform.centered_on_room_contours(
            [
                [(10.0, -5.0), (12.0, -5.0), (12.0, -1.0), (10.0, -1.0)],
                [(14.0, -2.0), (16.0, -2.0), (16.0, 0.0)],
            ],
            source_unit_to_meters=0.001,
            output_units_per_meter=1000.0,
        )
        self.assertEqual(transform.origin_offset_m, (13.0, -2.5, 0.0))
        self.assertEqual(transform.origin_basis, "selected_room_bounds_center")
        self.assertEqual(transform.to_project_xy((13.0, -2.5)), (0.0, 0.0))

    def test_room_bounds_center_rejects_empty_or_invalid_contours(self) -> None:
        with self.assertRaisesRegex(ValueError, "without room contour points"):
            CoordinateTransform.centered_on_room_contours(
                [],
                source_unit_to_meters=1.0,
                output_units_per_meter=1.0,
            )
        with self.assertRaisesRegex(ValueError, "finite XY points"):
            CoordinateTransform.centered_on_room_contours(
                [[(0.0, math.nan)]],
                source_unit_to_meters=1.0,
                output_units_per_meter=1.0,
            )

    def test_scales_rotates_rebases_and_transforms_storey_elevation(self) -> None:
        transform = CoordinateTransform(
            source_unit_to_meters=0.001,
            origin_offset_m=(1.0, 2.0, 3.0),
            output_units_per_meter=1000.0,
            rotation_radians=math.pi / 2,
        )
        for actual, expected in zip(
            transform.to_output_point((2000.0, 2000.0, 6000.0)),
            (0.0, 1000.0, 3000.0),
        ):
            self.assertAlmostEqual(actual, expected)
        self.assertAlmostEqual(transform.to_project_elevation(3.0), 0.0)


class ObjGeometryExporterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.ifc_path = os.path.join(self.temp_dir.name, "minimal_mm.ifc")
        create_minimal_ifc(self.ifc_path)
        self.inspector = IfcModelInspector(self.ifc_path).load()
        self.output_path = os.path.join(self.temp_dir.name, "model.obj")
        self.shape = SimpleNamespace(
            geometry=SimpleNamespace(
                verts=(1000.0, 2000.0, 3000.0, 2000.0, 2000.0, 3000.0, 1000.0, 3000.0, 3000.0),
                faces=(0, 1, 2),
            )
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_real_millimetre_geometry_exports_at_six_metres(self) -> None:
        path = os.path.join(self.temp_dir.name, "geometry_mm.ifc")
        create_mm_geometry_ifc(path)
        inspector = IfcModelInspector(path).load()
        output = os.path.join(self.temp_dir.name, "geometry.obj")
        result = DialuxObjExporter(inspector).export(output, selected_categories=["IfcWall"])
        vertices = []
        with open(result["obj_path"], encoding="utf-8") as model_file:
            for line in model_file:
                if line.startswith("v "):
                    vertices.append(tuple(float(value) for value in line.split()[1:]))
        spans = [
            max(vertex[axis] for vertex in vertices) - min(vertex[axis] for vertex in vertices)
            for axis in range(3)
        ]
        self.assertEqual(inspector.unit_scale_to_meters, 0.001)
        self.assertAlmostEqual(max(spans), 6.0, places=5)
        self.assertAlmostEqual(min(spans), 0.2, places=5)
        self.assertAlmostEqual(sorted(spans)[1], 3.0, places=5)

    def test_real_foot_geometry_exports_at_expected_metres(self) -> None:
        path = os.path.join(self.temp_dir.name, "geometry_ft.ifc")
        create_geometry_ifc(path, "FOOT", None, (10.0, 0.5, 8.0))
        inspector = IfcModelInspector(path).load()
        output = os.path.join(self.temp_dir.name, "geometry_ft.obj")
        result = DialuxObjExporter(inspector).export(output, selected_categories=["IfcWall"])
        with open(result["obj_path"], encoding="utf-8") as model_file:
            vertices = [
                tuple(float(value) for value in line.split()[1:])
                for line in model_file
                if line.startswith("v ")
            ]
        spans = [
            max(vertex[axis] for vertex in vertices) - min(vertex[axis] for vertex in vertices)
            for axis in range(3)
        ]
        expected = (3.048, 0.1524, 2.4384)
        for actual, target in zip(sorted(spans), sorted(expected)):
            self.assertAlmostEqual(actual, target, places=5)

    def test_reads_real_ifc_surface_style_color(self) -> None:
        path = os.path.join(self.temp_dir.name, "styled_geometry.ifc")
        create_geometry_ifc(path, "METRE", None, (6.0, 0.5, 3.0))
        model = ifcopenshell.open(path)
        surface_color = model.createIfcColourRgb(None, 0.12, 0.30, 0.50)
        rendering = model.createIfcSurfaceStyleRendering(
            surface_color, 0.0, None, None, None, None, None, None, "NOTDEFINED"
        )
        style = model.createIfcSurfaceStyle("IFC finish", "BOTH", [rendering])
        model.createIfcStyledItem(model.by_type("IfcExtrudedAreaSolid")[0], [style], None)
        model.write(path)

        inspector = IfcModelInspector(path).load()
        result = DialuxObjExporter(inspector).export(
            os.path.join(self.temp_dir.name, "styled.obj"),
            selected_categories=["IfcWall"],
        )
        mtl_text = Path(result["mtl_path"]).read_text(encoding="utf-8")
        self.assertIn("Kd 0.1200 0.3000 0.5000", mtl_text)

    def test_shared_transform_aligns_obj_dxf_and_native_room_coordinates(self) -> None:
        room = {
            "name": "Room",
            "source_storey": "Level 1",
            "source_storey_elevation_m": 3.0,
            "floor_z_m": 3.0,
            "height_m": 3.0,
            "contour_m": [(1.0, 2.0), (2.0, 2.0), (2.0, 3.0)],
        }
        transform = CoordinateTransform.centered_on_room_contours(
            [room["contour_m"]],
            source_unit_to_meters=self.inspector.unit_scale_to_meters,
            output_units_per_meter=1.0,
        )
        with (
            mock.patch("dialux_ifc_bridge.obj_exporter.ifcopenshell.geom.create_shape", return_value=self.shape),
            mock.patch("dialux_ifc_bridge.dxf_exporter.ifcopenshell.geom.create_shape", return_value=self.shape),
        ):
            obj = DialuxObjExporter(self.inspector).export(
                self.output_path,
                selected_categories=["IfcWall"],
                selected_storeys=["Level 1"],
                coordinate_transform=transform,
            )
            plan = build_native_model_plan(
                self.inspector,
                [room],
                coordinate_transform=transform,
            )
            dxf = DialuxDxfExporter(self.inspector).export(
                os.path.join(self.temp_dir.name, "model.dxf"),
                selected_categories=["IfcWall"],
                selected_storeys=["Level 1"],
                coordinate_transform=transform,
            )

        obj_vertices = [
            line.split()[1:]
            for line in Path(obj["obj_path"]).read_text(encoding="utf-8").splitlines()
            if line.startswith("v ")
        ]
        dxf_lines = Path(dxf["dxf_path"]).read_text(encoding="ascii").splitlines()
        face_start = next(
            index
            for index in range(len(dxf_lines) - 1)
            if dxf_lines[index] == "0" and dxf_lines[index + 1] == "3DFACE"
        )
        face_coordinates = {}
        for index in range(face_start, len(dxf_lines) - 1):
            if dxf_lines[index] in {"10", "20", "30"}:
                face_coordinates[dxf_lines[index]] = float(dxf_lines[index + 1])
        first_obj = tuple(float(value) for value in obj_vertices[0])
        first_dxf = tuple(face_coordinates[key] for key in ("10", "20", "30"))

        self.assertEqual(first_obj, (-0.5, -0.5, 3.0))
        self.assertEqual(first_dxf, first_obj)
        self.assertEqual(plan["storeys"][0]["rooms"][0]["contour"][0], [-0.5, -0.5])
        self.assertEqual(plan["storeys"][0]["elevation_m"], 3.0)
        self.assertEqual(dxf["origin_offset_m"], obj["origin_offset_m"])
        self.assertEqual(obj["coordinate_transform"].origin_basis, "selected_room_bounds_center")

class StfExporterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.ifc_path = os.path.join(self.temp_dir.name, "room.ifc")
        create_geometry_ifc(
            self.ifc_path,
            "METRE",
            None,
            (6.0, 4.0, 3.0),
            ifc_class="IfcSpace",
        )
        self.inspector = IfcModelInspector(self.ifc_path).load()

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _add_ifc_footprint(self, *, storey_elevation: float, footprint_elevation: float) -> None:
        model = ifcopenshell.open(self.ifc_path)
        storey = model.by_type("IfcBuildingStorey")[0]
        storey.Elevation = storey_elevation
        space = model.by_type("IfcSpace")[0]
        points = [
            model.create_entity("IfcCartesianPoint", Coordinates=coordinates)
            for coordinates in (
                (0.0, 0.0, footprint_elevation),
                (6.0, 0.0, footprint_elevation),
                (6.0, 4.0, footprint_elevation),
                (0.0, 4.0, footprint_elevation),
                (0.0, 0.0, footprint_elevation),
            )
        ]
        polyline = model.create_entity("IfcPolyline", Points=points)
        curve_set = model.create_entity("IfcGeometricCurveSet", Elements=[polyline])
        context = model.by_type("IfcGeometricRepresentationContext")[0]
        footprint = model.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=context,
            RepresentationIdentifier="FootPrint",
            RepresentationType="GeometricCurveSet",
            Items=[curve_set],
        )
        space.Representation.Representations = [
            *space.Representation.Representations,
            footprint,
        ]
        model.write(self.ifc_path)

    def test_uses_ifc_footprint_when_body_floor_disagrees_with_storey(self) -> None:
        self._add_ifc_footprint(storey_elevation=0.5, footprint_elevation=0.5)
        inspector = IfcModelInspector(self.ifc_path).load()
        room = DialuxStfExporter(inspector).extract_rooms()[0]
        self.assertAlmostEqual(room["floor_z_m"], 0.5)
        self.assertAlmostEqual(room["height_m"], 2.5)
        self.assertAlmostEqual(room["geometry_diagnostics"]["room_top_z_m"], 3.0)
        self.assertEqual(
            room["contour_m"],
            [(0.0, 0.0), (6.0, 0.0), (6.0, 4.0), (0.0, 4.0)],
        )

    def test_selected_footprint_height_must_remain_above_workplane(self) -> None:
        self._add_ifc_footprint(storey_elevation=2.5, footprint_elevation=2.5)
        inspector = IfcModelInspector(self.ifc_path).load()

        with self.assertRaisesRegex(ValueError, "below the configured 0.850 m workplane"):
            DialuxStfExporter(inspector).extract_rooms()

    def test_ignores_ifc_footprint_when_body_floor_matches_storey(self) -> None:
        self._add_ifc_footprint(storey_elevation=0.0, footprint_elevation=0.5)
        inspector = IfcModelInspector(self.ifc_path).load()
        room = DialuxStfExporter(inspector).extract_rooms()[0]
        self.assertAlmostEqual(room["floor_z_m"], 0.0)
        self.assertEqual(room["geometry_diagnostics"]["selected_contour_source"], "body_floor_mesh")
        self.assertEqual(room["geometry_diagnostics"]["warnings"], [])

    def test_reports_when_body_and_ifc_footprint_both_disagree_with_storey(self) -> None:
        self._add_ifc_footprint(storey_elevation=1.0, footprint_elevation=0.5)
        inspector = IfcModelInspector(self.ifc_path).load()
        room = DialuxStfExporter(inspector).extract_rooms()[0]
        self.assertAlmostEqual(room["floor_z_m"], 0.0)
        self.assertEqual(room["geometry_diagnostics"]["selected_contour_source"], "body_floor_mesh")
        self.assertEqual(len(room["geometry_diagnostics"]["warnings"]), 1)
        self.assertIn("both disagree with assigned storey", room["geometry_diagnostics"]["warnings"][0])

    def test_creates_native_stf_room_from_ifc_footprint(self) -> None:
        output = os.path.join(self.temp_dir.name, "building.stf")
        result = DialuxStfExporter(self.inspector).export(output)
        stf_data = Path(result["stf_path"]).read_bytes()
        self.assertIn(b"[VERSION]\r\nSTFF=1.0.5", stf_data)
        self.assertIn(b"Room1=ROOM.R1", stf_data)
        self.assertIn(b"[ROOM.R1]\r\nName=Meeting room\r\nHeight=3", stf_data)
        self.assertIn(b"WorkingPlane=0.85", stf_data)
        self.assertIn(b"NrPoints=4", stf_data)
        self.assertIn("File > Import > STF", result["manual_actions"][0])

        room_points = []
        in_room = False
        for line in stf_data.decode("latin-1").splitlines():
            if line == "[ROOM.R1]":
                in_room = True
            elif line.startswith("[") and line != "[ROOM.R1]":
                in_room = False
            elif in_room and line.startswith("Point"):
                room_points.append(tuple(float(value) for value in line.split("=", 1)[1].split()))
        area = abs(
            sum(
                room_points[index][0] * room_points[(index + 1) % len(room_points)][1]
                - room_points[(index + 1) % len(room_points)][0] * room_points[index][1]
                for index in range(len(room_points))
            )
            / 2
        )
        self.assertAlmostEqual(area, 24.0, places=5)
        metadata = json.loads(Path(result["metadata_path"]).read_text(encoding="utf-8"))
        self.assertEqual(metadata["rooms"][0]["source_storey"], "Ground Floor")
        self.assertEqual(metadata["rooms"][0]["height_m"], 3.0)
        self.assertIn("cannot create native DIALux storeys", " ".join(metadata["limitations"]))

    def test_reuses_extracted_room_contours_for_stf_export(self) -> None:
        exporter = DialuxStfExporter(self.inspector)
        records = exporter.extract_rooms()
        result = exporter.export_room_records(
            os.path.join(self.temp_dir.name, "reused_rooms.stf"),
            records,
            selected_storeys=["Ground Floor"],
        )
        self.assertEqual(result["room_count"], 1)
        self.assertEqual(result["storeys"], ["Ground Floor"])

    def test_rejects_spaces_without_3d_representation(self) -> None:
        inspector = IfcModelInspector(self.inspector.file_path).load()
        inspector.ifc_file.by_type("IfcSpace")[0].Representation = None
        with self.assertRaisesRegex(ValueError, "no usable IFC 3D representation"):
            DialuxStfExporter(inspector).export(os.path.join(self.temp_dir.name, "invalid.stf"))

    def test_reflectance_values_are_validated(self) -> None:
        with self.assertRaisesRegex(ValueError, "[Ww]all reflectance"):
            DialuxStfExporter(self.inspector, wall_reflectance=1.2)

    def test_room_labels_are_safe_unique_and_length_limited(self) -> None:
        rooms = [
            {
                "name": "Room [A]=1",
                "source_storey": "Ground=Floor",
                "ifc_global_id": "000000000000000000000001",
                "contour_m_stf": [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)],
                "height_m": 3.0,
            },
            {
                "name": "Room [A]=1",
                "source_storey": "Ground=Floor",
                "ifc_global_id": "000000000000000000000002",
                "contour_m_stf": [(2.0, 0.0), (3.0, 0.0), (3.0, 1.0)],
                "height_m": 3.0,
            },
            {
                "name": "Very long room name " * 8 + "😀",
                "source_storey": "Upper",
                "ifc_global_id": "000000000000000000000003",
                "contour_m_stf": [(4.0, 0.0), (5.0, 0.0), (5.0, 1.0)],
                "height_m": 3.0,
            },
        ]
        lines, _metadata = DialuxStfExporter(self.inspector)._build_stf(rooms)
        names = []
        in_room = False
        for line in lines:
            if line.startswith("[ROOM."):
                in_room = True
            elif line.startswith("Name=") and in_room:
                names.append(line.partition("=")[2])
        self.assertEqual(len(names), 3)
        self.assertEqual(len({name.casefold() for name in names}), 3)
        self.assertTrue(all(0 < len(name) <= 32 for name in names))
        self.assertTrue(all(not any(delimiter in name for delimiter in "=[]") for name in names))

    def test_rejects_multiple_source_storeys_before_export(self) -> None:
        model = self.inspector.ifc_file
        model.create_entity(
            "IfcSpace",
            GlobalId="0000000000000000000009",
            Name="Upper room",
            LongName="Upper room",
            CompositionType="ELEMENT",
        )
        self.inspector.element_to_storey["0000000000000000000002"] = "Ground"
        self.inspector.element_to_storey["0000000000000000000009"] = "Upper"
        self.inspector.storeys.extend(
            [
                {"name": "Ground", "elevation": 0.0},
                {"name": "Upper", "elevation": 3.0},
            ]
        )
        with self.assertRaisesRegex(ValueError, "cannot preserve IFC storey elevations"):
            DialuxStfExporter(self.inspector).export(
                os.path.join(self.temp_dir.name, "multi_storey.stf"),
                selected_storeys=["Ground", "Upper"],
            )

    def test_rejects_overlapping_room_footprints(self) -> None:
        rooms = [
            {
                "name": "Room A",
                "source_storey": "Ground",
                "contour_m": [(0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 4.0)],
            },
            {
                "name": "Room B",
                "source_storey": "Ground",
                "contour_m": [(3.0, 0.0), (6.0, 0.0), (6.0, 4.0), (3.0, 4.0)],
            },
        ]
        with self.assertRaisesRegex(ValueError, "Room A.*Room B.*4.000 m²"):
            DialuxStfExporter._validate_no_overlapping_room_footprints(rooms)

    def test_adjacent_room_footprints_do_not_count_as_overlapping(self) -> None:
        rooms = [
            {
                "name": "Room A",
                "source_storey": "Ground",
                "contour_m": [(0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 4.0)],
            },
            {
                "name": "Room B",
                "source_storey": "Ground",
                "contour_m": [(4.0, 0.0), (8.0, 0.0), (8.0, 4.0), (4.0, 4.0)],
            },
        ]
        DialuxStfExporter._validate_no_overlapping_room_footprints(rooms)

    def test_keeps_source_storey_coordinates_without_sideways_offsets(self) -> None:
        exporter = DialuxStfExporter(self.inspector)
        rooms = [
            {
                "name": "Ground room",
                "source_storey": "Ground",
                "contour_m": [(0.0, 0.0), (6.0, 0.0), (6.0, 4.0), (0.0, 4.0)],
            },
            {
                "name": "Upper room",
                "source_storey": "Level 1",
                "contour_m": [(0.0, 0.0), (6.0, 0.0), (6.0, 4.0), (0.0, 4.0)],
            },
        ]
        exporter._align_to_geometry_origin(rooms)
        self.assertEqual(rooms[0]["storey_layout_offset_x_m"], 0.0)
        self.assertEqual(rooms[1]["contour_m"][0], (0.0, 0.0))
        self.assertEqual(rooms[1]["storey_layout_offset_x_m"], 0.0)
        self.assertEqual(rooms[1]["contour_m_stf"][0][0], 0.0)

    def test_room_contours_share_the_rebased_obj_origin(self) -> None:
        rooms = [
            {
                "name": "Room",
                "source_storey": "Ground",
                "contour_m": [(100.0, 200.0), (106.0, 200.0), (106.0, 204.0), (100.0, 204.0)],
            }
        ]
        DialuxStfExporter(self.inspector)._align_to_geometry_origin(
            rooms,
            coordinate_transform=CoordinateTransform(
                origin_offset_m=(99.0, 199.0, 0.0)
            ),
        )
        self.assertEqual(rooms[0]["contour_m_stf"][0], (1.0, 1.0))
        self.assertEqual(rooms[0]["source_offset_xy_m"], [99.0, 199.0])


class NativeProjectPlanTests(unittest.TestCase):
    def test_native_model_plan_builds_cad_rooms_without_ifc_meshes(self) -> None:
        record = {
            "ifc_global_id": "DWG-000001",
            "name": "Room 001",
            "source_storey": "Ground Floor",
            "source_storey_elevation_m": 0.0,
            "floor_z_m": 0.0,
            "height_m": 3.0,
            "contour_m": [(0.0, 0.0), (5.0, 0.0), (5.0, 4.0), (0.0, 4.0)],
        }
        plan = build_native_model_plan(
            None,
            [record],
            include_native_geometry=False,
            project_name="ARCH",
            site_info={
                "location": "DWG import location",
                "latitude_degrees": None,
                "longitude_degrees": None,
            },
        )

        self.assertEqual(plan["project_name"], "ARCH")
        self.assertEqual(plan["site"]["location"], "DWG import location")
        self.assertEqual(len(plan["storeys"]), 1)
        self.assertEqual(plan["storeys"][0]["rooms"][0]["source_name"], "Room 001")
        self.assertEqual(plan["native_elements"], [])

    def test_native_geometry_plan_tessellates_products_with_shared_transform(self) -> None:
        class Product:
            GlobalId = "Wall-GlobalId"
            Name = "North wall"
            Representation = object()
            def id(self): return 11
            def is_a(self, name=None): return "IfcWall" if name is None else name == "IfcWall"

        product = Product()
        inspector = SimpleNamespace(
            project_name="School", ifc_file=SimpleNamespace(by_type=lambda name: [product] if name == "IfcProduct" else []),
            element_to_storey={"Wall-GlobalId": "Level 1"}, unit_scale_to_meters=0.001,
            get_tessellation_settings=lambda: object(),
        )
        record = {
            "name": "Room", "source_storey": "Level 1", "floor_z_m": 0.0, "height_m": 3.0,
            "contour_m": [(1000.0, 2000.0), (3000.0, 2000.0), (3000.0, 4000.0)],
        }
        shape = SimpleNamespace(geometry=SimpleNamespace(
            verts=(1000.0, 2000.0, 3000.0, 2000.0, 2000.0, 3000.0, 1000.0, 3000.0, 3000.0),
            faces=(0, 1, 2),
        ))
        with mock.patch("dialux_ifc_bridge.native_exporter.ifcopenshell.geom.create_shape", return_value=shape):
            plan = build_native_model_plan(
                inspector, [record], geometry_origin_m=(1.0, 2.0, 0.0)
            )
        self.assertEqual(len(plan["native_elements"]), 1)
        mesh = plan["native_elements"][0]
        self.assertEqual(mesh["ifc_global_id"], "Wall-GlobalId")
        self.assertEqual(mesh["ifc_type"], "IfcWall")
        self.assertTrue(mesh["name"].endswith("[Wall-GlobalId]"))
        self.assertLessEqual(len(mesh["name"]), 80)
        self.assertEqual(mesh["triangles"], [[(0.0, 0.0, 3.0), (1.0, 0.0, 3.0), (0.0, 1.0, 3.0)]])

    def test_native_geometry_plan_preserves_per_face_ifc_materials(self) -> None:
        class Product:
            GlobalId = "Window-GlobalId"
            Name = "East glazing"
            Representation = object()

            def id(self): return 111
            def is_a(self, name=None): return "IfcWindow" if name is None else name == "IfcWindow"

        product = Product()
        inspector = SimpleNamespace(
            project_name="School",
            ifc_file=SimpleNamespace(by_type=lambda name: [product] if name == "IfcProduct" else []),
            element_to_storey={"Window-GlobalId": "Level 1"},
            unit_scale_to_meters=1.0,
            get_tessellation_settings=lambda: object(),
        )
        record = {
            "name": "Room",
            "source_storey": "Level 1",
            "floor_z_m": 0.0,
            "height_m": 3.0,
            "contour_m": [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0)],
        }
        styles = [
            SimpleNamespace(
                name="Opaque frame",
                diffuse=SimpleNamespace(components=(0.2, 0.3, 0.4)),
                specular=SimpleNamespace(components=(0.1, 0.1, 0.1)),
                transparency=0.0,
            ),
            SimpleNamespace(
                name="Blue glazing",
                diffuse=SimpleNamespace(components=(0.1, 0.25, 0.8)),
                specular=SimpleNamespace(components=(0.7, 0.7, 0.8)),
                transparency=0.75,
            ),
        ]
        shape = SimpleNamespace(geometry=SimpleNamespace(
            verts=(0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0),
            faces=(0, 1, 2, 0, 2, 3),
            materials=styles,
            material_ids=(0, 1),
        ))
        with mock.patch("dialux_ifc_bridge.native_exporter.ifcopenshell.geom.create_shape", return_value=shape):
            plan = build_native_model_plan(inspector, [record])

        mesh = plan["native_elements"][0]
        self.assertEqual(mesh["triangle_material_ids"], [0, 1])
        self.assertEqual(mesh["materials"][0]["diffuse_rgb"], [0.2, 0.3, 0.4])
        self.assertEqual(mesh["materials"][0]["transparency"], 0.0)
        self.assertEqual(mesh["materials"][1]["diffuse_rgb"], [0.1, 0.25, 0.8])
        self.assertEqual(mesh["materials"][1]["transparency"], 0.75)
        self.assertEqual(sum(mesh["material_triangle_counts"].values()), 2)

    def test_native_geometry_warns_when_curtain_wall_has_no_ifc_representation(self) -> None:
        class Product:
            GlobalId = "Curtain-Wall-Without-Geometry"
            Name = "East curtain wall"
            Representation = None

            def id(self): return 112
            def is_a(self, name=None):
                return "IfcCurtainWall" if name is None else name == "IfcCurtainWall"

        product = Product()
        inspector = SimpleNamespace(
            project_name="School",
            ifc_file=SimpleNamespace(by_type=lambda name: [product] if name == "IfcProduct" else []),
            element_to_storey={"Curtain-Wall-Without-Geometry": "Level 1"},
            unit_scale_to_meters=1.0,
            get_tessellation_settings=lambda: object(),
        )
        record = {
            "name": "Room",
            "source_storey": "Level 1",
            "floor_z_m": 0.0,
            "height_m": 3.0,
            "contour_m": [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0)],
        }

        plan = build_native_model_plan(inspector, [record])

        self.assertEqual(plan["native_elements"], [])
        self.assertTrue(any("no IFC representation" in warning for warning in plan["native_geometry_warnings"]))

    def test_native_geometry_infers_storey_for_unassigned_product(self) -> None:
        class Product:
            GlobalId = "Unassigned-Wall"
            Name = "Unassigned wall"
            Representation = object()

            def id(self): return 12
            def is_a(self, name=None): return "IfcWall" if name is None else name == "IfcWall"

        product = Product()
        inspector = SimpleNamespace(
            project_name="School",
            ifc_file=SimpleNamespace(by_type=lambda name: [product] if name == "IfcProduct" else []),
            element_to_storey={"Unassigned-Wall": "Unassigned"},
            unit_scale_to_meters=1.0,
            get_tessellation_settings=lambda: object(),
        )
        shape = SimpleNamespace(geometry=SimpleNamespace(
            verts=(0.0, 0.0, 3.0, 1.0, 0.0, 3.0, 0.0, 1.0, 3.0),
            faces=(0, 1, 2),
        ))
        records = [
            {
                "name": f"Room {index}",
                "source_storey": name,
                "source_storey_elevation_m": elevation,
                "floor_z_m": elevation,
                "height_m": 3.0,
                "contour_m": [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0)],
            }
            for index, (name, elevation) in enumerate((("Level 1", 0.0), ("Level 2", 3.0)))
        ]
        with mock.patch("dialux_ifc_bridge.native_exporter.ifcopenshell.geom.create_shape", return_value=shape):
            plan = build_native_model_plan(inspector, records)

        self.assertEqual(plan["native_elements"][0]["storey"], "Level 2")
        self.assertEqual(
            plan["native_elements"][0]["storey_assignment_basis"],
            "lowest_geometry_elevation",
        )
        self.assertEqual(
            plan["native_elements"][0]["triangles"],
            [[(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)]],
        )
        self.assertEqual(
            plan["native_elements"][0]["bounds_m"]["min"][2],
            3.0,
        )
        self.assertTrue(any("assigned to 'Level 2'" in warning for warning in plan["native_geometry_warnings"]))

    def test_unassigned_multistory_element_uses_its_lowest_geometry_elevation(self) -> None:
        class Product:
            GlobalId = "Unassigned-Tall-Wall"
            Name = "Tall wall"
            Representation = object()

            def id(self): return 13
            def is_a(self, name=None): return "IfcWall" if name is None else name == "IfcWall"

        product = Product()
        inspector = SimpleNamespace(
            project_name="School",
            ifc_file=SimpleNamespace(by_type=lambda name: [product] if name == "IfcProduct" else []),
            element_to_storey={"Unassigned-Tall-Wall": "Unassigned"},
            unit_scale_to_meters=1.0,
            get_tessellation_settings=lambda: object(),
        )
        shape = SimpleNamespace(geometry=SimpleNamespace(
            verts=(0.0, 0.0, 0.0, 1.0, 0.0, 3.0, 0.0, 1.0, 3.0),
            faces=(0, 1, 2),
        ))
        records = [
            {
                "name": f"Room {index}",
                "source_storey": name,
                "source_storey_elevation_m": elevation,
                "floor_z_m": elevation,
                "height_m": 3.0,
                "contour_m": [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0)],
            }
            for index, (name, elevation) in enumerate((("Level 1", 0.0), ("Level 2", 3.0)))
        ]
        with mock.patch(
            "dialux_ifc_bridge.native_exporter.ifcopenshell.geom.create_shape",
            return_value=shape,
        ):
            plan = build_native_model_plan(inspector, records)

        self.assertEqual(plan["native_elements"][0]["storey"], "Level 1")

    def test_native_geometry_reports_degenerate_tessellation(self) -> None:
        class Product:
            GlobalId = "Degenerate-Wall"
            Name = "Degenerate wall"
            Representation = object()

            def id(self): return 14
            def is_a(self, name=None): return "IfcWall" if name is None else name == "IfcWall"

        product = Product()
        inspector = SimpleNamespace(
            project_name="School",
            ifc_file=SimpleNamespace(by_type=lambda name: [product] if name == "IfcProduct" else []),
            element_to_storey={"Degenerate-Wall": "Level 1"},
            unit_scale_to_meters=1.0,
            get_tessellation_settings=lambda: object(),
        )
        shape = SimpleNamespace(geometry=SimpleNamespace(
            verts=(0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 2.0, 0.0, 0.0),
            faces=(0, 1, 2),
        ))
        record = {
            "name": "Room",
            "source_storey": "Level 1",
            "floor_z_m": 0.0,
            "height_m": 3.0,
            "contour_m": [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0)],
        }
        with mock.patch(
            "dialux_ifc_bridge.native_exporter.ifcopenshell.geom.create_shape",
            return_value=shape,
        ):
            plan = build_native_model_plan(inspector, [record])

        self.assertEqual(plan["native_elements"], [])
        self.assertTrue(any("degenerate triangle" in warning for warning in plan["native_geometry_warnings"]))

    def test_native_storey_height_uses_median_when_no_upper_level_is_selected(self) -> None:
        inspector = SimpleNamespace(project_name="School")
        records = [
            {
                "name": name,
                "source_storey": "Level 1",
                "source_storey_elevation_m": 0.0,
                "floor_z_m": 0.0,
                "height_m": height,
                "contour_m": [(x, 0.0), (x + 2.0, 0.0), (x + 2.0, 2.0)],
            }
            for name, height, x in (("Short room", 2.8, 0.0), ("Tall room", 4.2, 3.0))
        ]

        plan = build_native_model_plan(inspector, records)

        self.assertEqual(plan["storeys"][0]["height_m"], 3.5)
        self.assertEqual(plan["storeys"][0]["height_basis"], "median_room_geometry")
        self.assertEqual(
            [room["height_m"] for room in plan["storeys"][0]["rooms"]],
            [2.8, 4.2],
        )

    def test_native_host_requires_a_bundled_dotnet_runtime(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            host = Path(directory) / "DialuxIfcNativeHost.exe"
            runtime_config = host.with_name("DialuxIfcNativeHost.runtimeconfig.json")
            runtime_config.write_text(
                json.dumps({"runtimeOptions": {"includedFrameworks": [{"name": "Microsoft.NETCore.App"}]}}),
                encoding="utf-8",
            )
            for name in ("coreclr.dll", "hostfxr.dll", "hostpolicy.dll"):
                (Path(directory) / name).touch()
            self.assertTrue(DialuxNativeProjectExporter._is_self_contained_native_host(host))

            runtime_config.write_text(
                json.dumps({"runtimeOptions": {"frameworks": [{"name": "Microsoft.NETCore.App"}]}}),
                encoding="utf-8",
            )
            self.assertFalse(DialuxNativeProjectExporter._is_self_contained_native_host(host))

    def test_reads_ifc_site_geolocation_and_converts_dms_to_degrees(self) -> None:
        site = SimpleNamespace(
            Name="Example project site",
            RefLatitude=(40, 42, 46, 800000),
            RefLongitude=(-74, -0, -21, -600000),
        )
        inspector = SimpleNamespace(
            project_name="School",
            ifc_file=SimpleNamespace(by_type=lambda name: [site] if name == "IfcSite" else []),
        )
        record = {
            "name": "Room",
            "source_storey": "Level 1",
            "floor_z_m": 0.0,
            "height_m": 3.0,
            "contour_m": [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0)],
        }
        plan = build_native_model_plan(inspector, [record])
        self.assertEqual(plan["site"]["location"], "Example project site")
        self.assertAlmostEqual(plan["site"]["latitude_degrees"], 40.713)
        self.assertAlmostEqual(plan["site"]["longitude_degrees"], -74.006)

    def test_native_room_plan_preserves_ifc_identity_and_geometry_warnings(self) -> None:
        inspector = SimpleNamespace(project_name="School")
        warning = "Body floor and IFC FootPrint disagree with the source storey."
        record = {
            "ifc_global_id": "2Yy123",
            "name": "Room",
            "source_storey": "Volume Modeling Reference 2",
            "floor_z_m": 3.9624,
            "height_m": 3.0,
            "contour_m": [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0)],
            "geometry_diagnostics": {
                "selected_contour_source": "body_floor_mesh",
                "warnings": [warning],
            },
        }
        plan = build_native_model_plan(inspector, [record])
        room = plan["storeys"][0]["rooms"][0]
        self.assertEqual(room["ifc_global_id"], "2Yy123")
        self.assertEqual(room["source_ifc_storey"], "Volume Modeling Reference 2")
        self.assertEqual(plan["geometry_warnings"], [warning])

    def test_native_room_audit_names_are_unique_in_native_creation_order(self) -> None:
        inspector = SimpleNamespace(project_name="School")
        records = [
            {
                "ifc_global_id": "Room-A",
                "name": "Room",
                "source_storey": "Level 1",
                "floor_z_m": 0.0,
                "height_m": 3.0,
                "contour_m": [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)],
            },
            {
                "ifc_global_id": "Room-B",
                "name": "room",
                "source_storey": "Level 2",
                "floor_z_m": 4.0,
                "height_m": 3.0,
                "contour_m": [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)],
            },
        ]
        plan = build_native_model_plan(inspector, records)
        planned_names = [
            room["name"]
            for storey in plan["storeys"]
            for room in storey["rooms"]
        ]
        self.assertEqual(planned_names, ["Room", "room (2)"])

    def test_native_room_audit_writes_global_ids_transform_and_warnings(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            audit_path = Path(directory) / "model_room_audit.json"
            inspector = SimpleNamespace(
                file_path="school.ifc",
                schema="IFC2X3",
            )
            plan = {
                "coordinate_transform": {"origin_basis": "selected_room_bounds_center"},
                "geometry_warnings": ["Review source footprint."],
                "storeys": [
                    {
                        "name": "Level 1",
                        "rooms": [
                            {
                                "ifc_global_id": "2Yy123",
                                "source_name": "Room",
                                "source_ifc_storey": "Level 1",
                                "name": "Room",
                                "floor_z_m": 0.0,
                                "height_m": 3.0,
                                "geometry_diagnostics": {"warnings": ["Review source footprint."]},
                                "contour": [[0.0, 0.0], [2.0, 0.0], [2.0, 2.0]],
                            }
                        ],
                    }
                ],
            }
            verified_storeys = [{"name": "Level 1", "rooms": ["Room"]}]
            DialuxNativeProjectExporter._write_room_audit(
                audit_path,
                inspector,
                Path(directory) / "model.evo",
                plan,
                verified_storeys,
            )
            audit = json.loads(audit_path.read_text(encoding="utf-8"))
        self.assertEqual(audit["rooms"][0]["ifc_global_id"], "2Yy123")
        self.assertEqual(audit["rooms"][0]["native_storey"], "Level 1")
        self.assertEqual(audit["geometry_warnings"], ["Review source footprint."])
        self.assertEqual(audit["coordinate_transform"]["origin_basis"], "selected_room_bounds_center")

    def test_rejects_invalid_ifc_site_geolocation(self) -> None:
        with self.assertRaisesRegex(ValueError, "valid geographic range"):
            _compound_angle_to_degrees((91, 0, 0, 0), "latitude")

    @mock.patch("dialux_ifc_bridge.dialux_bridge.launch_dialux")
    @mock.patch("dialux_ifc_bridge.dialux_bridge.is_dialux_process_running")
    @mock.patch("dialux_ifc_bridge.dialux_bridge.activate_dialux")
    @mock.patch("dialux_ifc_bridge.dialux_bridge.copy_files_to_clipboard", return_value=True)
    def test_package_clipboard_handoff_does_not_activate_or_launch_dialux(
        self,
        copy_files: mock.Mock,
        activate: mock.Mock,
        process_running: mock.Mock,
        launch: mock.Mock,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            obj_path = Path(directory) / "model.obj"
            obj_path.write_text("test", encoding="utf-8")
            result = send_to_dialux(str(obj_path), activate=False)
        self.assertTrue(result["copied"])
        self.assertFalse(result["dialux_activated"])
        self.assertFalse(result["dialux_launched"])
        copy_files.assert_called_once()
        activate.assert_not_called()
        process_running.assert_not_called()
        launch.assert_not_called()

    def test_preserves_storey_elevations_and_rebases_room_contours(self) -> None:
        inspector = SimpleNamespace(project_name="School")
        records = [
            {
                "name": "Room 1",
                "source_storey": "Level 1",
                "source_storey_elevation_m": 0.0,
                "floor_z_m": 0.0,
                "height_m": 3.0,
                "contour_m": [(10.0, 20.0), (12.0, 20.0), (12.0, 23.0)],
            },
            {
                "name": "Room 2",
                "source_storey": "Level 2",
                "source_storey_elevation_m": 4.2,
                "floor_z_m": 4.2,
                "height_m": 2.8,
                "contour_m": [(10.0, 20.0), (13.0, 20.0), (13.0, 24.0)],
            },
        ]
        plan = build_native_model_plan(
            inspector,
            records,
            geometry_origin_m=(3.0, 5.0, 1.2),
            workplane_m=0.8,
        )
        self.assertEqual(plan["project_name"], "School")
        self.assertEqual([storey["name"] for storey in plan["storeys"]], ["Level 1", "Level 2"])
        self.assertAlmostEqual(plan["storeys"][0]["elevation_m"], -1.2)
        self.assertAlmostEqual(plan["storeys"][1]["elevation_m"], 3.0)
        self.assertEqual(plan["storeys"][1]["rooms"][0]["contour"][0], [7.0, 15.0])
        self.assertEqual(plan["storeys"][0]["height_m"], 4.2)
        self.assertEqual(plan["storeys"][0]["height_basis"], "next_selected_storey_floor")
        self.assertEqual(plan["storeys"][1]["height_m"], 2.8)
        self.assertEqual(plan["storeys"][1]["height_basis"], "median_room_geometry")
        self.assertEqual(plan["workplane_m"], 0.8)

    def test_building_outline_uses_the_same_coordinate_transform_as_rooms(self) -> None:
        record = {
            "name": "Room 1",
            "source_storey": "Level 1",
            "source_storey_elevation_m": 0.0,
            "floor_z_m": 0.0,
            "height_m": 3.0,
            "contour_m": [(10.0, 20.0), (12.0, 20.0), (12.0, 23.0)],
        }
        plan = build_native_model_plan(
            None,
            [record],
            geometry_origin_m=(3.0, 5.0, 0.0),
            include_native_geometry=False,
            building_contour_m=[(10.0, 20.0), (13.0, 20.0), (13.0, 24.0)],
        )
        self.assertEqual(
            plan["building_contour"],
            [[7.0, 15.0], [10.0, 15.0], [10.0, 19.0]],
        )

    def test_rejects_rooms_without_storey_assignment(self) -> None:
        inspector = SimpleNamespace(project_name="School")
        record = {
            "name": "Unassigned room",
            "source_storey": "Unassigned",
            "floor_z_m": 0.0,
            "height_m": 3.0,
            "contour_m": [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0)],
        }
        with self.assertRaisesRegex(ValueError, "no IFC storey assignment"):
            build_native_model_plan(inspector, [record])

    def test_infers_missing_storey_elevation_from_room_floor(self) -> None:
        inspector = SimpleNamespace(project_name="School")
        record = {
            "name": "Room",
            "source_storey": "Level 1",
            "source_storey_elevation_m": None,
            "floor_z_m": 1.25,
            "height_m": 3.0,
            "contour_m": [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0)],
        }
        plan = build_native_model_plan(inspector, [record])
        self.assertAlmostEqual(plan["storeys"][0]["elevation_m"], 1.25)

    def test_room_floor_geometry_takes_precedence_over_mismatched_ifc_elevation(self) -> None:
        inspector = SimpleNamespace(project_name="School")
        record = {
            "name": "Room",
            "source_storey": "Level 1",
            "source_storey_elevation_m": 0.0,
            "floor_z_m": 0.25,
            "height_m": 3.0,
            "contour_m": [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0)],
        }
        plan = build_native_model_plan(inspector, [record])
        self.assertAlmostEqual(plan["storeys"][0]["elevation_m"], 0.25)
        self.assertAlmostEqual(plan["storeys"][0]["source_elevation_m"], 0.0)

    def test_merges_misassigned_room_into_unique_matching_storey(self) -> None:
        inspector = SimpleNamespace(project_name="School")
        records = [
            {
                "name": "Level 2 room",
                "source_storey": "Level 2",
                "source_storey_elevation_m": 3.9624,
                "floor_z_m": 3.9624,
                "height_m": 3.0,
                "contour_m": [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0)],
            },
            {
                "name": "Reference-level room",
                "source_storey": "Volume Modeling Reference 2",
                "source_storey_elevation_m": 9.652,
                "floor_z_m": 3.9624,
                "height_m": 3.0,
                "contour_m": [(3.0, 0.0), (5.0, 0.0), (5.0, 2.0)],
            },
        ]
        plan = build_native_model_plan(inspector, records)
        self.assertEqual(len(plan["storeys"]), 1)
        self.assertEqual(plan["storeys"][0]["name"], "Level 2")
        self.assertEqual(
            {room["name"] for room in plan["storeys"][0]["rooms"]},
            {"Level 2 room", "Reference-level room"},
        )

    def test_rejects_rooms_with_incompatible_floor_elevations_on_one_storey(self) -> None:
        inspector = SimpleNamespace(project_name="School")
        records = [
            {
                "name": f"Room {index}",
                "source_storey": "Level 1",
                "source_storey_elevation_m": 0.0,
                "floor_z_m": floor_z,
                "height_m": 3.0,
                "contour_m": [(index * 3.0, 0.0), (index * 3.0 + 2.0, 0.0), (index * 3.0 + 2.0, 2.0)],
            }
            for index, floor_z in enumerate((0.0, 0.1))
        ]
        with self.assertRaisesRegex(ValueError, "vary by more than 2 cm"):
            build_native_model_plan(inspector, records)

    def test_native_readback_requires_site_location_for_construction_mode(self) -> None:
        plan = {
            "storeys": [
                {"name": "Level 1", "elevation_m": 0.0, "rooms": [{"name": "Room"}]},
            ],
        }
        readback = {
            "buildings": [
                {"storeys": [{"name": "Level 1", "elevation_m": 0.0, "rooms": ["Room"]}]},
            ],
        }
        with self.assertRaisesRegex(RuntimeError, "no site location"):
            DialuxNativeProjectExporter._verify_readback(plan, readback)

    def test_native_readback_requires_a_boundary_contour_for_every_room(self) -> None:
        plan = {
            "site": {"location": "Test site", "latitude_degrees": None, "longitude_degrees": None},
            "storeys": [{
                "name": "Level 1", "elevation_m": 0.0, "height_m": 3.0,
                "height_basis": "median_room_geometry", "source_elevation_m": 0.0,
                "elevation_basis": "room geometry", "rooms": [{"name": "Room A"}, {"name": "Room B"}],
            }],
        }
        readback = {
            "location": "Test site", "buildings": [{"storeys": [{
                "name": "Level 1", "elevation_m": 0.0, "height_m": 3.0, "rooms": ["Room A", "Room B"],
                "room_floor_elevations_m": [0.0, 0.0],
                "storey_elements": [{"contour_count": 2, "associated_space_count": 2}],
            }]}],
        }
        verified = DialuxNativeProjectExporter._verify_readback(plan, readback)
        self.assertEqual(len(verified), 1)
        self.assertEqual(verified[0]["storey_elements"][0]["associated_space_count"], 2)

        readback["buildings"][0]["storeys"][0]["height_m"] = 2.5
        with self.assertRaisesRegex(RuntimeError, "reloaded at height"):
            DialuxNativeProjectExporter._verify_readback(plan, readback)
        readback["buildings"][0]["storeys"][0]["height_m"] = 3.0
        readback["buildings"][0]["storeys"][0]["storey_elements"][0]["associated_space_count"] = 1
        with self.assertRaisesRegex(RuntimeError, "native room-boundary contours"):
            DialuxNativeProjectExporter._verify_readback(plan, readback)

    def test_native_readback_requires_embedded_cad_and_exterior_floor_slab(self) -> None:
        plan = {
            "site": {"location": "CAD import location", "latitude_degrees": None, "longitude_degrees": None},
            "building_contour": [[0.0, 0.0], [10.0, 0.0], [10.0, 8.0]],
            "source_drawing": {"file_name": "plan.dwg", "scale_factor": 0.1},
            "storeys": [{
                "name": "Ground Floor", "elevation_m": 0.0, "height_m": 3.0,
                "source_elevation_m": 0.0, "elevation_basis": "room geometry",
                "height_basis": "median_room_geometry",
                "rooms": [{"name": "Room A"}],
            }],
        }
        storey = {
            "name": "Ground Floor", "elevation_m": 0.0, "height_m": 3.0,
            "rooms": ["Room A"], "room_floor_elevations_m": [0.0],
            "storey_elements": [{"contour_count": 1, "associated_space_count": 1}],
            "drawings": [{
                "file_name": "plan.dwg",
                "scale_factor": 0.1,
                "saved_in_project": True,
            }],
        }
        readback = {
            "location": "CAD import location",
            "native_counts": {"floor_slab_count": 1},
            "buildings": [{"storeys": [storey]}],
        }
        self.assertEqual(len(DialuxNativeProjectExporter._verify_readback(plan, readback)), 1)

        storey["drawings"][0]["saved_in_project"] = False
        with self.assertRaisesRegex(RuntimeError, "did not embed the original CAD drawing"):
            DialuxNativeProjectExporter._verify_readback(plan, readback)
        storey["drawings"][0]["saved_in_project"] = True
        storey["drawings"][0]["scale_factor"] = 1.0
        with self.assertRaisesRegex(RuntimeError, "different scale"):
            DialuxNativeProjectExporter._verify_readback(plan, readback)
        storey["drawings"][0]["scale_factor"] = 0.1
        readback["native_counts"]["floor_slab_count"] = 0
        with self.assertRaisesRegex(RuntimeError, "no native floor slab"):
            DialuxNativeProjectExporter._verify_readback(plan, readback)

    def test_native_readback_requires_each_requested_ifc_mesh(self) -> None:
        plan = {
            "site": {"location": "Test site", "latitude_degrees": None, "longitude_degrees": None},
            "native_elements": [{
                "storey": "Level 1",
                "name": "IfcWall: Wall [Wall-GlobalId]",
                "triangle_count": 2,
                "bounds_m": {"min": [0.0, 0.0, 0.0], "max": [1.0, 1.0, 1.0]},
            }],
            "storeys": [{"name": "Level 1", "elevation_m": 0.0, "height_m": 3.0,
                         "height_basis": "median_room_geometry", "source_elevation_m": 0.0,
                         "elevation_basis": "room geometry", "rooms": [{"name": "Room A"}]}],
        }
        storey = {
            "name": "Level 1", "elevation_m": 0.0, "height_m": 3.0, "rooms": ["Room A"],
            "room_floor_elevations_m": [0.0],
            "storey_elements": [{"contour_count": 1, "associated_space_count": 1}],
            "contained_elements": [{
                "name": "IfcWall: Wall [Wall-GlobalId]",
                "is_generic_geometry": True,
                "triangle_count": 2,
                "world_bounds_m": {"min": [0.0, 0.0, 0.0], "max": [1.0, 1.0, 1.0]},
                "materials": [{
                    "name": "IFC_Wall_Probe",
                    "triangle_count": 2,
                    "transparency": 0.0,
                }],
            }],
        }
        readback = {"location": "Test site", "buildings": [{"storeys": [storey]}]}
        self.assertEqual(len(DialuxNativeProjectExporter._verify_readback(plan, readback)), 1)
        plan["native_elements"][0]["material_triangle_counts"] = {"IFC_Wall_Probe": 2}
        plan["native_elements"][0]["materials"] = [{
            "name": "IFC_Wall_Probe",
            "transparency": 0.0,
        }]
        storey["contained_elements"][0]["materials"][0]["transparency"] = 0.0
        self.assertEqual(len(DialuxNativeProjectExporter._verify_readback(plan, readback)), 1)
        storey["contained_elements"][0]["materials"][0]["transparency"] = 0.5
        with self.assertRaisesRegex(RuntimeError, "did not preserve transparency"):
            DialuxNativeProjectExporter._verify_readback(plan, readback)
        storey["contained_elements"][0]["materials"][0]["transparency"] = 0.0
        storey["contained_elements"][0]["materials"][0]["triangle_count"] = 1
        with self.assertRaisesRegex(RuntimeError, "triangles with material"):
            DialuxNativeProjectExporter._verify_readback(plan, readback)
        storey["contained_elements"][0]["materials"][0]["triangle_count"] = 2
        storey["contained_elements"][0]["triangle_count"] = 1
        with self.assertRaisesRegex(RuntimeError, "reloaded with 1 triangles"):
            DialuxNativeProjectExporter._verify_readback(plan, readback)
        storey["contained_elements"][0]["triangle_count"] = 2
        storey["contained_elements"][0]["world_bounds_m"]["max"][2] = 0.5
        with self.assertRaisesRegex(RuntimeError, "incorrect world-space max bounds"):
            DialuxNativeProjectExporter._verify_readback(plan, readback)
        storey["contained_elements"][0]["world_bounds_m"]["max"][2] = 1.0
        storey["contained_elements"] = [{
            "name": "IfcWall: Another wall [Other-GlobalId]",
            "is_generic_geometry": True,
        }]
        with self.assertRaisesRegex(RuntimeError, "missing 1 native IFC mesh"):
            DialuxNativeProjectExporter._verify_readback(plan, readback)
        storey["contained_elements"] = []
        with self.assertRaisesRegex(RuntimeError, "native IFC mesh elements"):
            DialuxNativeProjectExporter._verify_readback(plan, readback)


class ObjExporterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.ifc_path = os.path.join(self.temp_dir.name, "minimal_mm.ifc")
        create_minimal_ifc(self.ifc_path)
        self.inspector = IfcModelInspector(self.ifc_path).load()
        self.output_path = os.path.join(self.temp_dir.name, "model.obj")
        self.shape = SimpleNamespace(
            geometry=SimpleNamespace(
                verts=(1000.0, 2000.0, 3000.0, 2000.0, 2000.0, 3000.0, 1000.0, 3000.0, 3000.0),
                faces=(0, 1, 2),
            )
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    @mock.patch("dialux_ifc_bridge.obj_exporter.ifcopenshell.geom.create_shape")
    def test_exports_meter_scaled_mesh_and_room_metadata(self, create_shape: mock.Mock) -> None:
        create_shape.return_value = self.shape
        result = DialuxObjExporter(self.inspector).export(self.output_path, include_spaces=True)
        self.assertEqual(result["total_vertices"], 6)
        self.assertEqual(result["total_faces"], 2)
        self.assertAlmostEqual(result["effective_scale"], 0.001)
        self.assertEqual(result["origin_offset_m"], [1.0, 2.0, 3.0])

        obj_text = Path(result["obj_path"]).read_text(encoding="utf-8")
        self.assertIn("v 0 0 0\n", obj_text)
        self.assertIn("v 1 0 0\n", obj_text)
        self.assertIn("mtllib model.mtl", obj_text)
        self.assertIn("o IfcSpace_Room_101_", obj_text)
        self.assertTrue(Path(result["mtl_path"]).is_file())
        self.assertTrue(Path(result["rooms_path"]).is_file())

        metadata = json.loads(Path(result["metadata_path"]).read_text(encoding="utf-8"))
        self.assertAlmostEqual(metadata["source_to_meters"], 0.001)
        self.assertEqual(metadata["coordinate_transform"]["origin_basis"], "first_exported_geometry_vertex")
        self.assertEqual(metadata["geometry"]["bounds_min"], [0.0, 0.0, 0.0])
        self.assertEqual(metadata["geometry"]["bounds_max"], [1.0, 1.0, 0.0])
        self.assertEqual(result["geometry_bounds"]["unit"], "metres")
        self.assertEqual(metadata["space_boundaries"][0]["space_id"], "0000000000000000000004")
        self.assertEqual(metadata["exported_elements"][0]["property_sets"], {})
        with open(result["rooms_path"], encoding="utf-8-sig", newline="") as rooms_file:
            rooms = list(csv.DictReader(rooms_file))
        self.assertEqual(len(rooms), 1)
        self.assertEqual(rooms[0]["name"], "Room 101")
        self.assertEqual(rooms[0]["boundary_count"], "1")

    @mock.patch("dialux_ifc_bridge.obj_exporter.ifcopenshell.geom.create_shape")
    def test_space_volumes_are_not_added_to_obj_by_default(self, create_shape: mock.Mock) -> None:
        create_shape.return_value = self.shape
        result = DialuxObjExporter(self.inspector).export(self.output_path)
        self.assertEqual(result["total_faces"], 1)
        metadata = json.loads(Path(result["metadata_path"]).read_text(encoding="utf-8"))
        self.assertEqual([item["ifc_type"] for item in metadata["exported_elements"]], ["IfcWall"])
        self.assertEqual([item["ifc_type"] for item in metadata["rooms"]], ["IfcSpace"])
        with open(result["rooms_path"], encoding="utf-8-sig", newline="") as rooms_file:
            self.assertEqual(len(list(csv.DictReader(rooms_file))), 1)

    @mock.patch("dialux_ifc_bridge.obj_exporter.ifcopenshell.geom.create_shape")
    def test_ifc_surface_styles_are_written_and_bound_per_face(self, create_shape: mock.Mock) -> None:
        styles = [
            SimpleNamespace(
                name="Concrete",
                diffuse=SimpleNamespace(components=(0.2, 0.3, 0.4)),
                specular=SimpleNamespace(components=(0.1, 0.1, 0.1)),
                transparency=0.0,
            ),
            SimpleNamespace(
                name="Blue glazing",
                diffuse=SimpleNamespace(components=(0.1, 0.25, 0.8)),
                specular=SimpleNamespace(components=(0.7, 0.7, 0.8)),
                transparency=0.35,
            ),
        ]
        create_shape.return_value = SimpleNamespace(
            geometry=SimpleNamespace(
                verts=(0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0),
                faces=(0, 1, 2, 0, 2, 3),
                materials=styles,
                material_ids=(0, 1),
            )
        )
        result = DialuxObjExporter(self.inspector).export(
            self.output_path,
            selected_categories=["IfcWall"],
        )
        obj_text = Path(result["obj_path"]).read_text(encoding="utf-8")
        material_switches = [line for line in obj_text.splitlines() if line.startswith("usemtl ")]
        self.assertEqual(len(material_switches), 2)
        self.assertIn("IFC_Concrete_334C66_100", material_switches[0])
        self.assertIn("IFC_Blue_glazing_1A40CC_65", material_switches[1])

        mtl_text = Path(result["mtl_path"]).read_text(encoding="utf-8")
        self.assertIn("Kd 0.2000 0.3000 0.4000", mtl_text)
        self.assertIn("Kd 0.1000 0.2500 0.8000", mtl_text)
        self.assertIn("d 0.6500", mtl_text)

    @mock.patch("dialux_ifc_bridge.obj_exporter.ifcopenshell.geom.create_shape")
    def test_space_toggle_excludes_room_geometry_and_schedule_rows(self, create_shape: mock.Mock) -> None:
        create_shape.return_value = self.shape
        result = DialuxObjExporter(self.inspector).export(
            self.output_path,
            include_spaces=False,
        )
        self.assertEqual(result["total_faces"], 1)
        metadata = json.loads(Path(result["metadata_path"]).read_text(encoding="utf-8"))
        self.assertEqual([item["ifc_type"] for item in metadata["exported_elements"]], ["IfcWall"])
        self.assertEqual([item["ifc_type"] for item in metadata["rooms"]], ["IfcSpace"])
        with open(result["rooms_path"], encoding="utf-8-sig", newline="") as rooms_file:
            self.assertEqual(len(list(csv.DictReader(rooms_file))), 1)

    @mock.patch("dialux_ifc_bridge.obj_exporter.ifcopenshell.geom.create_shape")
    def test_cancellation_leaves_no_partial_output(self, create_shape: mock.Mock) -> None:
        create_shape.return_value = self.shape
        cancel_event = threading.Event()
        cancel_event.set()
        with self.assertRaises(InterruptedError):
            DialuxObjExporter(self.inspector).export(
                self.output_path,
                cancel_event=cancel_event,
            )
        self.assertFalse(os.path.exists(self.output_path))
        self.assertFalse(os.path.exists(os.path.join(self.temp_dir.name, "model.mtl")))

    def test_rejects_non_positive_scale(self) -> None:
        with self.assertRaises(ValueError):
            DialuxObjExporter(self.inspector).export(self.output_path, scale_factor=0)


class DialuxDetectionTests(unittest.TestCase):
    def test_detection_is_safe_without_windows_registry(self) -> None:
        with mock.patch("dialux_ifc_bridge.dialux_bridge.os.name", "posix"):
            self.assertIsNone(find_dialux_executable())


if __name__ == "__main__":
    unittest.main()
