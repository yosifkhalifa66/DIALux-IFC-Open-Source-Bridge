# DIALux IFC Bridge v3.0

[![Version](https://img.shields.io/badge/version-3.0.0-blue)](VERSION)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://python.org)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11-lightgrey)](https://microsoft.com/windows)

**DIALux IFC Bridge** converts IFC building models and 2D CAD floor plans (DWG/DXF) into native DIALux evo projects.

> **Independent tool.** This is an independent open-source tool, not affiliated with or endorsed by DIALux GmbH or Autodesk.

---

## What's New in v3.0

### 🎯 **Complete Architecture Rebuild (Semantic Pipeline)**
- **Single Source of Truth**: Semantic Intermediate Model (SIM) drives all UI and exports
- **Complete Rebuild**: Clean architecture with `src/dialux_ifc_bridge/` package structure

### 🏗️ **CAD Fallback Track (Complete Rebuild)**
- **3-Step Guided Wizard**: Open → Review → Heights & Export
- **Visual Review Step**: Plan viewport with room overlays, confidence coloring, accept/reject/merge/split/draw
- **Heights & Levels Panel**: Global defaults + per-room overrides with bulk actions
- **Import Settings**: Layer profiles, units, detection tolerances, converter management
- **Improved Detector**: Wall pairing, gap closing, hatch boundaries, room labels (optional)

### 🏛️ **Native DIALux Export (Enhanced)**
- **Per-Room Heights**: Global defaults + per-room overrides
- **Slab/Wall Thickness**: Configurable slab, exterior/interior wall thickness
- **Multi-Level Support**: Multi-storey IFC with proper storey heights

### 🔌 **Multi-DIALux Version Support**
- **Capability Probing**: Feature detection at startup replaces hard version pin
- **Three Tiers**: Verified / Probed / Unsupported with clear UI badges
- **Graceful Degradation**: Fallbacks for missing capabilities (generic geometry, STF/ULD/CSV)
- **Per-Version Verification**: Save/reload verification script, capability probe
- **Compatibility Matrix**: `config/dialux_compat.yaml` with tier matrix

### 🎨 **UI Rebrand (Direction A: Blueprint & Darkroom)**
- **Theme**: Deep navy base `#0b1426`, single cyan accent `#00d084`
- **Typography**: Inter (UI) + JetBrains Mono (IDs/numbers)
- **Component Library**: Token-styled buttons, badges, cards, inputs, tables, canvas
- **Dark/Light Themes**: Full component states, WCAG AA contrast

### 🧪 **Quality Assurance**
- **103 Tests Passing**: 74 core + 20 Phase 4 + 9 sim
- **CAD Evaluation Harness**: IoU matching, recall/precision, time-to-fix
- **Per-DIALux-Version Verification**: Save/reload, visual, lighting parity
- **Regression Tests**: Semantic readback, GUID traceability, Qto validation

---

## What It Produces

### IFC Path (Primary)
- Native `.evo` project: site, building, levels, room contours, native carriers (FloorSlab, SuspendedCeiling, Column, Beam, Stair, Ramp, Wall, OpeningElement, Luminaire)
- OBJ/MTL reference model with face colors
- STF room definitions + preview DXF
- Room audit JSON (GUID traceability, geometry diagnostics)
- Lighting CSV schedules + ULD luminaire data
- Results write-back to IFC (optional)

### CAD Fallback Path (DWG/DXF)
- **3-Step Guided Flow**: Open Plan → Review Boundaries → Heights & Export
- **Visual Review**: Plan viewport with room overlays, confidence coloring
- **Manual Correction**: Accept/reject/merge/split/draw with undo/redo
- **Heights Panel**: Global + per-room overrides, slab/wall thickness
- **Source Selector**: IFC vs CAD with clear capability descriptions
- **Converter Management**: Auto-detect AutoCAD Core Console / ODA File Converter

---

## Requirements

| Requirement | Details |
|-------------|---------|
| **OS** | Windows 10/11, 64-bit |
| **DIALux evo** | Required for native `.evo` creation (Verified: 5.14.0.5) |
| **AutoCAD** | Optional - for DWG conversion (or save as DXF) |
| **Python** | 3.10+ (dev only) |
| **.NET** | 8.0 Runtime (bundled in installer) |

> **No DIALux?** The tool still runs IFC/CAD processing and writes non-native outputs (OBJ/MTL, STF, CSV, SVG). Native `.evo` export requires DIALux installation.

---

## Quick Start

```bash
# Development
git clone https://github.com/your-org/dialux-ifc-bridge
cd dialux-ifc-bridge
pip install -r requirements.txt
python run_ui.py

# Build Windows Bundle
pip install -r requirements-build.txt
# Requires: .NET SDK 8, DIALux evo, Inno Setup 6
python scripts/build.py
```

---

## Verification & Testing

| Suite | Tests | Status |
|-------|-------|--------|
| Core (IFC/CAD/Export) | 74 | ✅ Pass |
| Phase 4 Verification | 20 | ✅ Pass |
| SIM Model | 9 | ✅ Pass |
| **Total** | **103** | ✅ **Pass** |

**CAD Baseline (Current):**
| Drawing | GT Rooms | Detected | Recall | Precision |
|---------|----------|----------|--------|-----------|
| Police Station | 29 | 12 | 3.4% | 8.3% |
| ARCH Drawing | 7 | 1 | 14.3% | 100% |

> **CAD Detection** is improving: wall pairing, gap closing, and hatch boundaries in Phase C3 will address current limitations.

---

## Compatibility (DIALux Versions)

| Version | Tier | Status |
|---------|------|--------|
| **5.14.0.5** | **Verified** | Full test matrix passed |
| 5.13.x | Probed | Capability probe passes |
| 5.12.x | Probed | Core features only |
| < 5.12 | Unsupported | Blocked with fallback |

> **See `config/dialux_compat.yaml` for full capability matrix.**
> Run `python scripts/verify_dialux_version.py --dialux-install "C:\Program Files\DIAL GmbH\DIALux"` to probe your installation.

---

## Documentation

| Document | Purpose |
|----------|---------|
| [User Guide](docs/user_guide.md) | End-to-end workflows (IFC & CAD) |
| [Developer Guide](docs/developer_guide.md) | Architecture, SIM, adapters, testing |
| [Compatibility](docs/compatibility.md) | DIALux version matrix, tier criteria |
| [Migration](docs/releases/MIGRATION_2.6_to_3.0.md) | Breaking changes from 2.6 |
| [Known Limitations](docs/known_limitations.md) | Honest limits, lighting parity status |
| [Troubleshooting](docs/troubleshooting.md) | Diagnostics, common issues |

---

## License

MIT License - see [LICENSE](LICENSE).

> **DIALux evo** and its assemblies remain subject to their own license terms.
> This tool is an independent open-source utility, not affiliated with or endorsed by DIALux GmbH or Autodesk.

---

## Support

- **Issues**: GitHub Issues (include log + `package_status.json`)
- **Compatibility Reports**: Use `scripts/verify_dialux_version.py` or UI Capabilities screen
- **No proprietary data** in issues unless explicitly permitted