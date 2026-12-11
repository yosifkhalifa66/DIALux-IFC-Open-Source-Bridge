# Troubleshooting — DIALux IFC Bridge v3.0

---

## Quick Diagnostics

| Symptom | Likely Cause | First Check |
|---------|--------------|-------------|
| App won't start | Missing DIALux / Python | Run `python run_ui.py` from terminal |
| "DIALux not found" | DIALux not installed or non-standard path | Set `DIALUX_INSTALL_DIR` env var |
| No rooms detected (CAD) | Layer profile mismatch | Check Import Settings → Layer Profile |
| "Multiple exterior contours" | Overlapping boundaries | Use Review step → Merge tool |
| .evo won't open in DIALux | Version mismatch / corrupt | Check tier badge; try STF fallback |
| Installer fails | Missing .NET / Inno Setup | Install .NET SDK 8.0, Inno Setup 6 |

---

## Error Codes & Messages

| Error | Meaning | Resolution |
|-------|---------|------------|
| `DIALUX_NOT_FOUND` | DIALux evo not detected | Install DIALux evo; set `DIALUX_INSTALL_DIR` |
| `INVALID_IFC` | IFC file corrupt / unsupported | Validate with IfcOpenShell; try IFC4 |
| `NO_ROOMS_DETECTED` | CAD detection found nothing | Check layer profile; verify closed boundaries |
| `MULTIPLE_EXTERIOR` | >1 outer boundary per floor | Use Review → Merge; ensure single outer loop |
| `CAPABILITY_MISMATCH` | DIALux version lacks feature | Tier badge shows probed; use STF fallback |
| `NATIVE_ADAPTER_FAILED` | .NET adapter build failed | Check .NET SDK; DIALux assemblies match |
| `INSUNITS_MISMATCH` | DXF units don't match drawing | Override units in Import Settings |
| `CONVERTER_NOT_FOUND` | DWG converter missing | Install AutoCAD Core Console; or use DXF |

---

## Common Issues by Category

### Installation & Launch

**App crashes on startup**
```bash
# Run from terminal to see error
python run_ui.py
```
- Check Python 3.10+
- Reinstall deps: `pip install -e .[build]`
- Delete `.venv` and recreate

**Windows SmartScreen blocks installer**
- Click "More info" → "Run anyway"
- Or: Right-click → Properties → Unblock

**DIALux not detected**
```cmd
set DIALUX_INSTALL_DIR=C:\Program Files\DIAL GmbH\DIALux
```
Or install DIALux to default path.

---

### IFC Import Issues

**"No spaces found in IFC"**
- Ensure model has `IfcSpace` or `IfcZone` entities
- Check spaces are assigned to storeys (`IfcRelAggregates`)
- Use IFC4 with 2nd-level boundaries for best results

**"Storey elevations wrong"**
- IFC storey elevation (`IfcBuildingStorey.Elevation`) may be relative
- App infers from space floor geometry if missing
- Manually adjust in review if needed

**"Geometry validation failed"**
- Self-intersecting polygons → fix in CAD authoring tool
- Non-manifold edges → clean in IFC authoring
- Zero-area spaces → remove or merge

**"Large coordinate values"**
- IFC far from origin → app rebases to centroid
- Check `coordinate_transform.py` for transform limits

---

### CAD Import Issues

**"No rooms detected"**
| Check | Action |
|-------|--------|
| Layer profile | Match your layer names to `config/cad_layer_profiles/default.yaml` |
| Closed boundaries | Ensure room boundaries are closed polylines |
| Units | Override units if DXF $INSUNITS missing/wrong |
| Min area | Increase if tiny rooms filtered out |

**"Wrong room shapes"**
- Use **Improved Detector** (Import Settings → Use Improved Detector)
- Adjust: Gap Close Tolerance, Wall Pair Tolerance
- Use Hatch Boundaries if rooms have hatch patterns

**"Room labels not detected"**
- Put text/mtext on dedicated "labels" layer
- Enable "Extract Room Labels" in Import Settings
- Labels must be inside or near room boundaries

**"DWG conversion fails"**
- Install **AutoCAD Core Console** (free from Autodesk)
- Or: Open DWG in AutoCAD → Save As → DXF
- ODA File Converter not supported yet

---

### Native Export Issues

