"""DIALux IFC Bridge package."""

from pathlib import Path

_VERSION_FILE = Path(__file__).parent.parent.parent / "VERSION"
__version__ = _VERSION_FILE.read_text(encoding="utf-8").strip() if _VERSION_FILE.exists() else "3.0.0-dev"

# Import submodules to make them available as dialux_ifc_bridge.module_name
from . import (
    app,
    architecture_inventory,
    coordinate_transform,
    dialux_bridge,
    dwg_importer,
    dxf_exporter,
    ifc_parser,
    lighting_csv_exporter,
    native_exporter,
    native_exporter_v2,
    obj_exporter,
    results_writeback,
    sim,
    stf_exporter,
    uld_exporter,
    utils,
)
