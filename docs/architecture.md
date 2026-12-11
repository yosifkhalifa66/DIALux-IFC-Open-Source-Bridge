# Architecture — DIALux IFC Bridge v3.0

---

## Design Philosophy

> **Single Source of Truth**: The Semantic Intermediate Model (SIM) is the canonical representation. All inputs (IFC, CAD) map to SIM; all outputs (native .evo, STF, OBJ, CSV, ULD) derive from SIM.

---

## High-Level Data Flow

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   INPUTS    │     │    CORE     │     │   OUTPUTS   │
├─────────────┤     ├─────────────┤     ├─────────────┤
│  IFC (.ifc) │────▶│             │     │  .evo       │
│  DWG (.dwg) │────▶│   SIM       │────▶│  .stf       │
│  DXF (.dxf) │────▶│  (Canonical)│     │  .obj/.mtl  │
└─────────────┘     └─────────────┘     │  .csv       │
                                        │  .uld       │
                                        │  .dxf       │
                                        └─────────────┘
```

---

## Semantic Intermediate Model (SIM)

### Core Entities

| Entity | Purpose | Key Fields |
|--------|---------|------------|
| `SimModel` | Root container | `storeys`, `spaces`, `openings`, `units`, `project_info` |
| `SimStorey` | Building level | `name`, `elevation`, `height`, `spaces[]` |
| `SimSpace` | Room/zone | `name`, `storey`, `boundary_2d`, `height`, `category`, `guid` |
| `SimOpening` | Door/window | `type`, `host_space`, `geometry`, `dimensions` |
| `SimCarrier` | Native element | `type` (FloorSlab, Column, etc.), `geometry`, `host_space` |

### SIM Invariants
1. Every `SimSpace` belongs to exactly one `SimStorey`
2. All coordinates in **meters**, origin at project base point
3. Storey elevations are absolute (meters from project zero)
4. Space boundaries are **counter-clockwise** polygons
5. Every entity has a **stable GUID** (traces back to IFC GlobalId or generated)

---

## IFC Pipeline

### Stage 1: IfcModelInspector (`ifc_parser.py`)
- Opens IFC with IfcOpenShell
- Extracts: project units, site, building, storeys
- Finds `IfcSpace`/`IfcZone` with 2D boundaries (`IfcSpaceBoundary` 2nd level preferred)
- Handles missing storeys, uncontained elements

### Stage 2: ArchitectureInventory (`architecture_inventory.py`)
- Maps IFC elements → native carriers
- Extracts geometry for: FloorSlab, SuspendedCeiling, Column, Beam, Stair, Ramp, Wall, OpeningElement, Luminaire
- Preserves IFC GlobalId for traceability

### Stage 3: SIM Builder (`dialux_bridge.py`)
- Converts inspector + inventory → `SimModel`
- Resolves storey elevations, space categories
- Validates: no overlapping spaces, valid polygons, consistent heights

---

## CAD Pipeline

### Stage 1: DWG Import (`dwg_importer.py`)
- Converts DWG → DXF (AutoCAD Core Console)
- Reads DXF with ezdxf
- Applies **Layer Profile** (YAML) to classify entities by role

### Stage 2: Detection (`cad/detection_improvements.py`)
| Algorithm | Purpose |
|-----------|---------|
| **Wall Pairing** | Parallel lines → thick wall polygons |
| **Gap Closing** | Snap endpoints within tolerance |
| **Hatch Boundaries** | Hatch patterns → room polygons |
| **Room Labels** | Text/MText → room names |

### Stage 3: Review (`ui/views/cad_review_step.py`)
- `PlanViewport` canvas with overlays
- Edit operations: Accept, Reject, Merge, Split, Draw, SetHeight, Rename
- Full undo/redo history (`cad/edit_ops.py`)

### Stage 4: Heights (`ui/views/cad_heights_panel.py`)
- Global defaults + per-room overrides
- Bulk actions (apply to all/selected)
- Slab/wall thickness parameters

---

## Multi-DIALux Adapter

### Capability Probe (`adapters/dialux_native.py`)
At startup, probes DIALux installation:
```python
capabilities = probe_dialux(dialux_path)
# Returns: DialuxCapabilities object
```

### Capability Matrix (`config/dialux_compat.yaml`)
```yaml
versions:
  "5.14.0.5":
    tier: "verified"
    capabilities:
      native_carriers: true
      multi_storey: true
      project_data_service: true
  "5.13.0":
    tier: "probed"
    capabilities:
      native_carriers: true
      multi_storey: false
