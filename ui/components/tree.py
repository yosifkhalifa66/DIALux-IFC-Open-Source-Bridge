"""Token-styled tree views for hierarchical data."""

from __future__ import annotations

import customtkinter as ctk
import tkinter as tk
import tkinter.ttk as ttk
from typing import Any, Callable, Optional


class TokenTreeView(ctk.CTkFrame):
    """Tree view with checkboxes, lazy loading, and token styling."""

    def __init__(
        self,
        master: any,
        columns: list[dict[str, Any]] = None,
        data: list[dict[str, Any]] = None,
        checkboxes: bool = False,
        on_select: Optional[Callable[[list[dict]], None]] = None,
        on_expand: Optional[Callable[[dict], None]] = None,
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

        self.columns = columns or [{"key": "name", "label": "Name", "width": 250}]
        self.data = data or []
        self.checkboxes = checkboxes
        self.on_select = on_select
        self.on_expand = on_expand
        self._nodes: dict[str, dict] = {}
        self._selected_iids: set[str] = set()

        self._build_ui()

    def _build_ui(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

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
        self.tree = ttk.Treeview(
            self,
            columns=column_keys,
            show="headings" if len(self.columns) > 1 else "tree headings",
            selectmode="extended",
            style="Token.Treeview",
        )

        for col in self.columns:
            key = col["key"]
            self.tree.heading(key, text=col["label"])
            self.tree.column(
                key,
                width=col.get("width", 150),
                minwidth=col.get("minwidth", 80),
                anchor=col.get("anchor", "w"),
                stretch=col.get("stretch", True),
            )

        # Scrollbars
        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        hsb.pack(side="bottom", fill="x")

        # Bindings
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<<TreeviewOpen>>", self._on_expand)

        self._populate()

    def _populate(self) -> None:
        self.tree.delete(*self.tree.get_children())
        self._nodes.clear()
        for item in self.data:
            self._insert_node("", item)

    def _insert_node(self, parent: str, data: dict) -> str:
        iid = str(id(data))
        values = [str(data.get(col["key"], "")) for col in self.columns]

        if len(self.columns) > 1:
            self.tree.insert(parent, "end", iid=iid, values=values)
        else:
            self.tree.insert(parent, "end", iid=iid, text=data.get("name", ""), values=values[1:])

        self._nodes[iid] = data

        # Children
        children = data.get("children", [])
        for child in children:
            self._insert_node(iid, child)

        return iid

    def _on_select(self, event: Any) -> None:
        self._selected_iids = set(self.tree.selection())
        if self.on_select:
            selected = [self._nodes[iid] for iid in self._selected_iids if iid in self._nodes]
            self.on_select(selected)

    def _on_expand(self, event: Any) -> None:
        if self.on_expand:
            selection = self.tree.selection()
            if selection:
                iid = selection[0]
                if iid in self._nodes:
                    self.on_expand(self._nodes[iid])

    def set_data(self, data: list[dict[str, Any]]) -> None:
        self.data = data
        self._populate()

    def get_selected(self) -> list[dict[str, Any]]:
        return [self._nodes[iid] for iid in self._selected_iids if iid in self._nodes]


class CheckableTreeView(TokenTreeView):
    """Tree view with tri-state checkboxes."""

    def __init__(self, *args: Any, on_check: Optional[Callable[[dict, bool], None]] = None, **kwargs: Any) -> None:
        self.on_check = on_check
        super().__init__(*args, checkboxes=True, **kwargs)

    def _build_ui(self) -> None:
        super()._build_ui()
        self.tree.bind("<Button-1>", self._on_click, add="+")

    def _on_click(self, event: Any) -> None:
        region = self.tree.identify("region", event.x, event.y)
        if region == "tree" or region == "cell":
            iid = self.tree.identify_row(event.y)
            if iid and iid in self._nodes:
                data = self._nodes[iid]
                data["checked"] = not data.get("checked", False)
                self._update_check_state(iid, data["checked"])
                if self.on_check:
                    self.on_check(data, data["checked"])

    def _update_check_state(self, iid: str, checked: bool) -> None:
        # Update children
        for child in self.tree.get_children(iid):
            if child in self._nodes:
                self._nodes[child]["checked"] = checked
                self._update_check_state(child, checked)
        # Update parent (tri-state)
        parent = self.tree.parent(iid)
        if parent:
            self._update_parent_check(parent)

    def _update_parent_check(self, iid: str) -> None:
        children = self.tree.get_children(iid)
        if not children:
            return
        checked = [c for c in children if self._nodes.get(c, {}).get("checked", False)]
        if len(checked) == len(children):
            self._nodes[iid]["checked"] = True
        elif len(checked) == 0:
            self._nodes[iid]["checked"] = False
        else:
            self._nodes[iid]["checked"] = "mixed"
        parent = self.tree.parent(iid)
        if parent:
            self._update_parent_check(parent)

# Need imports
from ..theme import get_theme_engine
from typing import Any, Callable, Optional