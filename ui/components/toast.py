"""Token-styled toast notifications — Velvet theme."""

from __future__ import annotations

import customtkinter as ctk
import threading
import time
from typing import Literal, Optional, Callable
from collections import deque

from ..theme import get_theme_engine
from ..utils.icons import Icons


class ToastManager:
    """Global toast notification manager."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True

        self._toasts = deque()
        self._max_visible = 4
        self._container = None
        self._root = None

    def set_root(self, root: ctk.CTk) -> None:
        """Initialize the toast container attached to the root window."""
        self._root = root
        theme = get_theme_engine()

        self._container = ctk.CTkFrame(root, fg_color="transparent")
        self._container.place(relx=1.0, rely=1.0, anchor="se", x=-24, y=-24)

    def _show(self, message: str, type_: Literal["info", "success", "warning", "error"], duration: int = 4000) -> None:
        if not self._root:
            return

        theme = get_theme_engine()

        # Colors based on type
        type_colors = {
            "info": (theme.get_color("accent"), theme.get_color("accentSubtle")),
            "success": (theme.get_color("success"), theme.get_color("successSubtle")),
            "warning": (theme.get_color("warning"), theme.get_color("warningSubtle")),
            "error": (theme.get_color("error"), theme.get_color("errorSubtle")),
        }

        accent_color, bg_color = type_colors.get(type_, type_colors["info"])
        text_color = get_theme_engine().get_color("textInverse")

        # Create toast
        toast = ctk.CTkFrame(
            self._container,
            fg_color=bg_color,
            border_color=accent_color,
            border_width=2,
            corner_radius=10,
        )

        # Icon + message
        icons = {"info": "ℹ️", "success": "✅", "warning": "⚠️", "error": "❌"}
        icon = icons.get(type_, "ℹ️")

        content = ctk.CTkFrame(toast, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=16, pady=12)

        ctk.CTkLabel(
            content,
            text=icon,
            font=("Inter", 16, "normal"),
        ).pack(side="left", padx=(0, 12))

        ctk.CTkLabel(
            content,
            text=message,
            font=("Inter", 13, "normal"),
            text_color=text_color,
            wraplength=300,
            justify="left",
        ).pack(side="left", fill="x", expand=True)

        # Close button
        close_btn = ctk.CTkButton(
            content,
            text="✕",
            width=24,
            height=24,
            corner_radius=4,
            fg_color="transparent",
            hover_color="rgba(255,255,255,0.1)",
            text_color=text_color,
            font=("Inter", 12, "bold"),
            command=lambda: self._dismiss(toast),
        )
        close_btn.pack(side="right", padx=(8, 0))

        # Add to queue
        self._toasts.append((toast, duration))

        # Show with animation
        toast.pack(fill="x", pady=(0, 8), padx=4)

        # Limit visible toasts
        if len(self._toasts) > self._max_visible:
            old_toast, _ = self._toasts.popleft()
            self._dismiss(old_toast, animate=False)

        # Auto-dismiss
        if duration > 0:
            self._root.after(duration, lambda: self._dismiss(toast))

    def _dismiss(self, toast: ctk.CTkFrame, animate: bool = True) -> None:
        def remove():
            try:
                toast.pack_forget()
                toast.destroy()
            except Exception:
                pass

            # Remove from queue
            self._toasts = deque((t, d) for t, d in self._toasts if t != toast)

        if animate:
            # Fade out animation
            for alpha in [0.8, 0.6, 0.4, 0.2, 0]:
                try:
                    toast.attributes("-alpha", alpha)
                except Exception:
                    pass
                time.sleep(0.03)
            remove()
        else:
            remove()

    def info(self, title: str, message: str, duration: int = 4000) -> None:
        self._show(f"{title}: {message}", "info", duration)

    def success(self, title: str, message: str, duration: int = 4000) -> None:
        self._show(f"{title}: {message}", "success", duration)

    def warning(self, title: str, message: str, duration: int = 6000) -> None:
        self._show(f"{title}: {message}", "warning", duration)

    def error(self, title: str, message: str, duration: int = 8000) -> None:
        self._show(f"{title}: {message}", "error", duration)


# Global instance
_toast_manager = None


def initialize_toasts(root: ctk.CTk) -> ToastManager:
    """Initialize the global toast manager with the root window."""
    global _toast_manager
    if _toast_manager is None:
        _toast_manager = ToastManager()
    _toast_manager.set_root(root)
    return _toast_manager


def get_toast_manager() -> ToastManager:
    """Get the global toast manager instance."""
    global _toast_manager
    if _toast_manager is None:
        _toast_manager = ToastManager()
    return _toast_manager