"""Token-styled tree view component — Velvet theme."""

from __future__ import annotations

import customtkinter as ctk
from typing import List, Dict, Any, Callable, Optional

from ..theme import get_theme_engine


class TokenTreeView(ctk.CTkFrame):
    """Hierarchical tree view with expand/collapse, selection, and consistent styling."""

    def __init__(
        self,
        master: any,
        columns: List[Dict[str, Any]] = None,
        data: List[Dict[str, Any]] = None,
        on_select: Optional[Callable[[Dict[str, Any]], None]] = None,
        on_expand: Optional[Callable[[Dict[str, Any]], None]] = None,
        show_icons: bool = True,
        **kwargs: any,
    ) -> None:
        theme = get_theme_engine()
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        self._columns = columns or [{"key": "name", "label": "Element", "width": 220}]
        self._data = data or []
        self._on_select = on_select
        self._on_expand = on_expand
        self._show_icons = show_icons
        self._expanded_items = set()
        self._selected_item = None

        super().__init__(master, fg_color="transparent", **kwargs)

        self._build_ui()

    def _build_ui(self) -> None:
        theme = get_theme_engine()
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        # Container with scroll
        self._container = ctk.CTkScrollableFrame(
            self,
            fg_color="transparent",
            scrollbar_button_color=theme.get_color("border"),
            scrollbar_button_hover_color=theme.get_color("textMuted"),
        )
        self._container.pack(fill="both", expand=True)

        self._render()

    def _render(self) -> None:
        theme = get_theme_engine()

        # Clear existing
        for widget in self._container.winfo_children():
            widget.destroy()

        for item in self._data:
            self._render_item(item, level=0)

    def _render_item(self, item: Dict[str, Any], level: int = 0) -> None:
        theme = get_theme_engine()
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        item_id = item.get("id", item.get("name", ""))
        is_expanded = item_id in self._expanded_items
        is_selected = self._selected_item == item_id
        has_children = "children" in item and len(item.get("children", [])) > 0

        # Item frame
        item_frame = ctk.CTkFrame(
            self._container,
            fg_color=theme.get_color("accentSubtle") if is_selected else "transparent",
            border_color=theme.get_color("accent") if is_selected else "transparent",
            border_width=1 if is_selected else 0,
            corner_radius=6,
            height=32,
        )
        item_frame.pack(fill="x", pady=1, padx=4)
        item_frame.pack_propagate(False)

        if self._on_select:
            item_frame.bind("<Button-1>", lambda e, i=item: self._select_item(i))
            item_frame.configure(cursor="hand2")

        # Indentation
        indent = level * 20
        indent_frame = ctk.CTkFrame(self._item_frame, fg_color="transparent", width=indent)
        self._item_frame = ctk.CTkFrame(item_frame, fg_color="transparent")
        self._item_frame.pack(fill="x", padx=(indent + 8, 8), pady=4)

        # Expand/collapse indicator
        if has_children:
            expand_icon = "▼" if is_expanded else "▶"
            expand_btn = ctk.CTkButton(
                self._item_frame,
                text=expand_icon,
                width=20,
                height=20,
                corner_radius=4,
                fg_color="transparent",
                hover_color=theme.get_color("surfaceHover"),
                text_color=theme.get_color("textMuted"),
                font=("Inter", 10, "normal"),
                command=lambda: self._toggle_expand(item),
            )
            self._expand_btn = expand_btn
            expand_btn.pack(side="left", padx=(0, 4))

        # Icon
        if self._show_icons:
            icon = item.get("icon", "📄")
            ctk.CTkLabel(
                self._item_frame,
                text=icon,
                font=("Inter", 14, "normal"),
            ).pack(side="left", padx=(0, 8))

        # Name
        name = item.get("name", "Unnamed")
        ctk.CTkLabel(
            self._item_frame,
            text=name,
            font=("Inter", 13, "normal"),
            text_color=theme.get_color("text"),
            anchor="w",
        ).pack(side="left", fill="x", expand=True)

        # Type badge
        if "type" in item:
            from .badge import StatusBadge
            StatusBadge(
                self._item_frame,
                status="info",
                text=item["type"],
                size="sm",
            ).pack(side="right", padx=(8, 0))

        # Render children if expanded
        if is_expanded and has_children:
            for child in item.get("children", []):
                self._render_item(child, level + 1)

    def _select_item(self, item: Dict[str, Any]) -> None:
        self._selected_item = item.get("id", item.get("name", ""))
        self._render()

        if self._on_select:
            self._on_select(item)

    def _toggle_expand(self, item: Dict[str, Any]) -> None:
        item_id = item.get("id", item.get("name", ""))
        if item_id in self._expanded_items:
            self._expanded_items.remove(item_id)
        else:
            self._expanded_items.add(item_id)
        self._render()

        if self._on_expand:
            self._on_expand(item)

    def set_data(self, data: List[Dict[str, Any]]) -> None:
        self._data = data
        self._expanded_items.clear()
        self._selected_item = None
        self._render()