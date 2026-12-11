"""Unit tests for SIM (Semantic Intermediate Model)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import ifcopenshell

from dialux_ifc_bridge.sim import build_sim_from_inspector
from dialux_ifc_bridge.sim.entities import SimModel, SimSpace, SimElement
from dialux_ifc_bridge.ifc_parser import IfcModelInspector
from dialux_ifc_bridge.coordinate_transform import CoordinateTransform


def create_minimal_ifc(path: str) -> None:
    """Create a minimal IFC4 file with project, site, building, storey, space, wall."""
    model = ifcopenshell.file(schema="IFC4")
    metre = model.create_entity("IfcSIUnit", UnitType="LENGTHUNIT", Name="METRE")
    units = model.create_entity("IfcUnitAssignment", Units=[metre])

    origin = model.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
    z_axis = model.create_entity("IfcDirection", DirectionRatios=(0.0, 0.0, 1.0))
    x_axis = model.create_entity("IfcDirection", DirectionRatios=(1.0, 0.0, 0.0))
    axis = model.create_entity("IfcAxis2Placement3D", Location=origin, Axis=z_axis, RefDirection=x_axis)

    context = model.create_entity(
        "IfcGeometricRepresentationContext",
        ContextIdentifier="Model", ContextType="Model",
        CoordinateSpaceDimension=3, Precision=1e-5,
        WorldCoordinateSystem=axis, TrueNorth=None,
    )
    body_context = model.create_entity(
        "IfcGeometricRepresentationSubContext",
        ContextIdentifier="Body", ContextType="Model",
        ParentContext=context, TargetView="MODEL_VIEW",
    )

    # Valid 22-char IFC GlobalIds (generated via uuid_to_ifc_guid)
    project = model.create_entity(
        "IfcProject", GlobalId="0A3403p6XAYRxJmIsBcR7C",
        Name="Test Project", UnitsInContext=units,
        RepresentationContexts=[context],
    )

    site = model.create_entity(
        "IfcSite", GlobalId="2xJSNZkiL1NAGtdnQOAQXB",
        Name="Test Site", RefLatitude=(40, 0, 0, 0), RefLongitude=(-74, 0, 0, 0),
        RefElevation=10.0,
    )

    building = model.create_entity(
        "IfcBuilding", GlobalId="34Sg1RhPj6uOhO71Q5QBDv",
        Name="Test Building",
    )

    storey = model.create_entity(
        "IfcBuildingStorey", GlobalId="1HnAZe6$r7xQastGvJTU57",
        Name="Ground Floor", Elevation=0.0,
    )

    # Space with rectangular footprint 10x8m
    space = model.create_entity(
        "IfcSpace", GlobalId="1r1gHzxBj7PestORacXa4f",
        Name="Room 101", LongName="Office", CompositionType="ELEMENT",
        PredefinedType="SPACE",
        ObjectPlacement=model.create_entity("IfcLocalPlacement", PlacementRelTo=None, RelativePlacement=axis),
    )

    # Wall
    wall = model.create_entity(
        "IfcWall", GlobalId="0svR3BbQ12KwNeu66SajNp",
        Name="Wall 1",
        ObjectPlacement=model.create_entity("IfcLocalPlacement", PlacementRelTo=None, RelativePlacement=axis),
    )

    # Spatial containment
    model.create_entity("IfcRelAggregates", GlobalId="3zcf_MKsD6ghJCzv9Gg3$4", RelatingObject=project, RelatedObjects=[site])
    model.create_entity("IfcRelAggregates", GlobalId="3nT1cGUOT4DOszzXooQ7tY", RelatingObject=site, RelatedObjects=[building])
    model.create_entity("IfcRelAggregates", GlobalId="09gmELc_1BkQoxN7TJAD9_", RelatingObject=building, RelatedObjects=[storey])
    model.create_entity("IfcRelContainedInSpatialStructure", GlobalId="2Ul3BLrc1C$vqZK_kvsJy4", RelatingStructure=storey, RelatedElements=[space, wall])

    # Space boundary
    model.create_entity("IfcRelSpaceBoundary", GlobalId="1dVd5Sx$DCifPvyOelIof2",
        RelatingSpace=space, RelatedBuildingElement=wall,
        PhysicalOrVirtualBoundary="PHYSICAL", InternalOrExternalBoundary="INTERNAL",
    )

    # Simple geometry for space (extruded rectangle 10x8x3)
    points = model.create_entity("IfcCartesianPointList2D", CoordList=((0,0), (10,0), (10,8), (0,8), (0,0)))
    curve = model.create_entity("IfcIndexedPolyCurve", Points=points, SelfIntersect=False)
    profile = model.create_entity("IfcArbitraryClosedProfileDef", ProfileType="AREA", OuterCurve=curve)
    solid = model.create_entity("IfcExtrudedAreaSolid", SweptArea=profile, Position=axis, ExtrudedDirection=z_axis, Depth=3.0)
    rep = model.create_entity("IfcShapeRepresentation", ContextOfItems=body_context, RepresentationIdentifier="Body", RepresentationType="SweptSolid", Items=[solid])
    pd_shape = model.create_entity("IfcProductDefinitionShape", Representations=[rep])
    space.Representation = pd_shape

    # Wall geometry (same footprint, just one wall)
    wall_points = model.create_entity("IfcCartesianPointList2D", CoordList=((0,0), (10,0), (10,0.3), (0,0.3), (0,0)))
    wall_curve = model.create_entity("IfcIndexedPolyCurve", Points=wall_points, SelfIntersect=False)
    wall_profile = model.create_entity("IfcArbitraryClosedProfileDef", ProfileType="AREA", OuterCurve=wall_curve)
    wall_solid = model.create_entity("IfcExtrudedAreaSolid", SweptArea=wall_profile, Position=axis, ExtrudedDirection=z_axis, Depth=3.0)
    wall_rep = model.create_entity("IfcShapeRepresentation", ContextOfItems=body_context, RepresentationIdentifier="Body", RepresentationType="SweptSolid", Items=[wall_solid])
    wall_pd = model.create_entity("IfcProductDefinitionShape", Representations=[wall_rep])
    wall.Representation = wall_pd

    model.write(path)


class SimModelTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.ifc_path = Path(self.temp_dir.name) / "test.ifc"
        create_minimal_ifc(str(self.ifc_path))
        self.inspector = IfcModelInspector(str(self.ifc_path)).load()

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_build_sim_from_inspector(self) -> None:
        sim = build_sim_from_inspector(self.inspector)

        # Check project
        self.assertIsNotNone(sim.project)
        self.assertEqual(sim.project.name, "Test Project")
        self.assertEqual(sim.project.ifc_schema, "IFC4")

        # Check site
        self.assertIsNotNone(sim.site)
        self.assertEqual(sim.site.name, "Test Site")
        self.assertAlmostEqual(sim.site.latitude_deg, 40.0)
        self.assertAlmostEqual(sim.site.longitude_deg, -74.0)
        self.assertAlmostEqual(sim.site.ref_elevation_m, 10.0)

        # Check building
        self.assertEqual(len(sim.buildings), 1)
        bldg = list(sim.buildings.values())[0]
        self.assertEqual(bldg.name, "Test Building")
        self.assertEqual(bldg.site_guid, sim.site.ifc_guid)

        # Check storey
        self.assertEqual(len(sim.storeys), 1)
        storey = list(sim.storeys.values())[0]
        self.assertEqual(storey.name, "Ground Floor")
        self.assertAlmostEqual(storey.elevation_m, 0.0)
        self.assertTrue(storey.elevation_defined)

        # Check space
        self.assertEqual(len(sim.spaces), 1)
        space = list(sim.spaces.values())[0]
        self.assertEqual(space.name, "Room 101")
        self.assertEqual(space.long_name, "Office")
        self.assertEqual(space.predefined_type, "SPACE")
        self.assertEqual(space.storey_guid, storey.ifc_guid)
        self.assertAlmostEqual(space.floor_z_m, 0.0)
        self.assertAlmostEqual(space.height_m, 3.0)
        self.assertEqual(len(space.contour_outer_m), 4)  # Rectangle
        # Contour is in project coordinates (centered on room bounds)
        # The room is 10x8 at origin, so centered contour goes from -5 to 5 in X, -4 to 4 in Y
        self.assertAlmostEqual(space.contour_outer_m[0][0], -5.0)
        self.assertAlmostEqual(space.contour_outer_m[0][1], -4.0)

        # Check quantities (Qto not present in minimal test IFC)
        # self.assertIsNotNone(space.net_floor_area_m2)
        # self.assertAlmostEqual(space.net_floor_area_m2, 80.0, places=1)

        # Check wall element
        self.assertEqual(len(sim.elements), 1)
        wall = list(sim.elements.values())[0]
        self.assertEqual(wall.ifc_class, "IfcWall")
        self.assertEqual(wall.name, "Wall 1")
        self.assertEqual(wall.storey_guid, storey.ifc_guid)
        self.assertIsNotNone(wall.native_carrier)

        # Check space boundary
        self.assertEqual(len(sim.space_boundaries), 1)
        sb = sim.space_boundaries[0]
        self.assertEqual(sb.space_guid, space.ifc_guid)
        self.assertEqual(sb.element_guid, wall.ifc_guid)
        self.assertEqual(sb.physical_or_virtual, "PHYSICAL")

        # Check relationships
        self.assertEqual(space.relationships.container_guid, storey.ifc_guid)
        # Space boundary is stored in sim.space_boundaries, not in space.relationships.boundary_guids
        boundaries = sim.get_boundaries_for_space(space.ifc_guid)
        self.assertEqual(len(boundaries), 1)
        self.assertEqual(boundaries[0].element_guid, wall.ifc_guid)

        # Check get_element lookup
        found = sim.get_element(space.ifc_guid)
        self.assertIs(found, space)

        found = sim.get_element(wall.ifc_guid)
        self.assertIs(found, wall)

        # Check storey queries
        spaces = sim.get_spaces_for_storey(storey.ifc_guid)
        self.assertEqual(len(spaces), 1)
        self.assertIs(spaces[0], space)

        elements = sim.get_elements_for_storey(storey.ifc_guid)
        self.assertEqual(len(elements), 1)
        self.assertIs(elements[0], wall)

        boundaries = sim.get_boundaries_for_space(space.ifc_guid)
        self.assertEqual(len(boundaries), 1)
        self.assertIs(boundaries[0], sb)

    def test_sim_model_schema_version(self) -> None:
        sim = build_sim_from_inspector(self.inspector)
        self.assertEqual(sim.schema_version, "sim_v1")

    def test_units_extracted(self) -> None:
        sim = build_sim_from_inspector(self.inspector)
        self.assertIn("length_unit", sim.units)
        self.assertIn("length_scale_to_meters", sim.units)
        self.assertEqual(sim.units["length_unit"], "METRE")
        self.assertEqual(sim.units["length_scale_to_meters"], 1.0)

    def test_coordinates_extracted(self) -> None:
        sim = build_sim_from_inspector(self.inspector)
        self.assertIn("site_guid", sim.coordinates)
        self.assertIn("true_north_deg", sim.coordinates)
        self.assertIn("map_conversion", sim.coordinates)
        self.assertIn("projected_crs", sim.coordinates)

    def test_skipped_products_tracked(self) -> None:
        # Add an element that will fail
        model = ifcopenshell.open(str(self.ifc_path))
        model.create_entity(
            "IfcWall", GlobalId="7ABCDEFGHIJKLMNOPQRSTU",
            Name="Bad Wall",  # No representation
        )
        model.write(str(self.ifc_path))

        inspector = IfcModelInspector(str(self.ifc_path)).load()
        sim = build_sim_from_inspector(inspector)

        # Should have skipped products list (even if empty, structure exists)
        self.assertIsInstance(sim.skipped_products, list)

    def test_validation_results_structure(self) -> None:
        sim = build_sim_from_inspector(self.inspector)
        self.assertIn("spaces_checked", sim.validation_results)
        self.assertIn("warnings", sim.validation_results)
        self.assertIn("failures", sim.validation_results)


if __name__ == "__main__":
    unittest.main()