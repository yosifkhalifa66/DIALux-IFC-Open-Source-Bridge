# Compatibility Matrix — DIALux IFC Bridge v3.0

---

## DIALux Version Tiers

| DIALux Version | Tier | Native Export | Multi-Storey | Carriers | Verification |
|----------------|------|---------------|--------------|----------|--------------|
| **5.14.0.5** | ✅ **Verified** | Full | ✅ | All | Automated |
| 5.13.x | 🟡 **Probed** | Partial | ⚠️ Limited | Core | Manual |
| 5.12.x | 🟡 **Probed** | Partial | ⚠️ Limited | Core | Manual |
| < 5.12 | ❌ **Unsupported** | STF/ULD/CSV only | ❌ | None | N/A |

---

## Tier Definitions

### ✅ Verified
- Full test suite passes
- All native carriers supported
- Multi-storey export works
- Automated verification in CI
- Native adapter fully functional

### 🟡 Probed
- Capability probe runs at startup
- Core features work (rooms, basic carriers)
- Advanced features may be missing
- Manual verification recommended
- Graceful degradation active

### ❌ Unsupported
- No native .evo creation
- Falls back to: STF + preview DXF, ULD, CSV
- User must import via DIALux STF/ULD tools

---

## Capability Matrix

| Capability | 5.14.0.5 | 5.13.x | 5.12.x | <5.12 |
|------------|----------|--------|--------|-------|
| **Project creation** | ✅ | ✅ | ✅ | ❌ |
| **Site/Building/Storeys** | ✅ | ✅ | ✅ | ❌ |
| **Room contours** | ✅ | ✅ | ✅ | ❌ |
| **FloorSlab** | ✅ | ✅ | ⚠️ | ❌ |
| **SuspendedCeiling** | ✅ | ✅ | ⚠️ | ❌ |
| **Column** | ✅ | ✅ | ⚠️ | ❌ |
| **Beam** | ✅ | ✅ | ⚠️ | ❌ |
| **Stair** | ✅ | ⚠️ | ❌ | ❌ |
| **Ramp** | ✅ | ⚠️ | ❌ | ❌ |
| **Wall** | ✅ | ✅ | ⚠️ | ❌ |
| **OpeningElement** | ✅ | ✅ | ⚠️ | ❌ |
| **Luminaire** | ✅ | ✅ | ⚠️ | ❌ |
| **Multi-storey** | ✅ | ⚠️ | ❌ | ❌ |
| **Per-room heights** | ✅ | ✅ | ⚠️ | ❌ |
| **Slab/wall thickness** | ✅ | ✅ | ⚠️ | ❌ |
| **ProjectDataService** | ✅ | ⚠️ | ❌ | ❌ |
| **STF export** | ✅ | ✅ | ✅ | ✅ |
| **OBJ/MTL export** | ✅ | ✅ | ✅ | ✅ |
| **ULD export** | ✅ | ✅ | ✅ | ✅ |
| **Lighting CSV** | ✅ | ✅ | ✅ | ✅ |
| **Results write-back** | ✅ | ✅ | ✅ | ✅ |

**Legend**: ✅ Full support • ⚠️ Partial/limited • ❌ Not available

---

## IFC Version Support

| IFC Schema | Spaces | Boundaries | Storeys | Notes |
|------------|--------|------------|---------|-------|
| **IFC4** | ✅ | ✅ (2nd level) | ✅ | Recommended |
| **IFC2x3** | ✅ | ✅ (2nd level) | ✅ | Legacy support |
| **IFC4x3** | ✅ | ✅ | ✅ | Experimental |

### Boundary Levels
| Level | Support | Description |
|-------|---------|-------------|
| **1st Level** | ✅ | Outer boundary of space |
| **2nd Level** | ✅ | Individual bounding elements (walls, slabs) — **preferred** |

---

## CAD Format Support

| Format | Import | Notes |
|--------|--------|-------|
| **DXF** | ✅ Native | ezdxf parser |
| **DWG** | ✅ Via converter | Requires AutoCAD Core Console |
| **DWG (ODA)** | ❌ | Not supported yet |

### Layer Profile Compatibility
| Profile | Formats | Use Case |
|---------|---------|----------|
| `default.yaml` | DXF/DWG | Architectural (walls, doors, windows, labels, hatches) |
| Custom | DXF/DWG | User-defined layer mappings |

---

## Operating System

| OS | Support | Notes |
|----|---------|-------|
| **Windows 10** | ✅ | 64-bit only |
| **Windows 11** | ✅ | 64-bit only |
| Windows 7/8 | ❌ | Not tested |
| Linux/macOS | ❌ | Windows-only (DIALux COM, .NET) |

---

## Python Compatibility

| Python | Support | Notes |
|--------|---------|-------|
| **3.10** | ✅ | Minimum |
| **3.11** | ✅ | Recommended |
| **3.12** | ✅ | Supported |
| **3.13** | ✅ | Supported |
| **3.14** | ✅ | Current CI |

---

## Dependencies Compatibility

| Dependency | Min Version | Tested With | Notes |
|------------|-------------|-------------|-------|
| `customtkinter` | 5.2.0 | 6.0.0 | UI framework |
| `ezdxf` | 1.2.0 | 1.4.5 | CAD parsing |
| `ifcopenshell` | 0.7.0 | 0.9.0.post1 | IFC parsing (LGPL) |
| `pydantic` | 2.0 | 2.14.4 | Data models |
| `pyyaml` | 6.0 | 6.0.4 | Config |
| `shapely` | 2.0 | 2.2.0 | Geometry |
| `pillow` | 9.0 | 13.0.0 | Images |

---

## .NET Runtime Compatibility

| Component | Runtime | Notes |
|-----------|---------|-------|
| Native Adapter | .NET 8.0 (self-contained) | Bundled with bundle |
| DIALux Interop | DIALux 5.14+ | COM-based |

---

## Verification Procedures

### Automated (CI)
```bash
# Run capability probe
python scripts/verify_dialux_version.py --dialux-path "C:\Program Files\DIAL GmbH\DIALux"

# Run full test suite
python -m pytest tests/ -v
```

### Manual Verification Checklist
- [ ] Installer runs without errors
- [ ] App launches, shows correct tier badge
- [ ] IFC import → .evo opens in DIALux
- [ ] CAD import → review → .evo opens
- [ ] Multi-storey IFC exports correctly
- [ ] STF/ULD/CSV exports valid
- [ ] Lighting parity within tolerance

---

## Known Incompatibilities

| Issue | Affected Versions | Workaround |
|-------|-------------------|------------|
| Stair/Ramp export fails | 5.13.x, 5.12.x | Use STF fallback |
| ProjectDataService missing | < 5.14 | Native adapter disabled |
| Multi-storey misaligned | 5.13.x | Manual storey height adjustment |
| DWG converter not found | All | Save as DXF from AutoCAD |

---

## Upgrade Path

| From | To | Action |
|------|-----|--------|
| v2.x | v3.0 | **Breaking**: Update imports (`src.` → `dialux_ifc_bridge.`), reconfigure layer profiles |
| v3.0 | v3.0.x | Drop-in replace; run tests |

See [Migration Guide](releases/MIGRATION_2.6_to_3.0.md) for v2.6 → v3.0 details.