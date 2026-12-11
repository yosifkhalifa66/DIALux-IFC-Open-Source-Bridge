# Migration Guide: v2.6 → v3.0

## Overview

v3.0 is a major release with a complete architecture rebuild. This guide covers the breaking changes and migration steps.

---

## Breaking Changes

### Package Import Paths

**Before (v2.6):**
```python
from src.ifc_parser import IfcModelInspector
from src.native_exporter import DialuxNativeProjectExporter
from src.dwg_importer import DwgRoomImporter
```

**After (v3.0):**
```python
from dialux_ifc_bridge.ifc_parser import IfcModelInspector
from dialux_ifc_bridge.native_exporter import DialuxNativeProjectExporter
from dialux_ifc_bridge.dwg_importer import DwgRoomImporter
```

### Module Restructure

| Old Path | New Path |
|----------|----------|
| `src/app.py` | `src/dialux_ifc_bridge/app.py` |
| `src/architecture_inventory.py` | `src/dialux_ifc_bridge/architecture_inventory.py` |
| `src/cad_layer_profile.py` | `src/dialux_ifc_bridge/cad_layer_profile.py` |
| `src/coordinate_transform.py` | `src/dialux_ifc_bridge/coordinate_transform.py` |
| `src/dialux_bridge.py` | `src/dialux_ifc_bridge/dialux_bridge.py` |
| `src/dwg_importer.py` | `src/dialux_ifc_bridge/dwg_importer.py` |
| `src/dxf_exporter.py` | `src/dialux_ifc_bridge/dxf_exporter.py` |
| `src/ifc_parser.py` | `src/dialux_ifc_bridge/ifc_parser.py` |
| `src/native_exporter.py` | `src/dialux_ifc_bridge/native_exporter.py` |
| `src/native_exporter_v2.py` | `src/dialux_ifc_bridge/native_exporter_v2.py` |
| `src/obj_exporter.py` | `src/dialux_ifc_bridge/obj_exporter.py` |
| `src/stf_exporter.py` | `src/dialux_ifc_bridge/stf_exporter.py` |
| `src/uld_exporter.py` | `src/dialux_ifc_bridge/uld_exporter.py` |
| `src/results_writeback.py` | `src/dialux_ifc_bridge/results_writeback.py` |
| `src/lighting_csv_exporter.py` | `src/dialux_ifc_bridge/lighting_csv_exporter.py` |
| `src/utils.py` | `src/dialux_ifc_bridge/utils/utils.py` |
| `src/utils.py` | `src/dialux_ifc_bridge/utils/` |
| `src/sim/` | `src/dialux_ifc_bridge/sim/` |
| `src/cad/` | `src/dialux_ifc_bridge/cad/` |
| `src/adapters/` | `src/dialux_ifc_bridge/adapters/` |
| `src/ui/` | `src/dialux_ifc_bridge/ui/` |
| `src/services/` | `src/dialux_ifc_bridge/services/` |

---

## New Features

### CAD Track (New)
- **Guided Flow**: 3-step wizard (Open → Review → Heights & Export)
- **Visual Review**: Plan viewport with room overlays, confidence coloring
- **Edit Operations**: Accept/Reject/Merge/Split/Draw/Height/Rename with undo/redo
- **Heights Panel**: Global + per-room overrides with bulk actions
- **Import Settings**: Layer profiles, units, detection tolerances, converter management

### Native Export Enhancements
- **Per-room Height Overrides**: Global defaults + per-room overrides
- **Slab/Wall Thickness**: Configurable slab, exterior/interior wall thickness
- **Multi-Level Support**: Multi-storey IFC with proper storey heights

### Multi-DIALux Version Support
- **Capability Probing**: Feature detection at startup replaces hard version pin (5.14.0.5)
- **Three Tiers**: Verified / Probed / Unsupported with clear UI badges
- **Graceful Degradation**: Fallbacks for missing capabilities (generic geometry, STF/ULD/CSV)
- **Per-Version Verification**: Save/reload verification script, capability probe
- **Compatibility Matrix**: `config/dialux_compat.yaml` with tier matrix

### UI Rebrand (Direction A: Blueprint & Darkroom)
- **Theme**: Deep navy base `#0b1426`, single cyan accent `#00d084`
- **Typography**: Inter (UI) + JetBrains Mono (IDs/numbers) with full type scale
- **Component Library**: Token-styled buttons, badges, cards, inputs, tables, canvas

---

## Removed / Deprecated

