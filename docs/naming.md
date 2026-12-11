# Naming Conventions — DIALux IFC Bridge v3.0

---

## Purpose

Consistent naming prevents bugs, aids navigation, and enables automation (linting, refactoring, CI checks).

---

## Files & Directories

| Type | Convention | Examples |
|------|------------|----------|
| **Directories** | `lowercase` or `kebab-case` | `src/`, `cad_layer_profiles/`, `test-data/` |
| **Python modules** | `snake_case.py` | `dwg_importer.py`, `native_exporter_v2.py` |
| **Python packages** | `snake_case` (dir with `__init__.py`) | `cad/`, `adapters/`, `sim/` |
| **Config files** | `snake_case.yaml` / `.json` | `dialux_compat.yaml`, `colors.json` |
| **Markdown docs** | `kebab-case.md` | `user-guide.md`, `known-limitations.md` |
| **Scripts** | `snake_case.py` / `kebab-case.sh` | `build.py`, `verify_dialux_version.py` |
| **Test files** | `test_<module>.py` | `test_core.py`, `test_phase4_verification.py` |
| **Build outputs** | `PascalCase` (not tracked) | `dist/DialuxIFCBridge-v3.0/` |
| **Installer** | `PascalCase-Setup-vX.Y.Z.exe` | `DialuxIFCBridge-Setup-3.0.0.exe` |

### Forbidden Patterns
- ❌ Spaces: `my file.py`
- ❌ CamelCase files: `MyFile.py`
- ❌ Windows reserved: `CON`, `PRN`, `AUX`, `NUL`, `COM1-9`, `LPT1-9`
- ❌ Case-only collisions: `Readme.md` + `README.md`
- ❌ Version in filename (except installer): `dwg_importer_v2.py`
- ❌ `copy/`, `final/`, `new/`, `old/`, `backup/`, `temp/`, `(1)` suffixes

---

## Python Code

### Modules & Packages
```python
# Module: snake_case
from dialux_ifc_bridge import dwg_importer

# Package: snake_case (directory)
from dialux_ifc_bridge.cad import detection_improvements
```

### Classes
```python
# PascalCase
class DwgRoomImporter:
    pass

class SimModel:
    pass

class DialuxNativeProjectExporterV2:
    pass
```

### Functions & Methods
```python
# snake_case
def export_rooms(self, source_path: str, output_dir: str) -> dict:
    pass

def load_layer_profile(name: str) -> CADLayerProfile:
    pass
```

### Variables & Parameters
```python
# snake_case
source_unit = "metres"
room_height_m = 3.0
per_room_heights = {"Office": 3.5}
```

### Constants
```python
# UPPER_SNAKE_CASE
DEFAULT_ROOM_HEIGHT_M = 3.0
MAX_GAP_TOLERANCE_M = 0.05
DIALUX_MIN_VERSION = "5.14.0.5"
```

### Type Variables & Generics
```python
# PascalCase for TypeVars
T = TypeVar("T")
RoomDict = Dict[str, Any]
```

### Private / Internal
```python
# Single leading underscore
_internal_cache = {}
def _parse_dxf_layers(self) -> List[str]:
    pass

# Double underscore for name mangling (avoid unless needed)
__private_attr = None
```

---

## Configuration (YAML/JSON)

### Keys
```yaml
# snake_case
dialux_version: "5.14.0.5"
layer_profile: "default"
min_room_area_m2: 0.5
override_unit: "metres"
```

### Nested Structure
```yaml
# Consistent nesting with snake_case
detection_config:
  gap_close_enabled: true
  gap_close_tolerance_m: 0.05
  wall_pair_enabled: true
  wall_pair_tolerance_m: 0.3
```

---

## UI Components

### Component Classes
```python
# PascalCase + Component suffix
class PrimaryButton(ctk.CTkButton):
    pass

class PlanViewport(ctk.CTkCanvas):
    pass
```

### Token References
```python
# In theme.py / component code
colors.accent.value
spacing.md
radius.lg
typography.body
```

---

## Git & Version Control

### Branch Names
```bash
# feature/description
feature/cad-wall-pairing
feature/multi-storey-export

# fix/description
fix/cad-gap-closing
fix/ifc-storey-elevation

# chore/description
chore/update-dependencies
chore/cleanup-tests
```

