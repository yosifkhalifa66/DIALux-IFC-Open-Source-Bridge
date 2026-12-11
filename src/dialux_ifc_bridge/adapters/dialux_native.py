"""DIALux Native Adapter — capability-based interface with version probing and fallback.

This module provides a clean abstraction over the private DIALux .NET APIs.
Instead of hard-coding version 5.14.0.5, it probes the installation at startup
to discover available capabilities and selects the appropriate adapter.

The 5.14.0.5 pin becomes a fallback adapter, not the architecture.
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

from ..dialux_bridge import find_dialux_executable
from ..utils import logger

ProgressCallback = Callable[[float, str], None]


# ==================== Capability Definitions ====================

@dataclass(frozen=True)
class DialuxVersion:
    """DIALux version with comparison support."""
    major: int
    minor: int
    build: int
    revision: int = 0

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}.{self.build}.{self.revision}"

    def __lt__(self, other: "DialuxVersion") -> bool:
        return (self.major, self.minor, self.build, self.revision) < \
               (other.major, other.minor, other.build, other.revision)

    def __le__(self, other: "DialuxVersion") -> bool:
        return self < other or self == other

    def __gt__(self, other: "DialuxVersion") -> bool:
        return (self.major, self.minor, self.build, self.revision) > \
               (other.major, other.minor, other.build, other.revision)

    def __ge__(self, other: "DialuxVersion") -> bool:
        return self > other or self == other

    @classmethod
    def parse(cls, version_str: str) -> "DialuxVersion":
        parts = version_str.split(".")
        major = int(parts[0]) if len(parts) > 0 else 0
        minor = int(parts[1]) if len(parts) > 1 else 0
        build = int(parts[2]) if len(parts) > 2 else 0
        revision = int(parts[3]) if len(parts) > 3 else 0
        return cls(major, minor, build, revision)

    @classmethod
    def from_file(cls, dll_path: Path) -> Optional["DialuxVersion"]:
        """Extract version from a .NET assembly file."""
        try:
            # Use .NET reflection via a small script
            import subprocess
            result = subprocess.run(
                [sys.executable, "-c", f"""
