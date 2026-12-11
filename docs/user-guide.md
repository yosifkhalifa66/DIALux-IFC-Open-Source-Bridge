# User Guide — DIALux IFC Bridge v3.0

---

## Overview

DIALux IFC Bridge converts **IFC building models** and **2D CAD floor plans (DWG/DXF)** into native DIALux evo projects (`.evo` files).

> **Independent tool.** This is an independent open-source tool, not affiliated with or endorsed by DIALux GmbH or Autodesk.

---

## Quick Start

### 1. Install
- Download `DialuxIFCBridge-Setup-3.0.0.exe` from [GitHub Releases](https://github.com/yosifkhalifa66/DIALux-IFC-Open-Source-Bridge/releases/tag/v3.0.0)
- Run the installer
- Launch "DIALux IFC Bridge" from Start Menu

### 2. Requirements
| Requirement | Details |
|-------------|---------|
| **OS** | Windows 10/11, 64-bit |
| **DIALux evo** | Required for native `.evo` creation (Verified: 5.14.0.5) |
| **AutoCAD** | Optional — for DWG conversion (or save as DXF) |

---

## Workflow: IFC Path (Primary)

### Step 1: Select IFC File
- Click **"IFC Workflow"** on the Source Selector
- Choose your `.ifc` file (IFC2x3 or IFC4, with or without spaces)

### Step 2: Review & Configure
- The app parses the IFC and builds a **Semantic Intermediate Model (SIM)**
- Review detected storeys, spaces, and boundaries
- Adjust storey elevations if needed

### Step 3: Export
- Click **"Export to DIALux"**
- The app creates a native `.evo` project with:
  - Site, building, storeys
  - Room contours from space boundaries
  - Native carriers: FloorSlab, SuspendedCeiling, Column, Beam, Stair, Ramp, Wall, OpeningElement, Luminaire
- Opens automatically in DIALux evo

### Outputs (in output folder)
| File | Description |
|------|-------------|
| `ProjectName.evo` | Native DIALux project |
| `ProjectName.obj` + `.mtl` | Reference 3D model with face colors |
| `ProjectName.stf` | Room definitions for STF import |
| `ProjectName_preview.dxf` | 2D preview of room footprints |
| `room_audit.json` | GUID traceability, geometry diagnostics |
| `lighting_schedule.csv` | Room lighting requirements (EN 12464-1) |
| `luminaires.uld` | Luminaire data for ULD import |

---

## Workflow: CAD Fallback (DWG/DXF)

### Step 1: Open Plan
- Click **"CAD Workflow"** on the Source Selector
- Drag & drop `.dwg` or `.dxf` floor plan
- Choose **Layer Profile** (default: architectural)
- Set **Drawing Units** (auto-read from DXF $INSUNITS, or override)

### Step 2: Review Boundaries
- Visual plan viewport with detected room overlays
- **Confidence coloring**: Green = high, Yellow = medium, Red = low
- Tools: **Accept / Reject / Merge / Split / Draw** (with Undo/Redo)
- Fix missing walls, split merged rooms, draw missing rooms

### Step 3: Heights & Export
- **Global defaults**: Room height, workplane, slab thickness, wall thicknesses
- **Per-room overrides**: Table with bulk actions (apply to all, apply to selected)
- Click **"Export to DIALux"** → creates `.evo` and opens in DIALux

### CAD Import Settings
| Setting | Description |
|---------|-------------|
| **Layer Profile** | YAML profile mapping layer names → roles (wall, door, window, label, hatch, ceiling, furniture) |
| **Units Override** | Force drawing units (metres, millimetres, feet, inches) |
| **Min Room Area** | Minimum area threshold (m²) for room detection |
| **Gap Close Tolerance** | Max gap to close between wall lines (m) |
| **Wall Pair Tolerance** | Max wall thickness for double-line pairing (m) |

---

## Multi-DIALux Version Support

| Tier | Versions | Behavior |
|------|----------|----------|
| **Verified** | 5.14.0.5 | Full native export, all features |
| **Probed** | 5.13.x, 5.12.x | Capability probe at startup, graceful degradation |
| **Unsupported** | < 5.12 | Falls back to STF/ULD/CSV export only |

The app probes DIALux capabilities at startup and shows a **tier badge** in the UI.

---

## Output Folder Structure

```
Output/
├── ProjectName.evo              # Native DIALux project
├── ProjectName.obj              # 3D reference model
├── ProjectName.mtl              # Material definitions
├── ProjectName.stf              # Room definitions
├── ProjectName_preview.dxf      # 2D footprint preview
├── room_audit.json              # Traceability & diagnostics
├── lighting_schedule.csv        # EN 12464-1 lighting requirements
├── luminaires.uld               # Luminaire data
└── results_writeback.ifc        # Optional: results back to IFC
```

---

## Tips & Best Practices

### IFC Models
- Ensure spaces have **correct storey assignment**
- Use **2nd-level space boundaries** for best room contours
- Check storey elevations match architectural model

### CAD Plans
- Use **closed polylines** for room boundaries on dedicated layers
- Put **room labels** (text/mtext) on a dedicated "labels" layer
- **Hatch patterns** on a "hatch" layer help detection
- Save DWG as **DXF** if AutoCAD Core Console unavailable

### Common Issues
| Issue | Solution |
|-------|----------|
| "No rooms detected" | Check layer profile matches your layer names; verify closed boundaries |
| "Multiple exterior contours" | Ensure only one outer boundary per floor; use "Merge" tool |
| "Units wrong" | Override units in Import Settings; check DXF $INSUNITS |
| "DIALux not found" | Install DIALux evo; set `DIALUX_INSTALL_DIR` env var if non-standard path |

---

## Keyboard Shortcuts (CAD Review)

| Key | Action |
|-----|--------|
| `A` | Accept selected room |
| `R` | Reject selected room |
| `M` | Merge selected rooms |
| `S` | Split room (click split line) |
| `D` | Draw room (click corners) |
| `Ctrl+Z` | Undo |
| `Ctrl+Y` | Redo |
| `Esc` | Clear selection |

---

## Support

- **Issues**: [GitHub Issues](https://github.com/yosifkhalifa66/DIALux-IFC-Open-Source-Bridge/issues)
- **Compatibility Reports**: Use `scripts/verify_dialux_version.py` or UI Capabilities screen
- **No proprietary data** in issues unless explicitly permitted

---

## License

MIT License — see [LICENSE](../../LICENSE)