# DIALux IFC Bridge 2.6.0

## Highlights

- Refines IFC mesh appearance by preserving face colors and transparency and strengthens native mesh save/reload verification.
- Corrects native room height handling for the generated floor slab so configured room heights survive project save/reload.
- Adds a DWG/DXF floor-plan backend that probes DIALux's effective drawing scale, aligns generated contours to DIALux's normalized drawing origin, filters identifiable non-plan layers, and can create a one-storey native EVO embedding the source drawing, detected rooms, estimated exterior shell, and slab.
- Adds AutoCAD Core Console conversion for DWG and direct DXF input, along with configurable units, room height, minimum room area, and drawing-unit mismatch warnings.
- Refreshes the interface theme and action bar, adds the author credit “Eng. Yosif Khalifa,” applies custom taskbar branding without changing the in-app logo, and uses the generic Inno Setup installer icon.
- Adds the `ezdxf` runtime dependency and updates the Windows application and installer packaging.
- Updates the everyday troubleshooting guide for v2.6, including the intentionally hidden DWG/DXF UI and current room-detection limitations.

## Known limitations

- DWG/DXF import is intentionally hidden from the desktop UI while room detection is refined; its backend remains in the codebase.
- The DWG/DXF workflow handles one 2D floor plan at a time. Detected rooms and the exterior outline are estimates; interior walls, doors, windows, and multiple storeys are not reconstructed.
- The supplied Police Station reference yielded 78 ground-floor and 73 first-floor candidate rooms, with detected exterior outline areas within 3% of the saved 1,562 m² reference. Candidate counts do not establish complete visual reconstruction.
- The supplied ARCH DWG currently yields only two room candidates. Its automatic room reconstruction remains unresolved.
- IFC mesh exports are tessellated generic geometry objects, not parametric DIALux building elements. Imported light-fixture meshes are not photometric luminaires.

## Validation

- Core test suite: 74 tests passed.
- Python compile check and `git diff --check`: passed.
- Windows bundle and installer built with the local DIALux evo 5.14.0.5 installation, .NET 8 SDK, and Inno Setup 6.
