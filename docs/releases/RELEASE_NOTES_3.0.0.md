# DIALux IFC Bridge v3.0.0

**Release Date:** 2026-12-11

---

## 🎯 What's New in v3.0

### 🏗️ Complete Architecture Rebuild (Semantic Pipeline)
- **Single Source of Truth**: Semantic Intermediate Model (SIM) drives all UI and exports
- **Complete Rebuild**: Clean architecture with `src/dialux_ifc_bridge/` package structure

### 🏗️ CAD Fallback Track (Complete Rebuild)
- **3-Step Guided Wizard**: Open → Review → Heights & Export
- **Visual Review Step**: Plan viewport with room overlays, confidence coloring, accept/reject/merge/split/draw
- **Heights & Levels Panel**: Global defaults + per-room overrides with bulk actions
- **Import Settings**: Layer profiles, units, detection tolerances, converter management
- **Improved Detector**: Wall pairing, gap closing, hatch boundaries, room labels (optional)

### 🏛️ Native DIALux Export (Enhanced)
- **Per-Room Heights**: Global defaults + per-room overrides
- **Slab/Wall Thickness**: Configurable slab, exterior/interior wall thickness
- **Multi-Level Support**: Multi-storey IFC with proper storey heights

### 🔌 Multi-DIALux Version Support
- **Capability Probing**: Feature detection at startup replaces hard version pin
- **Three Tiers**: Verified / Probed / Unsupported with clear UI badges
- **Graceful Degradation**: Fallbacks for missing capabilities (generic geometry, STF/ULD/CSV)
- **Per-Version Verification**: Save/reload verification script, capability probe
- **Compatibility Matrix**: `config/dialux_compat.yaml` with tier matrix

### 🎨 UI Rebrand (Direction A: Blueprint & Darkroom)
- **Theme**: Deep navy base `#0b1426`, single cyan accent `#00d084`
- **Typography**: Inter (UI) + JetBrains Mono (IDs/numbers)
- **Component Library**: Token-styled buttons, badges, cards, inputs, tables, canvas
- **Dark/Light Themes**: Full component states, WCAG AA contrast

### 🧪 Quality Assurance
- **103 Tests Passing**: 74 core + 20 Phase 4 + 9 sim
- **CAD Evaluation Harness**: IoU matching, recall/precision, time-to-fix
- **Per-DIALux-Version Verification**: Save/reload, visual, lighting parity
- **Regression Tests**: Semantic readback, GUID traceability, Qto validation

---

## 📦 Downloads

| Asset | Size | Description |
|-------|------|-------------|
| `DialuxIFCBridge-Setup-3.0.0.exe` | ~67 MB | Windows installer (Inno Setup) |
| `DialuxIFCBridge-v3.0-portable.zip` | ~237 MB | Portable bundle (run without install) |

> **Note**: The portable bundle is available in the `dist/` folder of the source tree. Download the source code (zip/tar.gz) from this release page to get it.

---

## 🚀 Quick Start

### Installer (Recommended)
1. Download `DialuxIFCBridge-Setup-3.0.0.exe`
2. Run the installer
3. Launch "DIALux IFC Bridge" from Start Menu

### Portable
1. Download source code (zip) from this release
2. Extract and run `dist/DialuxIFCBridge-v3.0/DialuxIFCBridge-v3.0.exe`

### Requirements
- **OS**: Windows 10/11, 64-bit
- **DIALux evo**: Required for native `.evo` creation (Verified: 5.14.0.5)
- **AutoCAD**: Optional - for DWG conversion (or save as DXF)

---

## 📋 Key Changes from v2.6

### Breaking Changes
| Before (v2.6) | After (v3.0) |
|---------------|--------------|
| `from src.module import ...` | `from dialux_ifc_bridge.module import ...` |
| Hardcoded 5.14.0.5 pin | Capability probing (tier matrix) |
| Hardcoded layer hints | YAML layer profiles (`config/cad_layer_profiles/`) |

### Migration Guide
See [MIGRATION_2.6_to_3.0.md](docs/releases/MIGRATION_2.6_to_3.0.md) for full details.

---

## ⚠️ Known Limitations
- Lighting parity not measured against manual DIALux runs
- ARCH drawings: single-line walls yield low recall (~14%)
- DWG conversion requires AutoCAD Core Console (no ODA File Converter)
- Installer is unsigned (Windows SmartScreen warning expected)
- Multi-level CAD not supported (single storey only)

See [Known Limitations](docs/known_limitations.md) for full list.

---

## 📄 License
MIT License — see [LICENSE](LICENSE)

> **Independent tool.** This is an independent open-source tool, not affiliated with or endorsed by DIALux GmbH or Autodesk.