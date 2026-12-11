"""Token-styled tables with sorting, filtering, and virtualization support."""

from __future__ import annotations

import customtkinter as ctk
import tkinter as tk
import tkinter.ttk as ttk
from typing import Any, Callable, Optional

from ..theme import get_theme_engine


class TokenTable(ctk.CTkFrame):
    """Feature-rich table with sorting, column resize, and selection."""

    def __init__(
        self,
        master: any,
        columns: list[dict[str, Any]],  # [{"key": "name", "label": "Name", "width": 150, "sortable": True}]
        data: list[dict[str, Any]] = None,
        selectable: bool = True,
        multi_select: bool = False,
        on_select: Optional[Callable[[list[dict]], None]] = None,
        on_double_click: Optional[Callable[[dict], None]] = None,
        striped: bool = True,
        **kwargs: any,
    ) -> None:
        self._theme = get_theme_engine()
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        super().__init__(
            master,
            fg_color=colors.bgCard.value,
            border_color=colors.border.value,
            border_width=1,
            corner_radius=12,
            **kwargs,
        )

        self.columns = columns
        self.data = data or []
        self.filtered_data = self.data.copy()
        self.selectable = selectable
        self.multi_select = multi_select
        self.on_select = on_select
        self.on_double_click = on_double_click
        self.striped = striped

        self._selected_indices: set[int] = set()
        self._sort_column: Optional[str] = None
        self._sort_reverse = False

        self._build_ui()

    def _build_ui(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        # Toolbar
        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.pack(fill="x", padx=8, pady=(8, 4))

        # Search
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *args: self._filter())
        search_entry = ctk.CTkEntry(
            toolbar,
            placeholder_text="Search...",
            textvariable=self.search_var,
            width=250,
            fg_color=colors.surface.value,
            border_color=colors.border.value,
        )
        search_entry.pack(side="left", padx=(0, 8))

        # Treeview (using tkinter Treeview for performance)
        style = ttk.Style()
        style.theme_use("default")
        style.configure(
            "Token.Treeview",
            background=colors.bgCard.value,
            foreground=colors.text.value,
            fieldbackground=colors.bgCard.value,
            borderwidth=0,
            font=("Inter", 11),
            rowheight=32,
        )
        style.configure(
            "Token.Treeview.Heading",
            background=colors.bgElev.value,
            foreground=colors.textMuted.value,
            font=("Inter", 10, "bold"),
            borderwidth=0,
        )
        style.map(
            "Token.Treeview",
            background=[("selected", colors.accent.value)],
            foreground=[("selected", colors.textInverse.value)],
        )

        column_keys = [c["key"] for c in self.columns]
        column_labels = [c["label"] for c in self.columns]

        self.tree = ttk.Treeview(
            self,
            columns=column_keys,
            show="headings",
            selectmode="extended" if self.multi_select else "browse",
            style="Token.Treeview",
        )

        for col in self.columns:
            key = col["key"]
            self.tree.heading(
                key,
                text=col["label"],
                command=lambda k=key: self._sort(k) if col.get("sortable", True) else None,
            )
            self.tree.column(
                key,
                width=col.get("width", 120),
                minwidth=col.get("minwidth", 60),
                anchor=col.get("anchor", "w"),
                stretch=col.get("stretch", True),
            )

        # Scrollbars
        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        # Layout
        self.tree.pack(side="left", fill="both", expand=True)
        ttk.Scrollbar(self, orient="vertical", command=self.tree.yview).pack(side="right", fill="y")
        ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview).pack(side="bottom", fill="x")

        # Bindings
        if self.selectable:
            self.tree.bind("<<TreeviewSelect>>", self._on_select)
        if self.on_double_click:
            self.tree.bind("<Double-1>", self._on_double_click)
        self.tree.bind("<Button-3>", self._show_context_menu)

        # Striped rows
        if self.striped:
            self.tree.tag_configure("oddrow", background=colors.surface.value)
            self.tree.tag_configure("evenrow", background=colors.surfaceHover.value)

        self._populate()

    def _populate(self) -> None:
        self.tree.delete(*self.tree.get_children())
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        for i, row in enumerate(self.filtered_data):
            values = [str(row.get(col["key"], "")) for col in self.columns]
            tags = ()
            if self.striped:
                tags = ("evenrow",) if i % 2 == 0 else ("oddrow",)
            self.tree.insert("", "end", iid=str(i), values=values, tags=tags)

    def _filter(self) -> None:
        query = self.search_var.get().lower() if hasattr(self, "search_var") else ""
        if not query:
            self.filtered_data = self.data.copy()
        else:
            self.filtered_data = [
                row for row in self.data
                if any(query in str(v).lower() for v in row.values())
            ]
        self._populate()
        self._selected_indices.clear()

    def _sort(self, column: str) -> None:
        if self._sort_column == column:
            self._sort_reverse = not self._sort_reverse
        else:
            self._sort_column = column
            self._sort_reverse = False

        def sort_key(row: dict) -> Any:
            val = row.get(column, "")
            try:
                return float(val)
            except (ValueError, TypeError):
                return str(val).lower()

        self.filtered_data.sort(key=sort_key, reverse=self._sort_reverse)
        self._populate()

    def _on_select(self, event: Any) -> None:
        selection = self.tree.selection()
        self._selected_indices = {int(idx) for idx in selection}
        if self.on_select:
            selected_rows = [self.filtered_data[i] for i in self._selected_indices]
            self.on_select(selected_rows)

    def _on_double_click(self, event: Any) -> None:
        if self.on_double_click:
            selection = self.tree.selection()
            if selection:
                idx = int(selection[0])
                self.on_double_click(self.filtered_data[idx])

    def _show_context_menu(self, event: Any) -> None:
        pass

    def set_data(self, data: list[dict[str, Any]]) -> None:
        self.data = data
        self.filtered_data = data.copy()
        self._populate()

    def get_selected(self) -> list[dict[str, Any]]:
        return [self.filtered_data[i] for i in self._selected_indices]

    def clear_selection(self) -> None:
        self.tree.selection_remove(self.tree.selection())
        self._selected_indices.clear()


class VirtualizedTable(TokenTable):
    """Table with virtualized rendering for large datasets (10k+ rows)."""

    def __init__(self, *args: Any, page_size: int = 1000, **kwargs: Any) -> None:
        self.page_size = page_size
        self._visible_range: tuple[int, int] = (0, 0)
        super().__init__(*args, **kwargs)

    def _populate(self) -> None:
        start, end = self._visible_range
        visible_data = self.filtered_data[start:end]

        self.tree.delete(*self.tree.get_children())
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        for i, row in enumerate(visible_data):
            actual_idx = start + i
            values = [str(row.get(col["key"], "")) for col in self.columns]
            tags = ()
            if self.striped:
                tags = ("evenrow",) if actual_idx % 2 == 0 else ("oddrow",)
            self.tree.insert("", "end", iid=str(actual_idx), values=values, tags=tags)

    def set_visible_range(self, start: int, end: int) -> None:
        self._visible_range = (max(0, start), min(len(self.filtered_data), end))
        self._populate()


# Need imports
import tkinter as tk
import tkinter.ttk as ttk
from typing import Any, Callable, Optional