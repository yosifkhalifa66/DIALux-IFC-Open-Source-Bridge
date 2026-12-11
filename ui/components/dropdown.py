"""Token-styled dropdown menu component — Velvet theme."""

from __future__ import annotations

import customtkinter as ctk
from typing import List, Optional, Callable, Any

from ..theme import get_theme_engine


class TokenDropdown(ctk.CTkFrame):
    """Custom dropdown menu with token styling and keyboard navigation."""

    def __init__(
        self,
        master: any,
        options: List[dict] = None,
        placeholder: str = "Select...",
        on_change: Optional[Callable[[str], None]] = None,
        width: int = 200,
        **kwargs: any,
    ) -> None:
        theme = get_theme_engine()
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        self._options = options or []
        self._placeholder = placeholder
        self._on_change = on_change
        self._selected_value = None
        self._is_open = False

        super().__init__(master, fg_color="transparent", **kwargs)

        # Trigger button
        self._trigger = ctk.CTkButton(
            self,
            text=self._placeholder,
            font=("Inter", 13, "normal"),
            height=40,
            width=width,
            corner_radius=8,
            fg_color=theme.get_color("surface"),
            border_color=theme.get_color("border"),
            border_width=1,
            text_color=theme.get_color("textMuted"),
            hover_color=theme.get_color("surfaceHover"),
            anchor="w",
            command=self._toggle_dropdown,
        )
        self._trigger.pack(fill="x")

        # Dropdown menu (hidden initially)
        self._dropdown = ctk.CTkFrame(
            self,
            fg_color=theme.get_color("bgCard"),
            border_color=theme.get_color("border"),
            border_width=1,
            corner_radius=8,
        )
        self._dropdown.pack(fill="x", pady=(4, 0))
        self._dropdown.pack_forget()

        # Build option buttons
        self._build_options()

        # Click outside to close
        self.bind("<FocusOut>", self._on_focus_out)

    def _build_options(self) -> None:
        theme = get_theme_engine()

        for option in self._options:
            label = option.get("label", option.get("value", ""))
            value = option.get("value", label)

            btn = ctk.CTkButton(
                self._dropdown,
                text=label,
                font=("Inter", 13, "normal"),
                height=36,
                corner_radius=6,
                fg_color="transparent",
                hover_color=theme.get_color("surfaceHover"),
                text_color=theme.get_color("text"),
                anchor="w",
                command=lambda v=value: self._select(v),
            )
            btn.pack(fill="x", padx=4, pady=2)

    def _toggle_dropdown(self) -> None:
        self._is_open = not self._is_open
        if self._is_open:
            self._dropdown.pack(fill="x", pady=(4, 0))
            self.lift()
        else:
            self._dropdown.pack_forget()

    def _select(self, value: str) -> None:
        # Find the label for the selected value
        label = next((opt["label"] for opt in self._options if opt["value"] == value), value)
        self._trigger.configure(text=label, text_color=self._theme.get_color("text"))
        self._selected_value = value
        self._is_open = False
        self._dropdown.pack_forget()

        if self._on_change:
            self._on_change(value)

    def _on_focus_out(self, event: any) -> None:
        # Close dropdown when clicking outside
        if self._is_open and not self._dropdown.winfo_containing(event.x_root, event.y_root):
            self._is_open = False
            self._dropdown.pack_forget()

    def get(self) -> Optional[str]:
        return self._selected_value

    def set(self, value: str) -> None:
        self._select(value)

    def set_options(self, options: List[dict]) -> None:
        self._options = options
        # Rebuild dropdown
        for widget in self._dropdown.winfo_children():
            widget.destroy()
        self._build_options()