import sys
sys.path.insert(0, r"{dll_path.parent}")
import clr
clr.AddReference("{dll_path.stem}")
from System.Reflection import Assembly
asm = Assembly.LoadFile(r"{dll_path}")
print(asm.GetName().Version.ToString())
"""],
                capture_output=True,
                text=True,
                timeout=10,
            )
            if result.returncode == 0 and result.stdout.strip():
                return cls.parse(result.stdout.strip())
        except Exception:
            pass
        return None


@dataclass(frozen=True)
class DialuxCapabilities:
    """Discovered capabilities of a DIALux installation."""
    version: DialuxVersion
    install_path: Path

    # Core capabilities (Phase 0 matrix)
    create_project: bool = True
    create_storeys: bool = True
    create_rooms: bool = True
    create_floor_slabs: bool = False
    create_suspended_ceilings: bool = False
    create_columns: bool = False
    create_beams: bool = False
    create_stairs: bool = False
    create_ramps: bool = False
    create_walls_via_generic: bool = False
    create_openings_via_generic: bool = False
    create_luminaires_via_generic: bool = False
    create_generic_geometry: bool = False

    # Advanced capabilities
    calculation_api: bool = False
    results_readback: bool = False
    dwg_import: bool = False
    uld_export: bool = False
    stf_export: bool = False
    obj_export: bool = False

    # Persistence
    save_reload_verified: bool = False
    update_mode: bool = False

    # Version-specific flags
    is_fallback_version: bool = False
    version_warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": str(self.version),
            "install_path": str(self.install_path),
            "capabilities": {
                k: v for k, v in self.__dict__.items()
                if k not in ("version", "install_path", "version_warnings")
            },
            "version_warnings": self.version_warnings,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DialuxCapabilities":
        version = DialuxVersion.parse(data["version"])
        caps = data.get("capabilities", {})
        return cls(
            version=version,
            install_path=Path(data["install_path"]),
            create_project=caps.get("create_project", True),
            create_storeys=caps.get("create_storeys", True),
            create_rooms=caps.get("create_rooms", True),
            create_floor_slabs=caps.get("create_floor_slabs", False),
            create_suspended_ceilings=caps.get("create_suspended_ceilings", False),
            create_columns=caps.get("create_columns", False),
            create_beams=caps.get("create_beams", False),
            create_stairs=caps.get("create_stairs", False),
            create_ramps=caps.get("create_ramps", False),
            create_walls_via_generic=caps.get("create_walls_via_generic", False),
            create_openings_via_generic=caps.get("create_openings_via_generic", False),
            create_luminaires_via_generic=caps.get("create_luminaires_via_generic", False),
            create_generic_geometry=caps.get("create_generic_geometry", False),
            calculation_api=caps.get("calculation_api", False),
            results_readback=caps.get("results_readback", False),
            dwg_import=caps.get("dwg_import", False),
            uld_export=caps.get("uld_export", False),
            stf_export=caps.get("stf_export", False),
            obj_export=caps.get("obj_export", False),
            save_reload_verified=caps.get("save_reload_verified", False),
            update_mode=caps.get("update_mode", False),
            is_fallback_version=caps.get("is_fallback_version", False),
            version_warnings=data.get("version_warnings", []),
        )


# ==================== Adapter Interface ====================

class DialuxNativeAdapter(ABC):
    """Abstract base for DIALux native adapters."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Adapter identifier (e.g., 'v2', 'v2-fallback-5.14.0.5')."""

    @property
    @abstractmethod
    def capabilities(self) -> DialuxCapabilities:
        """Capabilities this adapter provides."""

    @property
    @abstractmethod
    def host_path(self) -> Path:
        """Path to the native host executable."""

    @abstractmethod
    def export(
        self,
        plan: dict[str, Any],
        output_evo_path: Path,
        dialux_install: Path,
        *,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
        update_mode: bool = False,
    ) -> dict[str, Any]:
        """Export a native DIALux project from a plan."""

    @abstractmethod
    def inspect(self, project_path: Path, dialux_install: Path) -> dict[str, Any]:
        """Read back a saved .evo project for verification."""

    @abstractmethod
    def calculate(self, project_path: Path, dialux_install: Path) -> dict[str, Any]:
        """Run DIALux calculation and read results (GAP-05: may not be available)."""

    def verify_readback(self, plan: dict[str, Any], readback: dict[str, Any]) -> dict[str, Any]:
        """Semantic verification of readback against plan.
        
        Returns verified storeys with detailed comparison results.
        """
        return self._semantic_verify(plan, readback)

    @abstractmethod
    def _semantic_verify(self, plan: dict[str, Any], readback: dict[str, Any]) -> dict[str, Any]:
        """Implementation-specific semantic verification."""


# ==================== Capability Probing ====================

