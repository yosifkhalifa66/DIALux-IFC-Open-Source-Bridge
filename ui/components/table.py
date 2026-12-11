"""Token-styled table component — Velvet theme."""

from __future__ import annotations

import customtkinter as ctk
from typing import List, Dict, Any, Callable, Optional

from ..theme import get_theme_engine


class TokenTable(ctk.CTkFrame):
    """Data table with sorting, selection, and consistent styling."""

    def __init__(
        self,
        master: any,
        columns: List[Dict[str, Any]] = None,
        data: List[Dict[str, Any]] = None,
        on_select: Optional[Callable[[Dict[str, Any]], None]] = None,
        on_double_click: Optional[Callable[[Dict[str, Any]], None]] = None,
        sortable: bool = True,
        selectable: bool = True,
        **kwargs: any,
    ) -> None:
        theme = get_theme_engine()
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        self._columns = columns or []
        self._data = data or []
        self._on_select = on_select
        self._on_double_click = on_double_click
        self._sortable = sortable
        self._selectable = selectable
        self._selected_row = None
        self._sort_column = None
        self._sort_ascending = True

        super().__init__(master, fg_color="transparent", **kwargs)

        self._build_ui()

    def _build_ui(self) -> None:
        theme = get_theme_engine()
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        # Container
        self._container = ctk.CTkFrame(self, fg_color="transparent")
        self._container.pack(fill="both", expand=True)

        # Header
        self._header = ctk.CTkFrame(self._container, fg_color="transparent", height=40)
        self._header.pack(fill="x")
        self._header.pack_propagate(False)

        # Body with scroll
        self._body_container = ctk.CTkScrollableFrame(
            self._container,
            fg_color="transparent",
            scrollbar_button_color=theme.get_color("border"),
            scrollbar_button_hover_color=theme.get_color("textMuted"),
        )
        self._body_container.pack(fill="both", expand=True, pady=(4, 0))

        # Build header
        self._header_widgets = []
        for col in self._columns:
            col_frame = ctk.CTkFrame(self._header, fg_color="transparent")
            col_frame.pack(side="left", fill="y", padx=8)

            label = ctk.CTkLabel(
                col_frame,
                text=col["label"],
                font=("Inter", 11, "bold"),
                text_color=theme.get_color("textSecondary"),
                anchor="w",
            )
            label.pack(side="left")

            if col.get("sortable", False):
                sort_btn = ctk.CTkButton(
                    col_frame,
                    text="↕",
                    width=20,
                    height=20,
                    corner_radius=4,
                    fg_color="transparent",
                    hover_color=theme.get_color("surfaceHover"),
                    text_color=theme.get_color("textMuted"),
                    font=("Inter", 10, "normal"),
                    command=lambda c=col["key"]: self._sort_by(c),
                )
                sort_btn.pack(side="left", padx=(4, 0))

            self._header_widgets.append({"frame": col_frame, "key": col["key"]})

    def set_data(self, data: List[Dict[str, Any]]) -> None:
        self._data = data
        self._render_rows()

    def _render_rows(self) -> None:
        theme = get_theme_engine()
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        # Clear existing rows
        for widget in self._body_container.winfo_children():
            widget.destroy()

        for row_idx, row_data in enumerate(self._data):
            is_selected = self._selected_row == row_idx

            row_frame = ctk.CTkFrame(
                self._body_container,
                fg_color=theme.get_color("bgCard") if not is_selected else theme.get_color("accentSubtle"),
                border_color=theme.get_color("border") if not is_selected else theme.get_color("accent"),
                border_width=1 if is_selected else 0,
                corner_radius=8,
                height=40,
            )
            row_frame.pack(fill="x", pady=2, padx=4)
            row_frame.pack_propagate(False)

            if self._selectable:
                row_frame.bind("<Button-1>", lambda e, idx=row_idx: self._select_row(idx))
                row_frame.bind("<Double-Button-1>", lambda e, idx=row_idx: self._double_click_row(idx))
                row_frame.configure(cursor="hand2")

            for col in self._columns:
                key = col["key"]
                value = row_data.get(key, "")
                width = col.get("width", 120)
                anchor = col.get("anchor", "w")

                cell_frame = ctk.CTkFrame(self._body_frame, fg_color="transparent", width=width)
                cell_frame.pack(side="left", fill="y", padx=8)
                cell_frame.pack_propagate(False)

                # Format value
                if isinstance(value, float):
                    display_value = f"{value:.2f}"
                else:
                    display_value = str(value)

                label = ctk.CTkLabel(
                    cell_frame,
                    text=display_value,
                    font=("Inter", 12, "normal"),
                    text_color=theme.get_color("text"),
                    anchor=anchor,
                )
                label.pack(fill="both", expand=True)

    def _select_row(self, index: int) -> None:
        if not self._selectable:
            return

        self._selected_row = index
        self._render_rows()

        if self._on_select:
            self._on_select(self._data[index])

    def _double_click_row(self, index: int) -> None:
        if self._on_double_click:
            self._on_double_click(self._data[index])

    def _sort_by(self, column: str) -> None:
        if not self._sortable:
            return

        if self._sort_column == column:
            self._sort_ascending = not self._sort_ascending
        else:
            self._sort_column = column
            self._sort_ascending = True

        reverse = not self._sort_ascending
        self._data.sort(key=lambda x: x.get(self._sort_column, ""), reverse=reverse)
        self._render_rows()