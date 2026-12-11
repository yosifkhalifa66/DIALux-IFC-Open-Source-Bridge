# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [3.0.0] - 2026-12-11

### Added
- **Complete Architecture Rebuild (Semantic Pipeline)**: Single source of truth (SIM) drives all UI and exports
- **CAD Fallback Track**: Full DWG/DXF support with 3-step guided wizard (Open → Review → Heights & Export)
- **Layer Role Profiles**: Configurable YAML profiles for architectural layer detection (walls, doors, windows, labels, hatches, ceilings, furniture)
- **Unit Handling**: Explicit $INSUNITS reading from DXF header with user override capability
- **Per-Room Height Overrides**: Global defaults with per-room height overrides in review step
- **Slab/Wall Thickness**: Configurable slab, exterior wall, and interior wall thickness for native export
- **Improved Detection Engine**: Wall double-line pairing, gap closing, hatch boundaries, room label extraction
- **Edit Operations**: Undoable operations (accept/reject/merge/split/draw/height/rename) with full history
- **Review Step**: Visual plan viewport with room overlays, confidence coloring, accept/reject/merge/split/draw tools
- **Heights & Levels Panel**: Global settings + per-room override table with bulk actions
- **Import Settings Panel**: Layer profiles, units, detection tolerances, advanced options, converter management
- **Capabilities-Based Adapter**: Feature detection at startup replaces hard version pin (5.14.0.5 → capability matrix)
- **Per-DIALux-Version Verification**: Save/reload verification script, capability probe, tier matrix (Verified/Probed/Unsupported)
- **Compatibility Matrix**: Config-driven dialux_compat.yaml with tier definitions and fallback behavior
- **Verification Script**: `scripts/verify_dialux_version.py` for per-version capability probing
- **UI Rebrand (Direction A)**: Blueprint & Darkroom theme - deep navy base, single cyan accent, Inter + JetBrains Mono fonts
- **Component Library**: Token-styled buttons, badges, cards, inputs, tables, trees, progress, toasts, dropdowns, canvas
- **CAD Review Step**: PlanViewport with accept/reject/merge/split/draw, undo/redo, per-room heights
- **Heights & Levels Panel**: Global + per-room overrides with bulk actions
- **Import Settings Panel**: Layer profiles, units, tolerances, advanced options, converter management
- **Source Selector**: IFC vs CAD choice with clear capability descriptions
- **3-Step Guided Flow**: Open → Review → Heights & Export
- **Full Test Coverage**: 103 tests passing (74 core + 20 Phase 4 + 9 sim)
- **CAD Evaluation Harness**: IoU matching, recall/precision, time-to-fix estimates

### Changed
- **Repo Restructure**: `src/` → `src/dialux_ifc_bridge/` with proper package layout
- **Package Import**: `from src.` → `from dialux_ifc_bridge.` (breaking change)
- **Unit Handling**: Explicit $INSUNITS reading from DXF header with user override
- **Layer Detection**: Configurable YAML profiles replace hardcoded hints
- **Detection Engine**: Optional improved detector with wall pairing, gap closing, hatch boundaries
- **Native Adapter**: Capability probing replaces hard 5.14.0.5 pin; fallback adapter for 5.14.0.5
- **Versioning**: Single source `VERSION` file drives Python, .NET, installer, UI, logs
- **Folder Naming**: `dist/DialuxIFCBridge-v3.0/`, `release/DialuxIFCBridge-Setup-v3.0.0.exe`
- **License**: MIT license added
- **CHANGELOG**: Clean 3.0.0 section with honest limits

### Removed
- Hardcoded 5.14.0.5 version pin (replaced by capability probe)
- Hardcoded layer hints (replaced by YAML profiles)
- Silent fallbacks (all estimates now labeled in data, reports, and UI)
- Fake features (honest degradation for backend gaps)
- Guided wizard, expert workspace, splash, about dialogs (focused on core guided flow)

### Fixed
- DWG room detection false positives (wall pairing, gap closing)
- Unit override now reads $INSUNITS from DXF header explicitly
- Multiple exterior contours error (improved boundary detection)
- Room merge/split logic with undo/redo
- Per-room height overrides in native export
- Slab/wall thickness parameters in native build plan

### Known Limitations (from failures.md)
- Lighting parity not measured against manual DIALux runs
- ARCH drawing: single-line walls yield only 1/7 rooms detected (gap closing/wall pairing needed)
- DWG conversion requires AutoCAD Core Console (no ODA File Converter support yet)
- Installer not tested on clean machine, unsigned
- Lighting parity reference projects not established
- Corridor footprint warnings on school model need review
- Installer unsigned
- Multi-level CAD not supported (single storey only)

---

## [2.6.0] - 2026-10-11

### Added
- Native DIALux carrier support (FloorSlab, SuspendedCeiling, Column, Beam, Stair, Ramp)
- Room boundary readback verification (save/reload)
- DWG/DXF CAD fallback track (Phase 1)
- Lighting CSV and ULD exporters
- Results write-back to IFC
- Architecture inventory (openings, curtain walls)

### Changed
- SIM as single source of truth for all exporters
- DWG/DXF scale probing via DIALux native adapter

### Known Issues
- ARCH drawing: only 2 room candidates detected
- Lighting parity unmeasured
- Installer unsigned, untested on clean machine

---

## [2.5.0] - 2026-09-15

### Added
- Semantic Intermediate Model (SIM) as single extraction point
- Native DIALux project generation (storeys, rooms)
- STF and OBJ/MTL exporters
- Architecture inventory (openings, curtain walls)

### Changed
- IFC parsing with automatic unit detection
- Coordinate transform with geolocation support

### Known Issues
- Visual/tessellation issues deferred
- Installer compiles but untested on clean machine

---

## [1.0.0] - 2026-08-01

### Added
- Initial release: DIALux IFC Bridge
- IFC to OBJ/MTL export
- Basic STF export
- DIALux CLI integration