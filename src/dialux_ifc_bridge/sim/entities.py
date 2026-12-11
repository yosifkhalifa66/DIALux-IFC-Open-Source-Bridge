"""SIM entity data classes - identity, relationships, properties, quantities, materials, placement."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID


@dataclass(slots=True)
class SimPlacement:
    """Object placement in project coordinates (metres)."""
    location_m: tuple[float, float, float] = (0.0, 0.0, 0.0)
    axis_dir: tuple[float, float, float] | None = None  # Z axis
    ref_dir: tuple[float, float, float] | None = None   # X axis
    ifc_placement: Any = None  # Original IfcLocalPlacement for traceability


@dataclass(slots=True)
class SimRelationships:
    """IFC relationship graph - all GUID references."""
    # Containment
    container_guid: str | None = None  # IfcRelContainedInSpatialStructure -> storey/building/site
    # Voids / openings
    voids_guids: list[str] = field(default_factory=list)      # IfcRelVoidsElement -> opening elements
    fills_guids: list[str] = field(default_factory=list)      # IfcRelFillsElement -> door/window fillings
    # Aggregation / decomposition
    aggregate_guids: list[str] = field(default_factory=list)  # IfcRelAggregates / IfcRelNests -> parent
    component_guids: list[str] = field(default_factory=list)  # IfcRelAggregates / IfcRelNests -> children
    # Space boundaries
    boundary_guids: list[str] = field(default_factory=list)   # IfcRelSpaceBoundary
    # Systems / zones / groups
    zone_guids: list[str] = field(default_factory=list)       # IfcZone
    system_guids: list[str] = field(default_factory=list)     # IfcSystem
    group_guids: list[str] = field(default_factory=list)      # IfcGroup
    # Type
    type_guid: str | None = None                              # IfcRelDefinesByType -> IfcTypeObject


@dataclass(slots=True)
class SimMaterialLayer:
    """Single material layer in a layer set."""
    name: str
    thickness_m: float | None = None
    material_guid: str | None = None
    category: str | None = None  # IfcMaterialCategory
    description: str | None = None
    # Physics (from Pset_MaterialCommon / Pset_MaterialOptical / material_map.yaml)
    reflectance: float | None = None
    transmittance: float | None = None
    g_value: float | None = None
    u_value: float | None = None
    physics_confidence: str = "assumed"  # assumed | from_ifc | confirmed
    physics_source: str = "material_map_default"


@dataclass(slots=True)
class SimMaterialLayerSet:
    """Material layer set (IfcMaterialLayerSet)."""
    guid: str
    name: str | None = None
    layers: list[SimMaterialLayer] = field(default_factory=list)
    total_thickness_m: float | None = None
    description: str | None = None


@dataclass(slots=True)
class SimProject:
    """IfcProject equivalent."""
    ifc_guid: str
    uuid: UUID
    name: str
    description: str | None = None
    authoring_app: str | None = None
    ifc_schema: str = "IFC2X3"
    mvd: str | None = None
    psets: dict[str, Any] = field(default_factory=dict)
    qtos: dict[str, Any] = field(default_factory=dict)
    placement: SimPlacement = field(default_factory=SimPlacement)


@dataclass(slots=True)
class SimSite:
    """IfcSite equivalent."""
    ifc_guid: str
    uuid: UUID
    name: str
    description: str | None = None
    latitude_deg: float | None = None
    longitude_deg: float | None = None
    ref_elevation_m: float | None = None
    true_north_deg: float = 0.0
    map_conversion: dict[str, Any] | None = None
    projected_crs: dict[str, Any] | None = None
    project_base_point_m: tuple[float, float, float] = (0.0, 0.0, 0.0)
    psets: dict[str, Any] = field(default_factory=dict)
    qtos: dict[str, Any] = field(default_factory=dict)
    placement: SimPlacement = field(default_factory=SimPlacement)
    building_guids: list[str] = field(default_factory=list)


@dataclass(slots=True)
class SimBuilding:
    """IfcBuilding equivalent."""
    ifc_guid: str
    uuid: UUID
    name: str
    description: str | None = None
    site_guid: str | None = None
    psets: dict[str, Any] = field(default_factory=dict)
    qtos: dict[str, Any] = field(default_factory=dict)
    placement: SimPlacement = field(default_factory=SimPlacement)
    storey_guids: list[str] = field(default_factory=list)


@dataclass(slots=True)
class SimStorey:
    """IfcBuildingStorey equivalent."""
    ifc_guid: str
    uuid: UUID
    name: str
    building_guid: str | None = None
    elevation_m: float = 0.0
    elevation_defined: bool = True
    height_m: float | None = None  # Derived from next storey or room geometry
    psets: dict[str, Any] = field(default_factory=dict)
    qtos: dict[str, Any] = field(default_factory=dict)
    placement: SimPlacement = field(default_factory=SimPlacement)
    space_guids: list[str] = field(default_factory=list)
    element_guids: list[str] = field(default_factory=list)


@dataclass(slots=True)
class SimSpace:
    """IfcSpace equivalent - room with full semantics."""
    ifc_guid: str
    uuid: UUID
    name: str
    long_name: str | None = None
    ifc_class: str = "IfcSpace"
    predefined_type: str | None = None
    type_guid: str | None = None
    storey_guid: str | None = None
    composition_type: str | None = None  # ELEMENT, COMPLEX, PARTIAL
    interior_or_exterior: str | None = None  # INTERNAL, EXTERNAL
    # Geometry (computed from representation or boundaries)
    floor_z_m: float = 0.0
    height_m: float = 0.0
    contour_outer_m: list[tuple[float, float]] = field(default_factory=list)  # Project XY coords
    contour_inner_m: list[list[tuple[float, float]]] = field(default_factory=list)  # Holes
    # Quantities
    net_floor_area_m2: float | None = None
    gross_floor_area_m2: float | None = None
    net_volume_m3: float | None = None
    gross_volume_m3: float | None = None
    perimeter_m: float | None = None
    # Physics / EN 12464-1
    occupancy_type: str | None = None
    target_em_lux: float | None = None
    maintenance_factor: float | None = None
    calc_grid_spacing_m: float | None = None
    ugr_limit: int | None = None
    emergency_lighting: bool | None = None
    # Materials (floor, ceiling, walls from coverings/boundaries)
    floor_material_layers: list[SimMaterialLayer] = field(default_factory=list)
    ceiling_material_layers: list[SimMaterialLayer] = field(default_factory=list)
    wall_material_layers: list[SimMaterialLayer] = field(default_factory=list)
    # Full data
    psets: dict[str, Any] = field(default_factory=dict)
    qtos: dict[str, Any] = field(default_factory=dict)
    material_layersets: list[SimMaterialLayerSet] = field(default_factory=list)
    relationships: SimRelationships = field(default_factory=SimRelationships)
    placement: SimPlacement = field(default_factory=SimPlacement)
    # Derived flag
    derived: bool = False  # True if room was derived from shell (no IfcSpace)
    geometry_diagnostics: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class SimElement:
    """Any IfcProduct that is not a space/storey/building/site."""
    ifc_guid: str
    uuid: UUID
    name: str | None = None
    ifc_class: str = "IfcBuildingElementProxy"
    predefined_type: str | None = None
    type_guid: str | None = None
    storey_guid: str | None = None
    # Geometry
    bounds_m: dict[str, tuple[float, float, float]] | None = None  # min, max
    # Materials
    material_layersets: list[SimMaterialLayerSet] = field(default_factory=list)
    material_layers: list[SimMaterialLayer] = field(default_factory=list)
    # Full data
    psets: dict[str, Any] = field(default_factory=dict)
    qtos: dict[str, Any] = field(default_factory=dict)
    relationships: SimRelationships = field(default_factory=SimRelationships)
    placement: SimPlacement = field(default_factory=SimPlacement)
    # Native carrier hint
    native_carrier: str | None = None  # e.g., "WallBuilder", "FloorSlabBuilder", "GenericGeometryElementBuilder"
    native_carrier_reason: str | None = None


@dataclass(slots=True)
class SimSpaceBoundary:
    """IfcRelSpaceBoundary - links space to bounding element."""
    ifc_guid: str
    space_guid: str
    element_guid: str
    level: int | None = None  # 1st or 2nd level
    physical_or_virtual: str | None = None  # PHYSICAL, VIRTUAL
    internal_or_external: str | None = None  # INTERNAL, EXTERNAL
    corresponding_boundary_guid: str | None = None


@dataclass(slots=True)
class SimModel:
    """Complete Semantic Intermediate Model - consumed by all exporters."""
    schema_version: str = "sim_v1"
    project: SimProject | None = None
    site: SimSite | None = None
    buildings: dict[str, SimBuilding] = field(default_factory=dict)
    storeys: dict[str, SimStorey] = field(default_factory=dict)
    spaces: dict[str, SimSpace] = field(default_factory=dict)
    elements: dict[str, SimElement] = field(default_factory=dict)
    space_boundaries: list[SimSpaceBoundary] = field(default_factory=list)
    units: dict[str, Any] = field(default_factory=dict)
    coordinates: dict[str, Any] = field(default_factory=dict)
    # Validation results
    validation_results: dict[str, Any] = field(default_factory=dict)
    skipped_products: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def get_element(self, guid: str) -> SimElement | SimSpace | SimStorey | SimBuilding | SimSite | None:
        """Look up any object by IFC GlobalId."""
        for container in (self.elements, self.spaces, self.storeys, self.buildings):
            if guid in container:
                return container[guid]
        if self.site and self.site.ifc_guid == guid:
            return self.site
        if self.project and self.project.ifc_guid == guid:
            return self.project
        return None

    def get_spaces_for_storey(self, storey_guid: str) -> list[SimSpace]:
        """Get all spaces contained in a storey."""
        return [s for s in self.spaces.values() if s.storey_guid == storey_guid]

    def get_elements_for_storey(self, storey_guid: str) -> list[SimElement]:
        """Get all elements contained in a storey."""
        return [e for e in self.elements.values() if e.storey_guid == storey_guid]

    def get_boundaries_for_space(self, space_guid: str) -> list[SimSpaceBoundary]:
        """Get all space boundaries for a space."""
        return [b for b in self.space_boundaries if b.space_guid == space_guid]

    def get_boundaries_for_element(self, element_guid: str) -> list[SimSpaceBoundary]:
        """Get all space boundaries referencing an element."""
        return [b for b in self.space_boundaries if b.element_guid == element_guid]