### Commit Messages
```bash
# Conventional Commits
feat(cad): add wall pairing detection
fix(ifc): handle missing storey elevation
docs(v3): add user guide
chore(deps): update ifcopenshell to 0.9
```

### Tags
```bash
# Semantic versioning
v3.0.0
v3.0.1
v3.1.0
```

---

## Testing

### Test Files
```python
# test_<module>.py
test_core.py
test_phase4_verification.py
```

### Test Classes
```python
# PascalCase + Tests suffix
class DwgRoomImporterTests(unittest.TestCase):
    pass

class SimModelTests(unittest.TestCase):
    pass
```

### Test Methods
```python
# test_<what>_<condition>
def test_detects_small_room_and_snaps_submillimeter_wall_gaps(self):
    pass

def test_rejects_unknown_units(self):
    pass
```

---

## Config & Environment

### Environment Variables
```bash
# UPPER_SNAKE_CASE with project prefix
DIALUX_INSTALL_DIR
DIALUX_IFC_DEBUG
CAD_TEST_DATA_DIR
```

### Config Files
```bash
# snake_case with .yaml/.json
config/dialux_compat.yaml
config/cad_layer_profiles/default.yaml
resources/tokens/colors.json
```

---

## Build & Release

### Output Directories
```
dist/DialuxIFCBridge-v3.0/          # Bundle
release/DialuxIFCBridge-Setup-v3.0.0.exe  # Installer
build/                               # Temp (git-ignored)
```

### Version Strings
```python
# In VERSION file, pyproject.toml, .csproj
3.0.0          # Semantic
3.0.0-dev      # Development
3.0.0-rc1      # Release candidate
```

---

## Enforcement

### Automated Checks
```bash
# Run hygiene check (enforces naming, no generated files, etc.)
python scripts/hygiene_check.py

# Lint
ruff src/ tests/ ui/ scripts/

# Format
black src/ tests/ ui/ scripts/
```

### CI Rules
- No files matching forbidden patterns
- All Python modules `snake_case.py`
- All test files `test_*.py`
- No `__pycache__`, `.pytest_cache`, `dist/`, `build/` tracked
- No absolute paths in source
- No `TODO`/`FIXME`/`HACK` in release branches

---

## Quick Reference Card

| Category | Convention | ✅ Good | ❌ Bad |
|----------|------------|---------|--------|
| Directory | `kebab-case` | `cad_layer_profiles/` | `cadLayerProfiles/` |
| Python file | `snake_case.py` | `dwg_importer.py` | `DwgImporter.py` |
| Class | `PascalCase` | `DwgRoomImporter` | `dwgRoomImporter` |
| Function | `snake_case` | `load_layer_profile` | `loadLayerProfile` |
| Constant | `UPPER_SNAKE` | `MAX_GAP_M` | `maxGapM` |
| Config key | `snake_case` | `min_room_area_m2` | `minRoomAreaM2` |
| Env var | `UPPER_SNAKE` | `DIALUX_INSTALL_DIR` | `dialuxInstallDir` |
| Test file | `test_*.py` | `test_core.py` | `CoreTests.py` |
| Test method | `test_<what>` | `test_detects_small_room` | `testSmallRoom` |

---

## Quick Reference Card

| Category | Convention | ✅ Good | ❌ Bad |
|----------|------------|---------|--------|
| Directory | `kebab-case` | `cad_layer_profiles/` | `cadLayerProfiles/` |
| Python file | `snake_case.py` | `dwg_importer.py` | `DwgImporter.py` |
| Class | `PascalCase` | `DwgRoomImporter` | `dwgRoomImporter` |
| Function | `snake_case` | `load_layer_profile` | `loadLayerProfile` |
| Constant | `UPPER_SNAKE` | `MAX_GAP_M` | `maxGapM` |
| Config key | `snake_case` | `min_room_area_m2` | `minRoomAreaM2` |
| Env var | `UPPER_SNAKE` | `DIALUX_INSTALL_DIR` | `dialuxInstallDir` |
| Test file | `test_*.py` | `test_core.py` | `CoreTests.py` |
| Test method | `test_<what>` | `test_detects_small_room` | `testSmallRoom` |

---

> **When in doubt**: Follow the existing codebase patterns. Consistency > personal preference.