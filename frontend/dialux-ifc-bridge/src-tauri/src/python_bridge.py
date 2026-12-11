#!/usr/bin/env python3
"""
Python backend bridge for DIALux IFC Bridge.
This runs as a sidecar process and provides HTTP API for the Tauri frontend.
"""

import asyncio
import json
import logging
import os
import sys
import traceback
from pathlib import Path
from typing import Any, Dict, List, Optional

from aiohttp import web
from aiohttp.web import Request, Response, json_response
import aiohttp_cors

# Add the project root to Python path
PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
SRC_PATH = PROJECT_ROOT / "src"
sys.path.insert(0, str(SRC_PATH))

# Import existing modules
from dialux_ifc_bridge.app import DialuxIFCApp
from dialux_ifc_bridge.ifc_parser import IfcModelInspector
from dialux_ifc_bridge.architecture_inventory import IfcArchitectureInventoryExporter
from dialux_ifc_bridge.dialux_bridge import build_sim_from_inspector
from dialux_ifc_bridge.native_exporter_v2 import DialuxNativeProjectExporterV2
from dialux_ifc_bridge.dwg_importer import DwgRoomImporter
from dialux_ifc_bridge.cad_layer_profile import load_layer_profile
from dialux_ifc_bridge.dialux_bridge import (
    copy_files_to_clipboard,
    get_dialux_connection_status,
    reveal_in_explorer,
    send_to_dialux,
)
from dialux_ifc_bridge.utils import (
    get_default_export_dir,
    sanitize_filename,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Global app instance
app_instance: Optional[DialuxIFCApp] = None


async def health_check(request: Request) -> Response:
    return json_response({"status": "ok"})


async def check_environment(request: Request) -> Response:
    """Check environment dependencies."""
    try:
        from dialux_ifc_bridge.utils.environment_service import check_environment
        env = check_environment()
        return json_response({
            "dialux_available": env.dialux_available,
            "dialux_path": str(env.dialux_install_path) if env.dialux_install_path else None,
            "dialux_version": env.dialux_version,
            "python_available": env.python_available,
            "python_version": env.python_version,
            "ifcopenshell_available": env.ifcopenshell_available,
        })
    except Exception as e:
        logger.exception("Environment check failed")
        return json_response({"error": str(e)}, status=500)


async def load_ifc(request: Request) -> Response:
    """Load IFC file and return summary."""
    try:
        data = await request.json()
        file_path = data.get("file_path")
        
        if not file_path:
            return json_response({"error": "file_path required"}, status=400)
        
        path = Path(file_path)
        if not path.exists():
            return json_response({"error": "File not found"}, status=404)
        
        inspector = IfcModelInspector(str(path))
        inspector.parse()
        
        summary = inspector.get_summary()
        file_size_mb = path.stat().st_size / (1024 * 1024)
        
        return json_response({
            "project_name": summary.get("project_name", "Unknown"),
            "authoring_app": summary.get("authoring_app", "Unknown"),
            "schema": summary.get("schema", "Unknown"),
            "detected_unit": summary.get("detected_unit", "Unknown"),
            "unit_scale_to_meters": summary.get("unit_scale_to_meters", 1.0),
            "total_elements": summary.get("total_elements", 0),
            "rooms": len(summary.get("rooms", [])),
            "storeys": len(summary.get("storeys", [])),
            "category_counts": summary.get("category_counts", {}),
            "storeys": [
                {
                    "name": s["name"],
                    "elevation": s.get("elevation", 0),
                    "elevation_defined": s.get("elevation_defined", True),
                }
                for s in summary.get("storeys", [])
            ],
            "file_size_mb": round(file_size_mb, 2),
            "file_name": path.name,
        })
    except Exception as e:
        logger.exception("IFC load failed")
        return json_response({"error": str(e)}, status=500)


async def load_cad(request: Request) -> Response:
    """Load CAD file (DWG/DXF)."""
    try:
        data = await request.json()
        file_path = data.get("file_path")
        options = data.get("options", {})
        
        if not file_path:
            return json_response({"error": "file_path required"}, status=400)
        
        path = Path(file_path)
        if not path.exists():
            return json_response({"error": "File not found"}, status=404)
        
        importer = DwgRoomImporter(
            source_unit=options.get("source_unit", "metres"),
            room_height_m=options.get("room_height_m", 3.0),
            workplane_m=options.get("workplane_m", 0.85),
            minimum_room_area_m2=options.get("minimum_room_area_m2", 0.5),
            layer_profile_name=options.get("layer_profile", "default"),
            override_unit=options.get("override_unit"),
        )
        
        # Use improved detector if requested
        use_improved = options.get("use_improved_detector", False)
        
        result = importer.export(
            str(path),
            "temp_output",  # temporary
            progress_callback=None,
            cancel_event=None,
            use_improved_detector=options.get("use_improved_detector", False),
        )
        
        return json_response({
            "rooms": len(result.get("rooms", [])),
            "boundaries": len(result.get("boundaries", [])),
            "detected_layers": result.get("detected_layers", []),
        })
    except Exception as e:
        logger.exception("CAD load failed")
        return json_response({"error": str(e)}, status=500)


async def export_ifc(request: Request) -> Response:
    """Export IFC to DIALux project."""
    try:
        data = await request.json()
        options = data.get("options", {})
        file_path = data.get("file_path")
        
        if not file_path:
            return json_response({"error": "file_path required"}, status=400)
        
        path = Path(file_path)
        if not path.exists():
            return json_response({"error": "File not found"}, status=404)
        
        # Parse IFC
        inspector = IfcModelInspector(file_path)
        inspector.parse()
        
        # Build architecture inventory
        inventory_exporter = IfcArchitectureInventoryExporter(inspector)
        inventory = inventory_exporter.export()
        
        # Build SIM
        from dialux_ifc_bridge.dialux_bridge import build_sim_from_inspector
        sim = build_sim_from_inspector(inspector, inventory)
        
        # Export using native exporter v2
        from dialux_ifc_bridge.adapters import get_adapter
        adapter = get_adapter()
        
        exporter = DialuxNativeProjectExporterV2(adapter=adapter)
        
        output_dir = Path(data.get("output_dir", Path.home() / "DIALuxExports"))
        output_dir.mkdir(parents=True, exist_ok=True)
        
        base_name = Path(data.get("file_path", "model")).stem
        output_path = output_dir / f"{base_name}.evo"
        
        # Run export in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            lambda: exporter.export(
                sim,
                str(output_path),
                categories=data.get("categories", []),
                storeys=data.get("storeys", []),
                output_unit=data.get("output_unit", "metres"),
                group_by=data.get("grouping", "storey_and_category"),
                include_spaces=data.get("include_spaces", False),
                include_curtain_walls=data.get("include_curtain_walls", True),
                include_native_geometry=data.get("include_native_geometry", True),
                preserve_names=data.get("preserve_names", True),
                rebase_origin=data.get("rebase_origin", True),
                room_defaults=data.get("room_defaults", {}),
            )
        )
        
        return json_response({
            "success": True,
            "output_path": str(output_path),
            "result": result,
        })
    except Exception as e:
        logger.exception("IFC export failed")
        return json_response({"error": str(e)}, status=500)


