# Changelog

## 2.6.0 — released (2026-11-02)

- Refreshes the desktop action bar and limits the desktop workflow to IFC while DWG/DXF room detection is refined; the DWG/DXF backend remains in the codebase.
- Adds local DWG conversion through AutoCAD Core Console and direct DXF input.
- Adds a one-storey native `.evo` workflow embedding the original DWG/DXF, detected room contours, a contour-based exterior shell, and floor slab; verifies successful projects after save/reload.
- Probes each source drawing in DIALux before extracting CAD geometry and aligns generated contours and previews to the scale DIALux actually applies; excludes identifiable nested ceiling/nonarchitectural layers from plan linework.
- Offsets generated DWG/DXF contours by the source model-space lower-left extents to match DIALux's normalized CAD drawing origin; retains the original geometry grid phase so alignment does not alter room detection.
- Sets a DIALux IFC Bridge icon on the Windows taskbar while preserving the existing small window icon and in-app logo; keeps the installer icon generic and displays the author as "Eng. Yosif Khalifa".
- Updates the everyday troubleshooting guide for v2.6, including the intentionally hidden DWG/DXF UI and current room-detection limitations.
- Corrects native CAD import completion handling: DIALux `StartImport` is synchronous and reports success through its return value; it does not raise the declared finish event.
- Compensates the generated building height for its 0.2 m floor slab so the configured 3.0 m room height survives native save/reload.
- Adds configurable source units, room height, and minimum room area; reports when selected units disagree with the drawing header.
- Snaps CAD linework to a 1 mm grid before polygonizing, lowers default room filters to 0.5 m²/0.5 m, and builds the exterior contour from wall lines or selected plan linework when no wall layer exists. The Police reference now produces 78 ground-floor and 73 first-floor candidate rooms; the detected exterior outlines are within 3% of the saved 1,562 m² reference area.
- Adds `ezdxf` to the runtime and packaged application dependencies.
- Preserves IFC face color/transparency and strengthens native geometry save/reload verification.
- Earlier ARCH archive readback found 86 draft rooms, but visual inspection showed they were mis-scaled and unrelated to the source plan; that count is not considered successful validation. Scale calibration measures 0.1 for the supplied ARCH DWG. The revised detector currently finds only two room candidates, so complete automatic room reconstruction for this file remains unresolved.
- DWG room contours and the exterior outline are estimates requiring review; interior walls, doors, windows, and multiple storeys are not reconstructed.

## 2.5.0 — released

- Establishes explicit v2.5 versioning across the application and exports.
- Makes package completion and partial failures visible in `package_status.json`.
- Stages and verifies native project output before replacing final deliverables.
- Resolves rooms assigned to a non-matching IFC storey before filtering the selected levels.
- Requires native room-boundary contour-to-space associations to survive save/reload and reports those counts in the UI/package status.
- Makes lighting parity comparison evidence-driven; absent metrics remain incomplete instead of being filled with assumed values.
- Adds paired reference/generated measurement templates with exact control-sheet matching and room GlobalId scoping.
- Clarifies that native DIALux room spaces and OBJ architectural context are separate outputs.
- Adds selected IFC products as per-product native DIALux generic mesh objects, preserving storey placement and IFC identity in the audit.
- Adds reload verification for every native mesh object and records mesh/triangle counts and skipped products.
- Adds a UI switch for native IFC mesh generation, enabled by default.
- Verifies 2,385 native IFC mesh objects and 355,942 triangles alongside all 108 school room contours in the reloaded project.
- Updates the interface copy to describe the actual output and its limitations.
- Compiles the Windows application bundle and 2.5.0 installer; validates the native adapter with a saved and re-opened two-level sample project.
- Runs the included 108-room IFC through OBJ, architecture inventory, and native project export; save/reload verification confirms 108 room contours and 108 associated spaces.

The project owner manually confirmed that the 2.5 build works. Visual and tessellation issues are known and deferred to a later version. Lighting parity and the technical limits in `failures.md` remain open.