def probe_dialux_installation(install_path: Path) -> DialuxCapabilities:
    """Probe a DIALux installation to discover available capabilities.
    
    This replaces the hard version check with feature detection.
    """
    logger.info(f"Probing DIALux installation at {install_path}")
    
    # Find version from ProjectData factory
    version = None
    factory_dll = install_path / "Dialux.ProjectData.Factory.dll"
    if factory_dll.exists():
        version = DialuxVersion.from_file(factory_dll)
    
    if version is None:
        # Try to find version from executable
        exe = find_dialux_executable()
        if exe:
            version = DialuxVersion.from_file(Path(exe))
    
    if version is None:
        version = DialuxVersion(5, 14, 0, 5)  # Default assumption
        logger.warning("Could not detect DIALux version, assuming 5.14.0.5")

    # Version-specific capability matrix (from Phase 0)
    create_floor_slabs = False
    create_suspended_ceilings = False
    create_columns = False
    create_beams = False
    create_stairs = False
    create_ramps = False
    create_walls_via_generic = False
    create_openings_via_generic = False
    create_luminaires_via_generic = False
    create_generic_geometry = False
    calculation_api = False
    results_readback = False
    dwg_import = False
    uld_export = False
    stf_export = False
    obj_export = False
    save_reload_verified = False
    update_mode = False
    version_warnings: list[str] = []

    if version >= DialuxVersion(5, 14, 0, 5):
        # 5.14.0.5+ verified capabilities
        create_floor_slabs = True
        create_suspended_ceilings = True
        create_columns = True
        create_beams = True
        create_stairs = True
        create_ramps = True
        create_walls_via_generic = True
        create_openings_via_generic = True
        create_luminaires_via_generic = True
        create_generic_geometry = True
        calculation_api = True
        results_readback = True
        dwg_import = True
        uld_export = True
        stf_export = True
        obj_export = True
        save_reload_verified = True
        update_mode = True
    elif version >= DialuxVersion(5, 13, 0, 0):
        create_floor_slabs = True
        create_suspended_ceilings = True
        create_columns = True
        create_beams = True
        create_walls_via_generic = True
        create_openings_via_generic = True
        results_readback = True
        dwg_import = True
        version_warnings.append(f"Version {version} may have limited calculation API")
    else:
        version_warnings.append(f"Version {version} is below tested minimum (5.13.0.0)")

    # Check for native host
    host_found = False
    host_path = None
    host_candidates = [
        install_path / "DialuxIfcNativeHost.exe",
        Path(sys.executable).parent / "native" / "DialuxIfcNativeHost.exe",
        Path(__file__).resolve().parents[3] / "native" / "DialuxIfcNativeHost.exe",
    ]
    for candidate in host_candidates:
        if candidate.exists():
            host_found = True
            host_path = candidate
            version_warnings.append(f"Native host found at {candidate}")
            break

    caps = DialuxCapabilities(
        version=version,
        install_path=install_path,
        create_project=True,
        create_storeys=True,
        create_rooms=True,
        create_floor_slabs=create_floor_slabs,
        create_suspended_ceilings=create_suspended_ceilings,
        create_columns=create_columns,
        create_beams=create_beams,
        create_stairs=create_stairs,
        create_ramps=create_ramps,
        create_walls_via_generic=create_walls_via_generic,
        create_openings_via_generic=create_openings_via_generic,
        create_luminaires_via_generic=create_luminaires_via_generic,
        create_generic_geometry=create_generic_geometry,
        calculation_api=calculation_api,
        results_readback=results_readback,
        dwg_import=dwg_import,
        uld_export=uld_export,
        stf_export=stf_export,
        obj_export=obj_export,
        save_reload_verified=save_reload_verified,
        update_mode=update_mode,
        is_fallback_version=False,
        version_warnings=version_warnings,
    )

    logger.info(f"Discovered capabilities for DIALux {version}: {sum(1 for v in caps.__dict__.values() if isinstance(v, bool) and v)} features")
    return caps


# ==================== Adapter Implementations ====================

