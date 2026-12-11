"""Environment service - checks for required dependencies."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import subprocess
import sys
import shutil


@dataclass
class EnvironmentCheck:
    dialux_available: bool
    dialux_path: str | None
    python_available: bool
    python_version: str
    ifcopenshell_available: bool
    radiance_available: bool
    radiance_path: str | None


def check_environment() -> EnvironmentCheck:
    """Check all required dependencies."""
    # Check DIALux
    dialux_path = None
    dialux_available = False
    common_paths = [
        r"C:\Program Files\DIALux\DIALux.exe",
        r"C:\Program Files (x86)\DIALux\DIALux.exe",
    ]
    for path in common_paths:
        if Path(path).exists():
            dialux_path = path
            dialux_available = True
            break

    # Check Python
    python_available = True
    python_version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"

    # Check IfcOpenShell
    ifcopenshell_available = False
    try:
        import ifcopenshell
        ifcopenshell_available = True
    except ImportError:
        pass

    # Check Radiance
    radiance_path = shutil.which("rad")
    radiance_available = radiance_path is not None

    return EnvironmentCheck(
        dialux_available=dialux_available,
        dialux_path=dialux_path,
        python_available=python_available,
        python_version=python_version,
        ifcopenshell_available=ifcopenshell_available,
        radiance_available=radiance_available,
        radiance_path=radiance_path,
    )