"""Toast notification system with token styling."""

from __future__ import annotations

import customtkinter as ctk
import tkinter as tk
from typing import Optional, Callable, Literal
from dataclasses import dataclass
from enum import Enum
import time

from ..theme import get_theme_engine
from .badge import StatusBadge


class ToastType(Enum):
    INFO = "info"
    SUCCESS = "success"
    WARNING = "warning"
    ERROR = "error"


@dataclass
class Toast:
    id: str
    type: ToastType
    title: str
    message: str = ""
    duration: int = 5000  # ms, 0 = persistent
    action_text: str = ""
    action_callback: Optional[Callable] = None
    dismissible: bool = True


class ToastManager:
    """Manages toast notifications."""

    def __init__(self, parent: ctk.CTk) -> None:
        self.parent = parent
        self._toasts: list[Toast] = []
        self._container: Optional[ctk.CTkFrame] = None
        self._theme = get_theme_engine()
        self._build_container()

    def _build_container(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        self._container = ctk.CTkFrame(
            self.parent,
            fg_color="transparent",
        )
        self._container.place(relx=1.0, rely=1.0, anchor="se", x=-16, y=-16)

    def show(
        self,
        type: ToastType,
        title: str,
        message: str = "",
        duration: int = 5000,
        action_text: str = "",
        action_callback: Optional[Callable] = None,
    ) -> str:
        toast_id = f"toast_{int(time.time() * 1000)}"
        toast = Toast(
            id=toast_id,
            type=type,
            title=title,
            message=message,
            duration=duration,
            action_text=action_text,
            action_callback=action_callback,
        )
        self._toasts.append(toast)
        self._render_toast(toast)
        return toast_id

    def _render_toast(self, toast: Toast) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        type_colors = {
            ToastType.INFO: colors.accent.value,
            ToastType.SUCCESS: colors.semantic.pass_.value,
            ToastType.WARNING: colors.semantic.warn.value,
            ToastType.ERROR: colors.semantic.fail.value,
        }

        accent_color = type_colors.get(toast.type, colors.accent.value)

        toast_frame = ctk.CTkFrame(
            self._container,
            fg_color=colors.bgCard.value,
            border_color=accent_color,
            border_width=2,
            corner_radius=12,
        )
        toast_frame.pack(fill="x", pady=4, padx=4, anchor="e")

        # Content
        content = ctk.CTkFrame(toast_frame, fg_color="transparent")
        content.pack(fill="x", padx=12, pady=10)

        # Title row
        title_row = ctk.CTkFrame(content, fg_color="transparent")
        title_row.pack(fill="x")

        # Icon/accent bar
        accent_bar = ctk.CTkFrame(
            title_row,
            fg_color=accent_color,
            width=4,
            height=24,
            corner_radius=2,
        )
        accent_bar.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(
            title_row,
            text=toast.title,
            font=("Inter", 12, "bold"),
            text_color=colors.text.value,
        ).pack(side="left")

        # Dismiss button
        if toast.dismissible:
            dismiss_btn = ctk.CTkButton(
                title_row,
                text="✕",
                width=24,
                height=24,
                fg_color="transparent",
                text_color=colors.textMuted.value,
                hover_color=colors.surface.value,
                corner_radius=4,
                command=lambda: self.dismiss(toast.id),
            )
            dismiss_btn.pack(side="right")

        # Message
        if toast.message:
            ctk.CTkLabel(
                content,
                text=toast.message,
                font=("Inter", 11),
                text_color=colors.textMuted.value,
                wraplength=300,
                justify="left",
            ).pack(fill="x", pady=(6, 0))

        # Action button
        if toast.action_text and toast.action_callback:
            action_btn = ctk.CTkButton(
                content,
                text=toast.action_text,
                command=lambda: self._on_action(toast),
                fg_color=accent_color,
                hover_color=accent_color,
                text_color=colors.textInverse.value,
                height=28,
                corner_radius=6,
                font=("Inter", 10, "bold"),
            )
            action_btn.pack(anchor="e", pady=(8, 0))

        # Store reference for dismissal
        toast_frame.toast_id = toast.id

        # Auto-dismiss
        if toast.duration > 0:
            self.parent.after(toast.duration, lambda: self.dismiss(toast.id))

    def _on_action(self, toast: Toast) -> None:
        if toast.action_callback:
            toast.action_callback()
        self.dismiss(toast.id)

    def dismiss(self, toast_id: str) -> None:
        self._toasts = [t for t in self._toasts if t.id != toast_id]
        # Re-render all
        for widget in self._container.winfo_children():
            if hasattr(widget, "toast_id") and widget.toast_id == toast_id:
                widget.destroy()
                break

    def dismiss_all(self) -> None:
        self._toasts.clear()
        for widget in self._container.winfo_children():
            widget.destroy()

    def info(self, title: str, message: str = "", **kwargs) -> str:
        return self.show(ToastType.INFO, title, message, **kwargs)

    def success(self, title: str, message: str = "", **kwargs) -> str:
        return self.show(ToastType.SUCCESS, title, message, **kwargs)

    def warning(self, title: str, message: str = "", **kwargs) -> str:
        return self.show(ToastType.WARNING, title, message, **kwargs)

    def error(self, title: str, message: str = "", **kwargs) -> str:
        return self.show(ToastType.ERROR, title, message, **kwargs)


# Global instance
_toast_manager: Optional[ToastManager] = None


def initialize_toasts(parent: ctk.CTk) -> ToastManager:
    global _toast_manager
    _toast_manager = ToastManager(parent)
    return _toast_manager


def get_toast_manager() -> ToastManager:
    if _toast_manager is None:
        raise RuntimeError("ToastManager not initialized. Call initialize_toasts() first.")
    return _toast_manager


def emit_toast(
    type: ToastType,
    title: str,
    message: str = "",
    **kwargs,
) -> str:
    """Convenience function to emit a toast."""
    return get_toast_manager().show(type, title, message, **kwargs)