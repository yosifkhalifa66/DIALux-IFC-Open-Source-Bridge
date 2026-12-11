"""Main entry point for DIALux IFC Bridge UI v3."""

from __future__ import annotations

import sys
import customtkinter as ctk

from .theme import initialize_theme
from .views import MainShell
from .utils.logger import setup_logging
from .services.environment_service import check_environment
from .components.toast import initialize_toasts


def main() -> int:
    """Main entry point for the UI application."""
    try:
        # Setup logging first
        setup_logging()

        # Initialize theme (must be before creating any CTk widgets)
        initialize_theme("dark")

        # Set default font for customtkinter (after theme init to avoid being overwritten)
        ctk.ThemeManager.theme["CTkFont"] = {"size": 13, "weight": "normal", "family": "Inter"}

        # Check environment
        env = check_environment()
        print(f"Environment: DIALux={env.dialux_available}, Python={env.python_available}")

        # Create and run main application
        app = MainShell()
        app.mainloop()

        return 0

    except Exception as e:
        print(f"Fatal error: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())