| Feature | Status | Replacement |
|---------|--------|-------------|
| Hardcoded 5.14.0.5 pin | Removed | Capability probing |
| Hardcoded layer hints | Removed | YAML layer profiles |
| Silent fallbacks | Removed | Explicit labeled estimates |
| Fake features | Removed | Honest degradation |
| Guided wizard (IFC) | Removed | Focus on CAD guided flow |
| Expert workspace (old) | Removed | New guided flow |
| Splash screen | Removed | Source selector |
| About dialog | Removed | Integrated in settings |

---

## Configuration Changes

### New Config Files
| File | Purpose |
|------|---------|
| `config/dialux_compat.yaml` | DIALux version compatibility matrix |
| `config/cad_layer_profiles/default.yaml` | Layer role profiles |

### Updated Config Keys
| Old Key | New Key | Notes |
|---------|---------|-------|
| `source_unit` | `units` + `override_units` | Explicit override |
| `room_height_m` | `global_room_height` | Global default |
| `workplane_m` | `global_workplane` | Global default |
| N/A | `per_room_heights` | Per-room overrides |
| N/A | `slab_thickness` | Floor slab thickness |
| N/A | `exterior_wall_thickness` | Exterior wall thickness |
| N/A | `interior_wall_thickness` | Interior wall thickness |

---

## API Changes

### `DwgRoomImporter`
```python
# Before
importer = DwgRoomImporter(source_unit="metres", room_height_m=3.0)

# After
importer = DwgRoomImporter(
    source_unit="metres",
    room_height_m=3.0,
    minimum_room_area_m2=0.5,
    layer_profile=my_profile,  # Optional
    layer_profile_name="default",  # Or custom profile
    override_unit="metres",  # Optional unit override
)
```

### `DialuxNativeProjectExporter.export()`
```python
# Before
exporter.export(sim, output_evo_path, ...)

# After
exporter.export(
    sim,
    output_evo_path,
    default_room_height_m=3.0,
    slab_thickness_m=0.2,
    exterior_wall_thickness_m=0.25,
    interior_wall_thickness_m=0.15,
    per_room_heights={"Room 1": 3.5, "Room 2": 2.8},
    ...
)
```

### `DialuxNativeProjectExporter.export_room_records()`
```python
# Before
exporter.export_room_records(source_file, source_format, project_name, rooms, output_evo_path, ...)

# After
exporter.export_room_records(
    source_file, source_format, project_name, rooms, output_evo_path,
    workplane_m=0.85,
    default_room_height_m=3.0,
    slab_thickness_m=0.2,
    exterior_wall_thickness_m=0.25,
    interior_wall_thickness_m=0.15,
    per_room_heights={"Room 1": 3.5},
    ...
)
```

---

## UI Changes

### New Components
| Component | Purpose |
|-----------|---------|
| `CADSourceSelector` | IFC vs CAD choice screen |
| `CADGuidedFlow` | 3-step wizard (Open → Review → Heights & Export) |
| `CADReviewStep` | PlanViewport + edit ops (accept/reject/merge/split/draw) |
| `CADHeightsPanel` | Global + per-room heights with bulk actions |
| `CADImportSettingsPanel` | Layer profiles, units, tolerances, converter |

### Theme Changes
- **Color Palette**: Deep navy `#0b1426` + cyan accent `#00d084`
- **Typography**: Inter (UI) + JetBrains Mono (code)
- **Design Tokens**: Single source of truth for all visual properties

---

## Testing

### Run Tests
```bash
python -m pytest tests/ -v
```

### Run CAD Evaluation
```bash
python tools/cad_eval.py --single data/cad_drawings/police_station.dxf \
    --gt data/ground_truth/police_station.json
```

### Run UI
```bash
python run_ui.py
```

---

## Troubleshooting

### ModuleNotFoundError: No module named 'src'
**Solution**: Update imports from `src.module` to `dialux_ifc_bridge.module`

### ModuleNotFoundError: No module named 'dialux_ifc_bridge'
**Solution**: Run `pip install -e .` from project root

### FileNotFoundError: default.yaml
**Solution**: Ensure `config/cad_layer_profiles/default.yaml` exists and is copied to `src/dialux_ifc_bridge/config/cad_layer_profiles/`

### Taskbar icon not found
**Solution**: Ensure `src/assets/bridge.ico` exists (run `python create_icon.py`)

---

## Support

- **Issues**: GitHub Issues (include log + `package_status.json`)
- **Compatibility Reports**: Use `scripts/verify_dialux_version.py` or UI Capabilities screen
- **No proprietary data** in issues unless explicitly permitted