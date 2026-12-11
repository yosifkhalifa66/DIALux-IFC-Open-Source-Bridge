# Known Limitations — DIALux IFC Bridge v3.0

---

> **Honest degradation**: This document lists known gaps. Where features are limited, the UI and data explicitly label estimates/fallbacks rather than silently degrading.

---

## Lighting

| Limitation | Impact | Status |
|------------|--------|--------|
| **No measured lighting parity** | Lighting calculations not validated against manual DIALux runs | 🔴 Blocking for certified designs |
| **EN 12464-1 room types** | Limited to config subset; custom types not editable in UI | 🟡 Workaround: edit `config/en12464_rooms.yaml` |
| **Daylight factors** | Not calculated | 🔴 Not implemented |
| **Glare analysis** | Not calculated | 🔴 Not implemented |

---

## CAD Fallback (DWG/DXF)

| Limitation | Impact | Status |
|------------|--------|--------|
| **ARCH drawings: low recall** | Single-line walls yield ~14% recall (1/7 rooms) | 🔴 Needs wall pairing + gap closing improvements |
| **DWG converter** | Requires AutoCAD Core Console; ODA File Converter not supported | 🟡 Workaround: Save as DXF |
| **Multi-level CAD** | Single storey only | 🔴 Not implemented |
| **Curved boundaries** | Polyline arcs approximated as segments | 🟡 Acceptable for most cases |
| **Xrefs / blocks** | Not exploded; content ignored | 🟡 Flatten before import |
| **3D faces / solids** | Only 2D geometry used | 🔴 By design (floor plan focus) |
| **Custom layer profiles** | No UI editor; must edit YAML | 🟡 Workaround: edit YAML directly |

### Recall Benchmarks (Internal)

| Dataset | Recall | Precision | Notes |
|---------|--------|-----------|-------|
| Police Station (architectural) | 96% | 94% | Good closed boundaries |
| ARCH Drawing (single-line) | 14% | 67% | Needs C3 improvements |
| School Model | 78% | 82% | Corridor warnings |

---

## IFC Pipeline

| Limitation | Impact | Status |
|------------|--------|--------|
| **IFC4x3** | Partial support; not fully validated | 🟡 Experimental |
| **IfcOpeningElement** | Limited to door/window types | 🟡 Other types ignored |
| **IfcCurtainWall** | Geometry only; no native carrier mapping | 🟡 Exported as generic |
| **Complex geometry** | B-rep / advanced CSG may fail | 🔴 Use tessellated fallback |
| **Georeferencing** | Site lat/long extracted; not used in DIALux | 🟡 DIALux doesn't support |
| **Property sets (Psets)** | Only standard Qto extracted | 🟡 Custom Psets ignored |

---

## Native Export

| Limitation | Impact | Status |
|------------|--------|--------|
| **DIALux 5.14.0.5 only verified** | Other versions: probed/unsupported | 🟡 See [Compatibility](compatibility.md) |
| **Stair/Ramp carriers** | Only on 5.14+; fail silently on older | 🟡 Falls back to STF |
| **ProjectDataService** | Only on 5.14+ | 🟡 Graceful degradation |
| **Multi-storey** | Only verified on 5.14.0.5 | 🟡 Probed versions may misalign |
| **Custom materials** | Only standard DIALux materials | 🟡 No custom material import |
| **Luminaire photometry** | Only ULD export; not embedded in .evo | 🟡 Import ULD separately |
| **Daylight openings** | Window geometry exported; no daylight calc | 🔴 DIALux limitation |
| **HVAC / MEP** | Not exported | 🔴 Out of scope |

---

## UI / UX

| Limitation | Impact | Status |
|------------|--------|--------|
| **No dark/light auto-switch** | Manual toggle only | 🟡 Planned |
| **No keyboard shortcuts** in IFC path | CAD path has shortcuts | 🟡 Planned |
| **No project templates** | Start from scratch each time | 🟡 Planned |
| **No batch processing UI** | CLI only | 🟡 See Developer Guide |
| **Large project performance** | >500 rooms may lag | 🟡 Optimize: disable live preview |
| **Accessibility** | Not WCAG 2.1 AA audited | 🟡 Planned |
| **High DPI** | Some icons blurry at 150%+ | 🟡 Vector icons planned |

---

## Installation & Distribution

| Limitation | Impact | Status |
|------------|--------|--------|
| **Unsigned installer** | Windows SmartScreen warning | 🔴 Needs code signing cert |
| **No auto-update** | Manual re-download | 🟡 Planned |
| **No portable .zip on GitHub** | Download source → extract dist | 🟡 Add to release assets |
| **Large bundle size** | ~237 MB (includes tzdata, ifcopenshell) | 🟡 Could trim test files |
| **No MSI** | Inno Setup .exe only | 🟡 If enterprise needs |

---

## Testing & Validation

| Gap | Impact | Status |
|-----|--------|--------|
| **No lighting parity dataset** | Cannot validate lux levels | 🔴 Need reference projects |
| **No automated visual regression** | Manual visual check only | 🟡 Screenshot diff planned |
| **Limited IFC test corpus** | ~10 models | 🟡 Expand |
| **No CI on DIALux versions** | Manual verification only | 🟡 Need DIALux in CI |

---

## Security

| Issue | Impact | Status |
|-------|--------|--------|
| **No sandboxing** | Full file system access | 🔴 By design (local tool) |
| **No input sanitization** for IFC/DXF | Trusted files only | 🟡 Warning in docs |
| **No telemetry** | None | ✅ Intentional |

---

## Prioritized Roadmap

| Priority | Item | Target |
|----------|------|--------|
| **P0** | Lighting parity reference projects | v3.1 |
| **P0** | Code signing certificate | v3.1 |
| **P1** | ARCH drawing recall > 50% | v3.2 |
| **P1** | Multi-storey on probed versions | v3.2 |
| **P1** | Auto-update mechanism | v3.2 |
| **P2** | Batch processing UI | v3.3 |
| **P2** | ODA File Converter support | v3.3 |
| **P2** | Dark/light auto-switch | v3.3 |

---

## Reporting New Limitations

Found a gap not listed here?

1. Check [GitHub Issues](https://github.com/yosifkhalifa66/DIALux-IFC-Open-Source-Bridge/issues)
2. If new: file issue with:
   - Steps to reproduce
   - Expected vs actual behavior
   - Log snippet (with `DIALUX_IFC_DEBUG=1`)
   - **No proprietary models** unless explicitly permitted

---

## Version History of This Document

| Version | Date | Changes |
|---------|------|---------|
| 3.0.0 | 2026-12-11 | Initial v3.0 baseline |