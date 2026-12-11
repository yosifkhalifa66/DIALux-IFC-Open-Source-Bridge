#!/usr/bin/env python3
"""Per-DIALux-version save/reload verification script.

Run this script against different DIALux installations to verify
adapter compatibility and generate capability reports.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.adapters import (
    probe_dialux_installation,
    get_adapter,
    verify_adapter,
    DialuxVersion,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify DIALux native adapter for a specific version")
    parser.add_argument("--dialux-install", type=Path, help="Path to DIALux installation directory")
    parser.add_argument("--host", type=Path, help="Path to DialuxIfcNativeHost.exe")
    parser.add_argument("--output-dir", type=Path, help="Output directory for test artifacts")
    parser.add_argument("--force-fallback", action="store_true", help="Force use of 5.14.0.5 fallback adapter")
    parser.add_argument("--json", action="store_true", help="Output results as JSON")
    parser.add_argument("--save-report", type=Path, help="Save capability report to JSON file")
    args = parser.parse_args()

    try:
        # Probe installation
        if args.dialux_install is None:
            # Try to auto-detect
            from src.dialux_bridge import find_dialux_executable
            exe = find_dialux_executable()
            if exe:
                args.dialux_install = Path(exe).parent
            else:
                logger.error("Could not auto-detect DIALux installation. Use --dialux-install")
                return 1

        logger.info(f"Probing DIALux at {args.dialux_install}")
        capabilities = probe_dialux_installation(args.dialux_install)

        # Save capability report
        if args.save_report:
            args.save_report.write_text(json.dumps(capabilities.to_dict(), indent=2))
            logger.info(f"Capability report saved to {args.save_report}")

        # Get adapter
        adapter = get_adapter(
            dialux_install=args.dialux_install,
            host_path=args.host,
            force_fallback=args.force_fallback,
        )

        logger.info(f"Selected adapter: {adapter.name}")

        # Run verification
        logger.info("Running save/reload verification...")
        result = verify_adapter(adapter, args.dialux_install, args.output_dir)

        if args.json:
            print(json.dumps(result, indent=2))
        else:
            if result["success"]:
                logger.info(f"✓ Verification PASSED")
                logger.info(f"  Storeys: {result['storey_count']}")
                logger.info(f"  Rooms: {result['room_count']}")
                logger.info(f"  Project: {result['project_path']}")
            else:
                logger.error(f"✗ Verification FAILED: {result['error']}")
                return 1

        return 0

    except Exception as e:
        logger.error(f"Verification failed: {e}")
        if args.json:
            print(json.dumps({"success": False, "error": str(e)}))
        return 1


if __name__ == "__main__":
    sys.exit(main())