async def check_environment(request: Request) -> Response:
    """Check environment dependencies."""
    try:
        from dialux_ifc_bridge.utils.environment_service import check_environment
        env = check_environment()
        return json_response({
            "dialux_available": env.dialux_available,
            "dialux_path": str(env.dialux_install_path) if env.dialux_install_path else None,
            "dialux_version": env.dialux_version,
            "python_available": env.python_available,
            "python_version": env.python_version,
            "ifcopenshell_available": env.ifcopenshell_available,
        })
    except Exception as e:
        logger.exception("Environment check failed")
        return json_response({"error": str(e)}, status=500)


async def get_dialux_status(request: Request) -> Response:
    """Get DIALux status."""
    try:
        from dialux_ifc_bridge.utils.environment_service import check_environment
        env = check_environment()
        
        # Check if DIALux is running
        import psutil
        running = any("DIALux" in p.name() for p in psutil.process_iter(['name']))
        
        return json_response({
            "connected": True,
            "running": running,
            "installed": True,
            "install_path": str(env.dialux_install_path) if env.dialux_install_path else None,
            "version": env.dialux_version,
        })
    except Exception as e:
        logger.exception("DIALux status check failed")
        return json_response({"error": str(e)}, status=500)


async def export_ifc_request(request: Request) -> Response:
    """Export IFC to DIALux project."""
    try:
        data = await request.json()
        # Implementation similar to export_ifc but for POST /api/ifc/export
        return json_response({"error": "Not implemented yet"}, status=501)
    except Exception as e:
        logger.exception("IFC export failed")
        return json_response({"error": str(e)}, status=500)


async def health_check(request: Request) -> Response:
    return json_response({"status": "ok"})


async def main():
    app = web.Application()
    
    # Setup CORS
    cors = aiohttp_cors.setup(app, defaults={
        "*": aiohttp_cors.ResourceOptions(
            allow_credentials=True,
            expose_headers="*",
            allow_headers="*",
            allow_methods="*",
        )
    })
    
    # Routes
    app.router.add_get("/health", health_check)
    app.router.add_get("/api/env/check", check_environment)
    app.router.add_get("/api/dialux/status", get_dialux_status)
    app.router.add_post("/api/ifc/load", load_ifc)
    app.router.add_post("/api/cad/load", load_cad)
    app.router.add_post("/api/ifc/export", export_ifc_request)
    app.router.add_get("/health", health_check)
    
    # Apply CORS to all routes
    for route in list(app.router.routes()):
        cors.add(route)
    
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, 'localhost', 8765)
    await site.start()
    
    logger.info("Python backend server started on http://localhost:8765")
    
    # Keep running
    try:
        while True:
            await asyncio.sleep(3600)
    except KeyboardInterrupt:
        pass
    finally:
        await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())