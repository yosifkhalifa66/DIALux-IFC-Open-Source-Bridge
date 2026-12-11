"""Simple text-based icons for Direction A (Blueprint & Darkroom) UI.

Uses Unicode characters for lightweight, scalable icons that work everywhere.
No external font dependencies required.
"""

from __future__ import annotations

from typing import Literal


# ==================== UI Icons ====================

class Icons:
    """Text-based icon constants for consistent UI iconography."""

    # Navigation
    CHEVRON_LEFT = "◀"
    CHEVRON_RIGHT = "▶"
    CHEVRON_UP = "▲"
    CHEVRON_DOWN = "▼"
    CHEVRON_EXPAND = "▼"
    CHEVRON_COLLAPSE = "▶"

    # Actions
    PLAY = "▶"
    PAUSE = "⏸"
    STOP = "■"
    REFRESH = "↻"
    SETTINGS = "⚙"
    SEARCH = "🔍"
    FILTER = "⛶"
    ADD = "+"
    REMOVE = "−"
    DELETE = "✕"
    EDIT = "✎"
    COPY = "⎘"
    DOWNLOAD = "⇓"
    UPLOAD = "⇑"

    # Status
    CHECK = "✓"
    CROSS = "✕"
    WARNING = "⚠"
    INFO = "ℹ"
    ERROR = "✖"
    SUCCESS = "✓"
    PENDING = "⟳"
    RUNNING = "▶"

    # Pipeline stages
    IFC = "📐"
    SIM = "◆"
    NATIVE = "⬢"
    LIGHTING = "☀"
    RESULTS = "📊"

    # Additional icons for main shell
    CUBE = "⬢"
    GIT_BRANCH = "◆"
    SUN = "☀"
    BAR_CHART = "📊"

    # File/Document
    FILE = "📄"
    FOLDER = "📁"
    FOLDER_OPEN = "📂"
    IFC_FILE = "📐"
    PROJECT = "🏗"

    # UI Elements
    MENU = "≡"
    MORE = "⋮"
    DRAG = "⋮⋮"
    CLOSE = "✕"
    MINIMIZE = "—"
    MAXIMIZE = "□"
    FULLSCREEN = "⛶"

    # Data
    TABLE = "⊞"
    TREE = "⋮"
    LIST = "☰"
    GRID = "⊞"
    CHART = "📈"

    # Layers/Visibility
    VISIBLE = "👁"
    HIDDEN = "👁̸"
    LOCK = "🔒"
    UNLOCK = "🔓"

    # Lighting specific
    LIGHT = "☀"
    LIGHT_OFF = "🌑"
    SUN = "☀"
    SKY = "☁"


# ==================== Icon Helpers ====================

def get_stage_icon(stage: str) -> str:
    """Get icon for pipeline stage."""
    icons = {
        "ifc": Icons.IFC,
        "sim": Icons.SIM,
        "native": Icons.NATIVE,
        "lighting": Icons.LIGHTING,
        "results": Icons.RESULTS,
    }
    return icons.get(stage, Icons.FILE)


def get_status_icon(status: str) -> str:
    """Get icon for status."""
    icons = {
        "pass": Icons.SUCCESS,
        "warn": Icons.WARNING,
        "fail": Icons.ERROR,
        "assumed": Icons.INFO,
        "derived": Icons.PENDING,
        "measured": Icons.SUCCESS,
        "running": Icons.RUNNING,
        "pending": Icons.PENDING,
        "complete": Icons.SUCCESS,
        "error": Icons.ERROR,
    }
    return icons.get(status, Icons.INFO)


def get_action_icon(action: str) -> str:
    """Get icon for common actions."""
    icons = {
        "run": Icons.PLAY,
        "stop": Icons.STOP,
        "pause": Icons.PAUSE,
        "refresh": Icons.REFRESH,
        "settings": Icons.SETTINGS,
        "search": Icons.SEARCH,
        "filter": Icons.FILTER,
        "add": Icons.ADD,
        "remove": Icons.REMOVE,
        "delete": Icons.DELETE,
        "edit": Icons.EDIT,
        "copy": Icons.COPY,
        "download": Icons.DOWNLOAD,
        "upload": Icons.UPLOAD,
        "folder": Icons.FOLDER,
        "file": Icons.FILE,
    }
    return icons.get(action, Icons.MORE)


# ==================== Badge Label Helpers ====================

def get_stage_label(stage: str) -> str:
    """Get short label for pipeline stage."""
    labels = {
        "ifc": "IFC",
        "sim": "SIM",
        "native": "NATIVE",
        "lighting": "LIGHT",
        "results": "RESULTS",
    }
    return labels.get(stage, stage.upper())


def get_status_label(status: str) -> str:
    """Get short label for status."""
    labels = {
        "pass": "OK",
        "warn": "LOW",
        "fail": "FAIL",
        "assumed": "ASSUMED",
        "derived": "DERIVED",
        "measured": "MEASURED",
    }
    return labels.get(status, status.upper())


# ==================== Theme-Aware Icon Colors ====================

# These are used with the token system for consistent coloring
ICON_COLORS = {
    "primary": "accent",      # Cyan - primary actions
    "secondary": "textMuted", # Muted - secondary actions
    "success": "semantic.pass_",   # Green - success states
    "warning": "semantic.warn",    # Amber - warnings
    "error": "semantic.fail",      # Red - errors
    "info": "accent",              # Cyan - info
    "disabled": "textMuted",       # Muted - disabled
}