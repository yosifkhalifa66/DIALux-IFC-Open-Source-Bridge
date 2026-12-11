# Developer Guide — DIALux IFC Bridge v3.0

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                      DIALux IFC Bridge v3.0                     │
├─────────────────────────────────────────────────────────────────┤
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │   IFC Path   │  │  CAD Path    │  │   Multi-DIALux       │  │
│  │              │  │              │  │   Adapter            │  │
│  │ IFC Parser   │  │ DWG Importer │  │  Capability Probe    │  │
│  │    ↓         │  │    ↓         │  │    ↓                 │  │
│  │ Architecture │  │   Detection  │  │  Adapter Selection   │  │
│  │ Inventory    │  │   Improvements│ │    ↓                 │  │
│  │    ↓         │  │    ↓         │  │  Native Exporter v2  │  │
│  │   SIM        │  │   Review     │  │    ↓                 │  │
│  │  Builder     │  │   & Heights  │  │  .evo Project        │  │
│  └──────┬───────┘  └──────┬───────┘  └──────────────────────┘  │
│         │                 │                                     │
│         └────────┬────────┘                                     │
│                  ▼                                              │
│         ┌────────────────────┐                                  │
│         │  Native Exporter   │                                  │
│         │  (v2, capability-  │                                  │
│         │   aware)           │                                  │
│         └────────┬───────────┘                                  │
│                  ▼                                              │
│         ┌────────────────────┐                                  │
│         │    .evo Output     │                                  │
│         └────────────────────┘                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## Package Structure

```
src/dialux_ifc_bridge/
├── __init__.py              # Package exports, version
├── app.py                   # Main UI application (DialuxIFCApp)
├── ifc_parser.py            # IFC parsing → IfcModelInspector
├── architecture_inventory.py # IfcArchitectureInventoryExporter
├── native_exporter.py       # DialuxNativeProjectExporter (v1)
├── native_exporter_v2.py    # DialuxNativeProjectExporterV2 (capability-aware)
├── dwg_importer.py          # DwgRoomImporter (CAD path)
├── cad_layer_profile.py     # CADLayerProfile, load_layer_profile
├── cad/
│   ├── detection_improvements.py  # Wall pairing, gap closing, etc.
│   └── edit_ops.py                # Undoable edit operations
├── sim/
│   ├── model.py             # SimModel (semantic intermediate model)
│   ├── entities.py          # SimSpace, SimStorey, SimOpening, etc.
│   ├── coordinates.py       # Coordinate transforms
│   └── ...
├── adapters/
│   ├── dialux_native.py     # DialuxNativeAdapter (capability probe)
│   └── verify_version.py    # Per-version verification
├── stf_exporter.py          # STF export
├── obj_exporter.py          # OBJ/MTL export
├── dxf_exporter.py          # DXF preview export
├── uld_exporter.py          # ULD luminaire export
├── lighting_csv_exporter.py # EN 12464-1 lighting CSV
├── results_writeback.py     # Results write-back to IFC
├── coordinate_transform.py  # Shared coordinate transforms
├── dialux_bridge.py         # High-level orchestration
└── utils/
    ├── utils.py             # Shared utilities
    ├── logger.py            # Logging setup
    ├── platform.py          # Windows-specific helpers
    └── icons.py             # UI icons
```

---

## Key Classes

### IfcModelInspector (`ifc_parser.py`)
Parses IFC → extracts storeys, spaces, boundaries, units.
```python
inspector = IfcModelInspector(ifc_path)
inspector.parse()
storeys = inspector.storeys
spaces = inspector.spaces
```

### IfcArchitectureInventoryExporter (`architecture_inventory.py`)
Extracts native carrier geometry from IFC for native export.
```python
exporter = IfcArchitectureInventoryExporter(inspector)
inventory = exporter.export()
# inventory.native_carriers, inventory.openings, etc.
```

### SimModel (`sim/model.py`)
Semantic Intermediate Model — single source of truth.
```python
sim = SimModel()
sim.add_storey(SimStorey(...))
sim.add_space(SimSpace(...))
sim.validate()
```

### DialuxNativeProjectExporterV2 (`native_exporter_v2.py`)
Capability-aware native exporter.
```python
exporter = DialuxNativeProjectExporterV2(adapter=adapter)
result = exporter.export(sim, output_path, ...)
exporter.open_project(result.project_path)
```

### DwgRoomImporter (`dwg_importer.py`)
CAD fallback — DWG/DXF → rooms.
```python
importer = DwgRoomImporter(
    source_unit="metres",
    layer_profile=profile,
    override_unit="metres",
    use_improved_detector=True
)
result = importer.export(dwg_path, output_dir)
# result.rooms, result.review_dxf
```

---

## UI Architecture

