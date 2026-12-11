#!/usr/bin/env python3
"""Run DIALux IFC Bridge UI."""

from __future__ import annotations

import sys
from pathlib import Path

# Add ui to path
sys.path.insert(0, str(Path(__file__).parent))

from ui.main import main

if __name__ == "__main__":
    sys.exit(main())