**.evo won't open in DIALux**
| Check | Action |
|-------|--------|
| Tier badge | If "Probed" or "Unsupported", use STF fallback |
| DIALux version | Must match or exceed capability requirements |
| Corrupt .evo | Delete output folder; re-export |

**"Native adapter build failed"**
- Requires .NET SDK 8.0+
- DIALux assemblies must match probed version
- Clean `build/` and `native/obj/` and retry

**"Multi-storey export broken"**
- Only fully verified on 5.14.0.5
- On probed versions: manual storey height adjustment may be needed

**"Per-room heights ignored"**
- Ensure `per_room_heights` dict keys match room names exactly
- Check tier supports per-room heights (5.14+)

---

### CAD Review Issues

**"Can't merge rooms"**
- Rooms must share a boundary segment
- Select both → Merge tool

**"Split tool not working"**
- Click two points on room boundary to define split line
- Line must cross room completely

**"Undo not working"**
- Each edit operation is recorded
- Max history: 50 operations
- Check `cad/edit_ops.py` for history limit

---

### Performance Issues

**Slow IFC parsing (>30s)**
- Large models: enable `IfcOpenShell` caching
- Disable unnecessary geometry extraction
- Use `IfcOpenShell` 0.9+ for speed improvements

**Slow CAD detection**
- Disable "Improved Detector" for simple plans
- Reduce gap close tolerance
- Use simpler layer profile

**Memory issues (large models)**
- Close other apps
- Increase Windows virtual memory
- Process floor-by-floor for multi-storey

---

## Logging & Debugging

### Enable Debug Logs
```bash
# Environment variable
set DIALUX_IFC_DEBUG=1
python run_ui.py
```

### Log Locations
| Environment | Location |
|-------------|----------|
| Dev (source) | Console output |
| Bundle | `%LOCALAPPDATA%\DIALuxIFCBridge\logs\` |
| Installer | `%TEMP%\DIALuxIFCBridge_Install.log` |

### Key Log Categories
| Logger | What It Covers |
|--------|----------------|
| `dialux_ifc_bridge.ifc_parser` | IFC parsing, space extraction |
| `dialux_ifc_bridge.dwg_importer` | DWG/DXF import, detection |
| `dialux_ifc_bridge.native_exporter_v2` | Native .evo creation |
| `dialux_ifc_bridge.adapters` | DIALux capability probe |
| `ui.views.cad_review_step` | CAD review operations |

---

## Getting Help

### Before Filing an Issue
1. Run with `DIALUX_IFC_DEBUG=1`
2. Note: OS, Python, DIALux versions
3. Include relevant log snippet
4. **No proprietary models** unless explicitly permitted

### Useful Diagnostic Commands
```bash
# Environment check
python -c "import dialux_ifc_bridge; print(dialux_ifc_bridge.__version__)"

# Capability probe
python scripts/verify_dialux_version.py

# Test IFC parsing
python -c "
from dialux_ifc_bridge.ifc_parser import IfcModelInspector
i = IfcModelInspector('path/to/model.ifc')
i.parse()
print(f'Storeys: {len(i.storeys)}, Spaces: {len(i.spaces)}')
"

# Test CAD import
python -c "
from dialux_ifc_bridge.dwg_importer import DwgRoomImporter
importer = DwgRoomImporter()
result = importer.export('plan.dxf', 'output/')
print(f'Rooms: {len(result.rooms)}')
"
```

### Support Channels
- **GitHub Issues**: Bug reports, feature requests
- **GitHub Discussions**: Questions, workflow help
- **No email/private support** — keep it public

---

## FAQ

**Q: Can I use this without DIALux installed?**
A: Yes — CAD path works; IFC→STF/ULD/CSV exports work. Native .evo requires DIALux.

**Q: Does it support Revit/RVT directly?**
A: No — export to IFC from Revit first.

**Q: Can I automate batch processing?**
A: Yes — use Python API directly:
```python
from dialux_ifc_bridge import DwgRoomImporter, DialuxNativeProjectExporterV2
```

**Q: Why is my installer unsigned?**
A: Code signing certificate not yet obtained. Windows SmartScreen warning is expected.

**Q: Can I contribute a new layer profile?**
A: Yes — add YAML to `config/cad_layer_profiles/` and submit PR.

**Q: Why no Linux/macOS support?**
A: DIALux evo and COM interop are Windows-only. Core Python package is cross-platform.