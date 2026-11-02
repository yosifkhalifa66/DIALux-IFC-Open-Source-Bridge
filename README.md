# DIALux IFC Bridge 2.6

DIALux IFC Bridge converts selected IFC storeys, room boundaries, and represented building products into a native DIALux evo project. It also exports an OBJ/MTL reference model and audit sidecars.

## What it produces

- A native `.evo` project with a site, building, levels, room contours, and per-product IFC mesh objects grouped by storey.
- A separate OBJ/MTL architectural reference model.
- DXF room geometry and JSON sidecars for room and architecture traceability.
- A package status manifest reporting completed steps, warnings, or errors.
- A retained DWG/DXF floor-plan backend that can detect draft room regions, estimate an exterior contour, and create a native one-storey DIALux `.evo`; this backend is currently hidden from the desktop UI while room detection is refined.

The native `.evo` creates a DIALux storey boundary contour for each selected IFC room and associates every contour with its native calculation space; the exporter checks these associations after save/reload. Represented IFC products such as walls, slabs, doors, windows, and furniture are added as separate native DIALux generic geometry mesh objects and checked after reload. Their IFC GlobalIds, types, storeys, and triangle counts are recorded in the room audit. These objects are tessellated meshes, not parametric DIALux wall/slab/window/door objects. IFC face colors and transparency are preserved, but they are not mapped to verified DIALux reflectance or lighting behavior. IFC light-fixture geometry can be included as a mesh, but it is not a photometric DIALux luminaire and provides no imported luminaire data. Unsupported products are listed in `package_status.json`. The native adapter uses DIALux evo project data assemblies from an installed DIALux evo version compatible with the pinned API (5.14.0.5). The build does not redistribute DIALux assemblies.

The DWG/DXF backend supports one 2D floor plan at a time. DWG conversion uses a local AutoCAD Core Console installation; a DXF can be opened directly without AutoCAD. Before generating geometry, the backend measures the effective drawing scale applied by DIALux and shifts generated contours from the CAD file's model-space lower-left extents to DIALux's normalized drawing origin. This keeps room contours, the exterior shell, STF, and preview registered to the embedded CAD rather than merely matching its scale. It also filters nested ceiling and other nonarchitectural layers when architectural layers are identifiable. A native one-storey `.evo` embeds the original DWG/DXF and, when plausible closed room regions are detected, includes native room contours, a contour-based shell, and floor slab; the saved project is verified after reload and opened directly in DIALux evo. Detected rooms and the exterior contour remain estimates; interior walls, doors, windows, and multiple storeys are not reconstructed. Automatic DWG/DXF import is currently hidden from the desktop UI while room detection is refined; its backend is retained.

The supplied ARCH DWG exposed a scale mismatch and unreliable draft rooms in the prior build. The revised extractor now generates an exterior outline from its selected plan linework, but still finds only two room candidates, which is not a complete building layout. Automatic room reconstruction for that drawing remains unresolved; successful object-count/readback checks alone are not visual validation.

## Requirements

- Windows 10/11, 64 bit.
- DIALux evo installed for native project creation.
- AutoCAD installed for direct DWG conversion (or save the DWG as DXF first).
- The packaged build includes the .NET 8 runtime for its native adapter.

For development, install `requirements.txt`. To create the Windows bundle, install `requirements-build.txt`, .NET SDK 8, DIALux evo, and Inno Setup 6, then run:

```powershell
python build_exe.py
```

Set `DIALUX_INSTALL_DIR` if DIALux is installed outside its standard location. The application bundle is written to `dist/DialuxIFCBridge`; the setup executable is written to `release/` when Inno Setup is available.

## Use

Run `main.py` from a development checkout or launch `DialuxIFCBridge.exe` from the installed bundle. Select an IFC file, review detected levels and rooms, choose an output folder, and start export. Native IFC mesh creation is enabled by default and can be turned off in BIM Conversion Settings. Keep the OBJ and MTL sidecar together if you need the separate reference model.

After export, inspect `package_status.json` in the output folder. A `PARTIAL` status means some deliverables were not produced; warnings and error details are included in that file and the application log. Do not treat partial outputs as a complete package.

## Evidence and limits

The v2.5 IFC baseline was verified with a 108-room, two-level IFC2X3 school model. Native save/reload verification confirmed 108 room contours and 2,385 generic geometry elements representing 355,942 triangles; two unsupported grid products were reported. The IFC model is not redistributed in this repository or release archive. This single corpus does not establish broad IFC compatibility or lighting-calculation parity with a manually authored DIALux project.

For v2.6 CAD calibration, the Police Station reference yielded 78 ground-floor and 73 first-floor candidate rooms; detected exterior outline areas were within 3% of the saved 1,562 m² reference. Candidate counts and area agreement do not establish complete visual reconstruction. The supplied ARCH DWG currently yields only two room candidates, so its automatic room reconstruction remains unresolved.

Lighting parity requires measured data from both a manual DIALux reference and the generated DIALux project, using the same recorded luminaire, calculation, and material controls. The comparator in `tools/lighting_parity_compare.py` marks missing measurements as incomplete, rejects mismatched controls, and does not invent results. See `docs/lighting_parity_workflow.md`, `docs/lighting_parity_test_set.md`, and `experiments/` for the protocol and evidence.

## Verification

The v2.5 baseline's native adapter self-test and 108-room IFC output were saved and reload-verified. The v2.6 core test suite contains 74 passing tests; Python compilation and patch whitespace checks pass. The Windows application bundle and 2.6.0 installer compile successfully. Lighting parity remains incomplete pending matched measured DIALux runs. Parametric architectural elements, verified native material mapping, photometric luminaire import, complete DWG room reconstruction, and clean-machine installer validation remain outstanding. See `failures.md` and `RELEASE_NOTES_2.6.0.md` for details.

## Troubleshooting

- See the [v2.6 Everyday Troubleshooting Guide](DIALux_IFC_Bridge_2.6_Troubleshooting_Guide.md) for user-focused diagnostics and the current DWG/DXF UI limitation.
- If native project creation cannot find DIALux, install evo or set `DIALUX_INSTALL_DIR` during development/build.
- If IFC geometry is invalid or unsupported, review the application log and the package status manifest; no deliverable should be assumed complete after a failure.
- Include the relevant log and `package_status.json` when reporting a reproducible issue. Do not include proprietary IFC data unless permitted.

## License

See `LICENSE`. DIALux evo and its assemblies remain subject to their own license terms.
