"""Platform utilities."""

from __future__ import annotations

import sys
import platform


def is_windows() -> bool:
    return sys.platform == "win32"


def is_macos() -> bool:
    return sys.platform == "darwin"


def is_linux() -> bool:
    return sys.platform.startswith("linux")


def get_os_version() -> str:
    return platform.version()


def get_arch() -> str:
    return platform.machine()


def is_64bit() -> bool:
    return sys.maxsize > 2**32