```
ui/
├── main.py                  # Entry point
├── theme.py                 # ThemeEngine, design tokens
├── tokens/
│   ├── loader.py            # TokenLoader (loads from resources/tokens/)
│   └── schema.py            # Pydantic models for tokens
├── components/              # Reusable UI components
│   ├── button.py            # PrimaryButton, SecondaryButton, GhostButton
│   ├── badge.py             # StatusBadge, StageBadge
│   ├── canvas.py            # PlanViewport (CAD review)
│   ├── card.py              # TokenCard, TokenPanel
│   ├── table.py             # TokenTable
│   ├── tree.py              # TokenTreeView
│   ├── progress.py          # StagedProgressBar
│   ├── entry.py             # TokenEntry
│   ├── dropdown.py          # TokenDropdown
│   ├── combobox.py          # TokenComboBox
│   ├── checkbox.py          # TokenCheckBox
│   └── toast.py             # Toast notifications
├── views/                   # Main view classes
│   ├── shell.py             # MainShell (3-panel layout)
│   ├── cad_source_selector.py    # IFC vs CAD choice
│   ├── cad_guided_flow.py        # 3-step wizard
│   ├── cad_review_step.py        # PlanViewport + edit ops
│   ├── cad_heights_panel.py      # Heights & levels
│   └── cad_import_settings.py    # Layer profiles, units, tolerances
├── services/
│   └── environment_service.py    # DIALux detection, capabilities
└── utils/
    ├── logger.py
    ├── platform.py
    └── icons.py
```

---

## Design Tokens

All visual properties defined in `resources/tokens/` (JSON):

| File | Contents |
|------|----------|
| `colors.json` | Color palette (modes: dark/light) |
| `spacing.json` | Space scale (xs, sm, md, lg, xl) |
| `radius.json` | Border radius scale |
| `elevation.json` | Shadow/elevation levels |
| `typography.json` | Font families, sizes, weights |
| `motion.json` | Animation durations, easings |
| `breakpoints.json` | Responsive breakpoints |
| `icons.json` | Icon mappings (Lucide-style) |

Loaded via `ui.tokens.loader.TokenLoader`.

---

## Running Tests

```bash
# All tests
python -m pytest tests/ -v

# Specific module
python -m pytest tests/test_core.py -v

# With coverage
python -m pytest tests/ --cov=src/dialux_ifc_bridge
```

### Test Structure
| File | Focus |
|------|-------|
| `test_core.py` | Core functionality (IFC, CAD, STF, native, coordinates) |
| `test_lighting_parity.py` | Lighting calculation parity |
| `test_phase4_verification.py` | Adapter capabilities, IFC variants, golden readback |
| `test_sim.py` | SIM model validation |

---

## Adding a New DIALux Version

1. **Install target DIALux version**
2. **Run capability probe**:
   ```bash
   python scripts/verify_dialux_version.py --dialux-path "C:\Program Files\DIAL GmbH\DIALux"
   ```
3. **Update `config/dialux_compat.yaml`**:
   ```yaml
   versions:
     "5.15.0.0":
       tier: "probed"
       capabilities:
         native_carriers: true
         multi_storey: true
         # ...
   ```
4. **Run test suite** against new version
5. **Update tier** to "verified" after validation

---

## Building

```bash
# Development
python -m pip install -e .[build]

# Build bundle (requires DIALux + .NET SDK)
python scripts/build.py

# Output: dist/DialuxIFCBridge-v3.0/
```

### Build Requirements
- Windows 10/11
- Python 3.10+
- DIALux evo (for native adapter)
- .NET SDK 8.0+ (for native host)
- Inno Setup 6 (for installer)

---

## Code Style

- **Modules**: `snake_case.py`
- **Classes**: `PascalCase`
- **Functions/Variables**: `snake_case`
- **Constants**: `UPPER_SNAKE_CASE`
- **Type hints**: Required on public APIs
- **Docstrings**: Google style for public classes/functions

```bash
# Format
black src/ tests/ ui/ scripts/

# Lint
ruff src/ tests/ ui/ scripts/
```

---

## Debugging

### Enable Debug Logging
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Common Debug Points
| Area | File | What to Check |
|------|------|---------------|
| IFC parsing | `ifc_parser.py` | Storey elevations, space boundaries |
| SIM building | `sim/model.py` | Entity relationships, validation errors |
| CAD detection | `cad/detection_improvements.py` | Wall pairing, gap closing |
| Native export | `native_exporter_v2.py` | Adapter capabilities, .evo structure |
| UI | `ui/views/shell.py` | Stage transitions, data flow |

---

## Contributing

1. Fork & clone
2. Create feature branch
3. Run tests: `python -m pytest tests/`
4. Format: `black . && ruff .`
5. Submit PR with description

---

## Resources

- [Naming Conventions](naming.md)
- [Architecture Deep Dive](architecture.md)
- [Compatibility Matrix](compatibility.md)
- [Troubleshooting](troubleshooting.md)