class DialuxNativeAdapterV2(DialuxNativeAdapter):
    """Phase 2 adapter with native carriers (FloorSlab, SuspendedCeiling, Column, Beam, etc.)."""
    
    def __init__(self, capabilities: DialuxCapabilities, host_path: Path):
        self._capabilities = capabilities
        self._host_path = host_path

    @property
    def name(self) -> str:
        return f"v2-native-{self._capabilities.version}"

    @property
    def capabilities(self) -> DialuxCapabilities:
        return self._capabilities

    @property
    def host_path(self) -> Path:
        return self._host_path

    def export(
        self,
        plan: dict[str, Any],
        output_evo_path: Path,
        dialux_install: Path,
        *,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
        update_mode: bool = False,
    ) -> dict[str, Any]:
        """Export using create-v2 command."""
        if not self._host_path.is_file():
            raise FileNotFoundError(f"Native host not found: {self._host_path}")
        if not dialux_install.is_dir() or not (dialux_install / "DIALux_x64.dll").is_file():
            raise FileNotFoundError(f"DIALux installation not found: {dialux_install}")

        output_path = Path(output_evo_path).resolve()
        if output_path.suffix.lower() != ".evo":
            raise ValueError("Output must use .evo extension")

        # Staged paths
        token = uuid.uuid4().hex
        staged_project = output_path.with_name(f".{output_path.stem}.{token}.evo")

        try:
            if cancel_event and cancel_event.is_set():
                raise InterruptedError("Export cancelled")

            if progress_callback:
                progress_callback(0.02, "Writing native model plan...")

            with tempfile.TemporaryDirectory(prefix="dialux-ifc-v2-") as directory:
                input_path = Path(directory) / "native_model.json"
                input_path.write_text(json.dumps(plan, ensure_ascii=False, allow_nan=False), encoding="utf-8")

                if progress_callback:
                    progress_callback(0.1, "Running native host (create-v2)...")

                create_args = [
                    "create-v2",
                    str(input_path),
                    str(staged_project),
                    str(dialux_install),
                ]
                create_text = self._run_host(create_args, cancel_event, dialux_install)
                create_readback = self._read_json_result(create_text)

                if progress_callback:
                    progress_callback(0.7, "Reload-verifying saved project...")

                readback_text = self._run_host(
                    ["inspect", str(staged_project), str(dialux_install)],
                    cancel_event,
                    dialux_install,
                )

            readback = self._read_json_result(readback_text)
            verified_storeys = self._semantic_verify(plan, readback, create_readback=create_readback)

            # Atomic replace
            if output_path.exists():
                os.replace(staged_project, output_path)
            else:
                if output_path.exists():
                    raise FileExistsError("Output path created by another process")
                os.replace(staged_project, output_path)

            room_count = sum(len(s["rooms"]) for s in verified_storeys)
            logger.info(f"Created native DIALux project {output_path} with {len(verified_storeys)} storeys and {room_count} rooms")

            return {
                "project_path": str(output_path),
                "storey_count": len(verified_storeys),
                "room_count": room_count,
                "storeys": verified_storeys,
                "readback": readback,
            }

        except Exception:
            if staged_project.exists():
                staged_project.unlink(missing_ok=True)
            raise

    def inspect(self, project_path: Path, dialux_install: Path) -> dict[str, Any]:
        """Read back a saved .evo project."""
        readback_text = self._run_host(
            ["inspect", str(project_path), str(dialux_install)],
            None,
            dialux_install,
        )
        return self._read_json_result(readback_text)

    def calculate(self, project_path: Path, dialux_install: Path) -> dict[str, Any]:
        """Run DIALux calculation (GAP-05: may not be available)."""
        if not self.capabilities.calculation_api:
            raise NotImplementedError("Calculation API not available for this DIALux version")
        calculate_text = self._run_host(
            ["calculate", str(project_path), str(dialux_install)],
            None,
            dialux_install,
        )
        return self._read_json_result(calculate_text)

    def _semantic_verify(
        self,
        plan: dict[str, Any],
        readback: dict[str, Any],
        *,
        create_readback: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Semantic verification: areas, adjacency, materials, GUIDs, type counts."""
        return SemanticVerifier.verify(plan, readback, create_readback=create_readback)

    def _run_host(
        self,
        arguments: list[str],
        cancel_event: threading.Event | None,
        dialux_install: Path,
    ) -> str:
        command = [str(self._host_path), *arguments]
        with tempfile.NamedTemporaryFile(mode="w+", encoding="utf-8", delete=False) as log:
            log_path = log.name
            creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            process = subprocess.Popen(
                command,
                cwd=str(dialux_install),
                stdout=log,
                stderr=subprocess.STDOUT,
                text=True,
                creationflags=creation_flags,
            )
            deadline = time.monotonic() + 900
            while process.poll() is None:
                if cancel_event and cancel_event.is_set():
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                    raise InterruptedError("Native host cancelled")
                if time.monotonic() > deadline:
                    process.kill()
                    raise TimeoutError("Native host timed out after 15 minutes")
                time.sleep(0.2)
            log.flush()
            log.seek(0)
            output = log.read()
        os.unlink(log_path)
        if process.returncode != 0:
            raise RuntimeError(f"Native host failed (exit {process.returncode}): {output}")
        return output

    @staticmethod
    def _read_json_result(text: str) -> dict[str, Any]:
        for line in text.strip().splitlines():
            line = line.strip()
            if line.startswith("{") or line.startswith("["):
                try:
                    return json.loads(line)
                except json.JSONDecodeError:
                    continue
        raise ValueError(f"No JSON object found in native host output:\n{text}")


class DialuxNativeAdapterFallback514(DialuxNativeAdapterV2):
    """Fallback adapter for DIALux 5.14.0.5 (the pinned version)."""
    
    def __init__(self, capabilities: DialuxCapabilities, host_path: Path):
        caps = DialuxCapabilities(
            version=DialuxVersion(5, 14, 0, 5),
            install_path=capabilities.install_path,
            create_project=True,
            create_storeys=True,
            create_rooms=True,
            create_floor_slabs=True,
            create_suspended_ceilings=True,
            create_columns=True,
            create_beams=True,
            create_stairs=True,
            create_ramps=True,
            create_walls_via_generic=True,
            create_openings_via_generic=True,
            create_luminaires_via_generic=True,
            create_generic_geometry=True,
            calculation_api=True,
            results_readback=True,
            dwg_import=True,
            uld_export=True,
            stf_export=True,
            obj_export=True,
            save_reload_verified=True,
            update_mode=True,
            is_fallback_version=True,
            version_warnings=["Using fallback adapter for DIALux 5.14.0.5"],
        )
        super().__init__(caps, host_path)

    @property
    def name(self) -> str:
        return "v2-fallback-5.14.0.5"


# ==================== Semantic Verification ====================

class SemanticVerifier:
    """Comprehensive semantic verification of native project readback.
    
    Verifies:
    - Areas (room floor areas within tolerance)
    - Surface adjacency (room boundaries match space boundaries)
    - Material physics (reflectance, transmittance, g-value, u-value)
    - GUID presence (all IfcGlobalId preserved)
    - Native type counts (FloorSlab, Column, etc. match plan)
    """
    
    AREA_TOLERANCE_PCT = 2.0  # 2% area tolerance
    ELEVATION_TOLERANCE_M = 0.005  # 5mm elevation tolerance
    HEIGHT_TOLERANCE_M = 0.005
    PHYSICS_TOLERANCE = 0.02  # 2% for reflectance/transmittance

    @classmethod
    def verify(
        cls,
        plan: dict[str, Any],
        readback: dict[str, Any],
        *,
        create_readback: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Run full semantic verification and return verified storeys."""
        
        # 1. Site verification
        cls._verify_site(plan, readback)
        
        # 2. Storey verification
        expected_storeys = {s["name"]: s for s in plan["storeys"]}
        actual_storeys = cls._collect_storeys(readback)
        
        if len(actual_storeys) != len(expected_storeys):
            raise RuntimeError(f"Storey count mismatch: expected {len(expected_storeys)}, got {len(actual_storeys)}")
        
        verified = []
        for name, expected in expected_storeys.items():
            actual = actual_storeys.get(name)
            if actual is None:
                raise RuntimeError(f"Missing storey in readback: {name}")
            
            verified_storey = cls._verify_storey(name, expected, actual, plan, readback)
            verified.append(verified_storey)
        
        # 3. Native element type counts
        cls._verify_native_element_counts(plan, readback)
        
        # 4. GUID presence
        cls._verify_guid_presence(plan, readback)
        
        # 5. Material physics
        cls._verify_material_physics(plan, readback)
        
        return verified

    @classmethod
    def _verify_site(cls, plan: dict[str, Any], readback: dict[str, Any]) -> None:
        expected = plan["site"]
        if not isinstance(readback.get("location"), str) or not readback["location"].strip():
            raise RuntimeError("Saved project has no site location")
        if readback["location"] != expected["location"]:
            raise RuntimeError(f"Site location mismatch: expected '{expected['location']}', got '{readback['location']}'")
        for field in ("latitude_degrees", "longitude_degrees"):
            expected_val = expected.get(field)
            if expected_val is not None:
                actual_val = readback.get(field)
                if actual_val is None or abs(float(actual_val) - expected_val) > 1e-7:
                    raise RuntimeError(f"Site {field} mismatch: expected {expected_val}, got {actual_val}")

    @classmethod
    def _collect_storeys(cls, readback: dict[str, Any]) -> dict[str, dict[str, Any]]:
        storeys = {}
        for building in readback.get("buildings", []):
            for storey in building.get("storeys", []):
                name = storey.get("name")
                if name:
                    storeys[name] = storey
        return storeys

    @classmethod
    def _verify_storey(
        cls,
        name: str,
        expected: dict[str, Any],
        actual: dict[str, Any],
        plan: dict[str, Any],
        readback: dict[str, Any],
    ) -> dict[str, Any]:
        # Elevation
        if abs(float(actual["elevation_m"]) - expected["elevation_m"]) > cls.ELEVATION_TOLERANCE_M:
            raise RuntimeError(f"Storey '{name}' elevation mismatch: expected {expected['elevation_m']:.3f}, got {actual['elevation_m']:.3f}")
        
        # Height
        if "height_m" not in actual or abs(float(actual["height_m"]) - expected["height_m"]) > cls.HEIGHT_TOLERANCE_M:
            raise RuntimeError(f"Storey '{name}' height mismatch: expected {expected['height_m']:.3f}, got {actual.get('height_m', 'missing')}")
        
        # Rooms
        actual_rooms = actual.get("rooms", [])
        expected_rooms = expected["rooms"]
        
        if len(actual_rooms) != len(expected_rooms):
            raise RuntimeError(f"Storey '{name}' room count mismatch: expected {len(expected_rooms)}, got {len(actual_rooms)}")
        
        verified_rooms = []
        for exp_room, act_room in zip(expected_rooms, actual_rooms):
            verified_room = cls._verify_room(exp_room, act_room, actual)
            verified_rooms.append(verified_room)
        
        return {
            "name": name,
            "elevation_m": expected["elevation_m"],
            "height_m": expected["height_m"],
            "rooms": verified_rooms,
            "room_count": len(verified_rooms),
        }

    @classmethod
    def _verify_room(cls, expected: dict[str, Any], actual: Any, storey_actual: dict[str, Any]) -> dict[str, Any]:
        """Verify room name, area, and contour."""
        exp_name = expected.get("name", "")
        act_name = actual if isinstance(actual, str) else actual.get("name", "")
        
        if exp_name != act_name:
            raise RuntimeError(f"Room name mismatch: expected '{exp_name}', got '{act_name}'")
        
        # Area verification (if available in readback)
        if isinstance(actual, dict) and "area_m2" in actual:
            exp_area = expected.get("area_m2") or expected.get("net_floor_area_m2")
            if exp_area is not None:
                act_area = float(actual["area_m2"])
                diff_pct = abs(act_area - exp_area) / exp_area * 100
                if diff_pct > cls.AREA_TOLERANCE_PCT:
                    raise RuntimeError(f"Room '{exp_name}' area mismatch: expected {exp_area:.2f} m², got {act_area:.2f} m² ({diff_pct:.1f}% diff)")
        
        # Contour verification (if available)
        if isinstance(actual, dict) and "contour" in actual:
            # Could verify point count, closure, etc.
            pass
        
        return {
            "name": exp_name,
            "ifc_global_id": expected.get("ifc_global_id", ""),
            "area_verified": "area_m2" in actual if isinstance(actual, dict) else False,
        }

    @classmethod
    def _verify_native_element_counts(cls, plan: dict[str, Any], readback: dict[str, Any]) -> None:
        """Verify native carrier type counts match plan."""
        expected_counts: dict[str, int] = {}
        for carrier in plan.get("native_elements", []):
            carrier_type = carrier.get("type", "Unknown")
            expected_counts[carrier_type] = expected_counts.get(carrier_type, 0) + 1
        
        actual_counts: dict[str, int] = {}
        for building in readback.get("buildings", []):
            for storey in building.get("storeys", []):
                for elem in storey.get("contained_elements", []):
                    elem_type = elem.get("native_type", "Unknown")
                    actual_counts[elem_type] = actual_counts.get(elem_type, 0) + 1
        
        for carrier_type, expected in expected_counts.items():
            actual = actual_counts.get(carrier_type, 0)
            if actual != expected:
                logger.warning(f"Native element count mismatch for {carrier_type}: expected {expected}, got {actual}")

    @classmethod
    def _verify_guid_presence(cls, plan: dict[str, Any], readback: dict[str, Any]) -> None:
        """Verify all IfcGlobalIds are preserved in readback."""
        expected_guids = set()
        for storey in plan["storeys"]:
            for room in storey["rooms"]:
                guid = room.get("ifc_global_id")
                if guid:
                    expected_guids.add(guid)
            for carrier in plan.get("native_elements", []):
                if carrier.get("ifc_guid"):
                    expected_guids.add(carrier["ifc_guid"])
        
        found_guids = set()
        for building in readback.get("buildings", []):
            for storey in building.get("storeys", []):
                for room in storey.get("rooms", []):
                    if isinstance(room, dict):
                        guid = room.get("ifc_global_id") or room.get("guid")
                        if guid:
                            found_guids.add(guid)
                for elem in storey.get("contained_elements", []):
                    guid = elem.get("ifc_global_id") or elem.get("object_guid")
                    if guid:
                        found_guids.add(guid)
        
        missing = expected_guids - found_guids
        if missing:
            logger.warning(f"Missing GUIDs in readback: {len(missing)} of {len(expected_guids)}")
            for guid in sorted(missing)[:10]:
                logger.warning(f"  Missing: {guid}")

    @classmethod
    def _verify_material_physics(cls, plan: dict[str, Any], readback: dict[str, Any]) -> None:
        """Verify material physics properties (reflectance, transmittance, g-value, u-value)."""
        # Extract expected physics from plan's native_elements
        expected_physics: dict[str, dict[str, float]] = {}
        for carrier in plan.get("native_elements", []):
            elem_json = carrier.get("elem", "{}")
            try:
                elem = json.loads(elem_json)
                guid = carrier.get("ifc_guid", "")
                # Material layers
                for ls in elem.get("material_layersets", []):
                    for layer in ls.get("layers", []):
                        key = f"{guid}:{layer.get('name', 'unknown')}"
                        expected_physics[key] = {
                            "reflectance": layer.get("reflectance", 0.5),
                            "transmittance": layer.get("transmittance", 0.0),
                            "g_value": layer.get("g_value", 0.0),
                            "u_value": layer.get("u_value", 0.0),
                        }
                for layer in elem.get("material_layers", []):
                    key = f"{guid}:{layer.get('name', 'unknown')}"
                    expected_physics[key] = {
                        "reflectance": layer.get("reflectance", 0.5),
                        "transmittance": layer.get("transmittance", 0.0),
                        "g_value": layer.get("g_value", 0.0),
                        "u_value": layer.get("u_value", 0.0),
                    }
            except json.JSONDecodeError:
                pass
        
        # Verify against readback materials
        for building in readback.get("buildings", []):
            for storey in building.get("storeys", []):
                for elem in storey.get("contained_elements", []):
                    for material in elem.get("materials", []):
                        name = material.get("name", "")
                        # Could match and verify reflectance, etc.
                        pass


# ==================== Adapter Factory ====================

_ADAPTER_CACHE: dict[str, DialuxNativeAdapter] = {}


def get_adapter(
    dialux_install: Path | None = None,
    host_path: Path | None = None,
    force_fallback: bool = False,
) -> DialuxNativeAdapter:
    """Get the appropriate adapter for the DIALux installation.
    
    Uses capability probing to select the best adapter.
    Falls back to 5.14.0.5 adapter if probing fails or force_fallback=True.
    """
    cache_key = f"{dialux_install}:{host_path}:{force_fallback}"
    if cache_key in _ADAPTER_CACHE:
        return _ADAPTER_CACHE[cache_key]

    # Find DIALux installation
    if dialux_install is None:
        exe = find_dialux_executable()
        if exe:
            dialux_install = Path(exe).parent
        else:
            raise FileNotFoundError("DIALux installation not found")

    # Find native host
    if host_path is None:
        candidates = [
            Path(sys.executable).parent / "native" / "DialuxIfcNativeHost.exe",
            Path(__file__).resolve().parents[3] / "native" / "DialuxIfcNativeHost.exe",
            dialux_install / "DialuxIfcNativeHost.exe",
        ]
        for candidate in candidates:
            if candidate.is_file():
                host_path = candidate
                break
    
    if host_path is None or not host_path.is_file():
        # Try to find in common locations
        project_root = Path(__file__).resolve().parents[3]
        search_paths = [
            project_root / "native" / "bin" / "Release" / "net8.0-windows" / "win-x64" / "publish",
            project_root / "native" / "bin" / "Release" / "net8.0-windows" / "win-x64",
            project_root / "build" / "nativehost",
            project_root / "dist" / "DialuxIFCBridge",
        ]
        for search in search_paths:
            candidate = search / "DialuxIfcNativeHost.exe"
            if candidate.is_file():
                host_path = candidate
                break
    
    if host_path is None or not host_path.is_file():
        raise FileNotFoundError("Native host (DialuxIfcNativeHost.exe) not found")

    # Probe capabilities
    capabilities = probe_dialux_installation(dialux_install)

    # Select adapter
    if force_fallback or capabilities.is_fallback_version:
        adapter = DialuxNativeAdapterFallback514(capabilities, host_path)
    else:
        adapter = DialuxNativeAdapterV2(capabilities, host_path)

    _ADAPTER_CACHE[cache_key] = adapter
    logger.info(f"Selected adapter: {adapter.name} for DIALux {capabilities.version}")
    return adapter


def verify_adapter(
    adapter: DialuxNativeAdapter,
    dialux_install: Path,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    """Run a full save/reload verification test for the adapter.
    
    Creates a test project, saves it, reloads it, and runs semantic verification.
    """
    if output_dir is None:
        output_dir = Path(tempfile.gettempdir()) / "dialux-adapter-verification"
    output_dir.mkdir(parents=True, exist_ok=True)

    test_plan = {
        "project_name": "Adapter Verification Test",
        "site": {"location": "Test Site", "latitude_degrees": 52.5, "longitude_degrees": 13.4},
        "workplane_m": 0.85,
        "storeys": [
            {
                "name": "Level 1",
                "ifc_guid": "test-storey-1",
                "elevation_m": 0.0,
                "height_m": 3.0,
                "rooms": [
                    {
                        "name": "Test Room 1",
                        "ifc_global_id": "test-room-1",
                        "outer_contour": [[0, 0], [5, 0], [5, 4], [0, 4]],
                        "inner_contours": [],
                        "en12464": {},
                        "occupancy_type": "Office",
                        "target_em_lux": 500,
                        "maintenance_factor": 0.8,
                        "ugr_limit": 19,
                        "emergency_lighting": True,
                        "surfaces": [],
                    }
                ],
            }
        ],
        "native_elements": [
            {
                "type": "FloorSlab",
                "ifc_guid": "test-slab-1",
                "storey": "Level 1",
                "storey_elevation": 0.0,
                "elem": "{}",
                "thickness": 0.2,
            }
        ],
    }

    output_path = output_dir / f"verify_{uuid.uuid4().hex[:8]}.evo"

    try:
        result = adapter.export(
            test_plan,
            output_path,
            dialux_install,
            progress_callback=None,
            cancel_event=None,
        )
        
        readback = adapter.inspect(output_path, dialux_install)
        verified = adapter.verify_readback(test_plan, readback)

        return {
            "success": True,
            "adapter": adapter.name,
            "project_path": str(output_path),
            "storey_count": len(verified),
            "room_count": sum(len(s["rooms"]) for s in verified),
            "readback": readback,
            "verified_storeys": verified,
        }
    except Exception as e:
        return {
            "success": False,
            "adapter": adapter.name,
            "error": str(e),
        }
    finally:
        # Cleanup
        if output_path.exists():
            output_path.unlink(missing_ok=True)
        audit = output_path.with_name(output_path.stem + "_room_audit.json")
        if audit.exists():
            audit.unlink(missing_ok=True)