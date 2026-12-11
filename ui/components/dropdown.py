"""Token-styled dropdown menu."""

from __future__ import annotations

import customtkinter as ctk
import tkinter as tk
from typing import Callable, Optional, Any

from ..theme import get_theme_engine


class TokenDropdown(ctk.CTkFrame):
    """Dropdown menu with token styling."""

    def __init__(
        self,
        master: any,
        items: list[dict[str, Any]] = None,
        trigger_text: str = "Menu",
        trigger_icon: str = "",
        on_select: Optional[Callable[[dict], None]] = None,
        **kwargs: any,
    ) -> None:
        self._theme = get_theme_engine()
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        super().__init__(
            master,
            fg_color="transparent",
            **kwargs,
        )

        self.items = items or []
        self.on_select = on_select
        self._menu: Optional[ctk.CTkToplevel] = None
        self._open = False

        self._build_trigger(trigger_text, trigger_icon)

    def _build_trigger(self, text: str, icon: str) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        self.trigger = ctk.CTkButton(
            self,
            text=f"{icon} {text}" if icon else text,
            fg_color=colors.surface.value,
            hover_color=colors.surfaceHover.value,
            text_color=colors.text.value,
            border_color=colors.border.value,
            border_width=1,
            corner_radius=8,
            height=36,
            font=("Inter", 12),
            command=self._toggle,
            anchor="w",
        )
        self.trigger.pack(fill="x")

        self.trigger.bind("<FocusOut>", self._on_focus_out)

    def _toggle(self) -> None:
        if self._open:
            self._close()
        else:
            self._open_menu()

    def _open_menu(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        self._menu = ctk.CTkToplevel(self)
        self._menu.withdraw()
        self._menu.overrideredirect(True)
        self._menu.attributes("-topmost", True)

        # Menu frame
        menu_frame = ctk.CTkFrame(
            self._menu,
            fg_color=colors.bgCard.value,
            border_color=colors.border.value,
            border_width=1,
            corner_radius=8,
        )
        menu_frame.pack(fill="both", expand=True, padx=2, pady=2)

        for item in self.items:
            self._add_menu_item(menu_frame, item)

        # Position below trigger
        self.update_idletasks()
        x = self.trigger.winfo_rootx()
        y = self.trigger.winfo_rooty() + self.trigger.winfo_height() + 2
        self._menu.geometry(f"+{x}+{y}")

        self._menu.deiconify()
        self._menu.focus_set()
        self._open = True

        # Bind outside click
        self._menu.bind("<FocusOut>", self._on_focus_out)
        self._menu.bind("<Escape>", lambda e: self._close())

    def _add_menu_item(self, parent: ctk.CTkFrame, item: dict) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        if item.get("divider"):
            div = ctk.CTkFrame(parent, fg_color=colors.border.value, height=1)
            div.pack(fill="x", padx=8, pady=4)
            return

        btn = ctk.CTkButton(
            parent,
            text=item.get("label", ""),
            fg_color="transparent",
            hover_color=colors.surface.value,
            text_color=colors.text.value,
            anchor="w",
            height=32,
            corner_radius=4,
            font=("Inter", 11),
            command=lambda: self._on_select(item),
        )
        btn.pack(fill="x", padx=4, pady=2)

        if item.get("shortcut"):
            ctk.CTkLabel(
                btn,
                text=item["shortcut"],
                font=("Inter", 9),
                text_color=colors.textMuted.value,
            ).pack(side="right", padx=12)

    def _on_select(self, item: dict) -> None:
        if self.on_select:
            self.on_select(item)
        self._close()

    def _on_focus_out(self, event: Any) -> None:
        # Delay to allow click on menu items
        self.after(100, self._check_focus)

    def _check_focus(self) -> None:
        if self._menu and not self._menu.focus_get():
            self._close()

    def _close(self) -> None:
        if self._menu:
            self._menu.destroy()
            self._menu = None
        self._open = False

    def set_items(self, items: list[dict[str, Any]]) -> None:
        self.items = items

    def destroy(self) -> None:
        self._close()
        super().destroy()