```

### Adapter Selection
```python
adapter = get_adapter(dialux_install=path)
# Returns appropriate adapter for detected version
```

### Fallback Chain
1. **Native v2** (capability-aware) → full .evo
2. **Native v1** (legacy) → basic .evo
3. **STF Export** → `.stf` + preview DXF
4. **ULD/CSV** → luminaire data + lighting schedules

---

## Native Export v2 (`native_exporter_v2.py`)

### Features
| Feature | Description |
|---------|-------------|
| **Per-room heights** | Global default + per-room override dict |
| **Slab thickness** | `slab_thickness_m` parameter |
| **Wall thickness** | `exterior_wall_thickness_m`, `interior_wall_thickness_m` |
| **Multi-storey** | Proper storey heights, stacked rooms |
| **Capability-gated** | Only uses features the DIALux version supports |

### Export Process
1. Validate SIM → build build plan
2. Create DIALux project via COM/Interop
3. Add site, building, storeys
4. For each space: create room, add carriers
5. Apply heights, thicknesses, materials
6. Save `.evo`, optionally open in DIALux

---

## UI Architecture (Direction A: Blueprint & Darkroom)

### Design System
- **Tokens**: Single source in `resources/tokens/*.json`
- **ThemeEngine**: Loads tokens, provides `colors`, `spacing`, `typography`, etc.
- **Components**: All built on token values (no hardcoded colors/sizes)

### View Hierarchy
```
MainShell (CTk)
├── TopBar (stages, DIALux status)
├── Sidebar (ProjectTree)
├── Content (Viewport / Table / Settings)
└── Properties (Contextual panel)
```

### CAD Guided Flow (3 Steps)
```
CADSourceSelector
    │
    ▼
CADGuidedFlow (Wizard)
    ├── Step 1: CADImportSettings (Open)
    ├── Step 2: CADReviewStep (Review)
    └── Step 3: CADHeightsPanel (Heights & Export)
```

---

## Coordinate System

| Space | Origin | Units | Transform |
|-------|--------|-------|-----------|
| **IFC** | Project global | Meters | As-is |
| **SIM** | Project base point | Meters | Rebased to centroid of ground floor |
| **CAD** | Drawing origin | Drawing units | Scaled to meters via $INSUNITS/override |
| **DIALux** | Site origin | Meters | SIM → DIALux (1:1) |

### Shared Transform (`coordinate_transform.py`)
```python
transform = CoordinateTransform(
    origin=sim_model.origin,
    rotation=0,
    scale=1.0
)
# All pipelines use this for consistency
```

---

## Error Handling

| Layer | Strategy |
|-------|----------|
| **IFC Parsing** | Continue on non-fatal; log warnings; mark uncertain data |
| **CAD Detection** | Confidence scores; user review required for low confidence |
| **Native Export** | Capability checks before each feature; graceful degradation |
| **UI** | Toast notifications; never crash main thread |

---

## Testing Strategy

| Layer | Approach |
|-------|----------|
| **Unit** | Individual classes (SimModel, CoordinateTransform, etc.) |
| **Integration** | Full pipelines (IFC→SIM→Export, CAD→Review→Export) |
| **Golden** | Round-trip: export → reload in DIALux → compare |
| **CAD Eval** | IoU vs ground truth; recall/precision metrics |

---

## Extensibility Points

| Extension | How |
|-----------|-----|
| New CAD Layer Profile | Add YAML to `config/cad_layer_profiles/` |
| New Native Carrier | Add to `SimCarrier` type, update native exporter |
| New DIALux Version | Update `dialux_compat.yaml`, run probe |
| New Output Format | Add exporter class, register in `dialux_bridge.py` |
| New UI Theme | Add token JSON files, register in ThemeEngine |

---

## References

- [Developer Guide](developer-guide.md)
- [Compatibility Matrix](compatibility.md)
- [Naming Conventions](naming.md)