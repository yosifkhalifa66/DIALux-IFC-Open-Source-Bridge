"""CAD Heights & Levels Panel — Expert mode panel for height/level settings."""

from __future__ import annotations

import customtkinter as ctk
import tkinter as tk
from typing import Callable, Optional

from ..theme import get_theme_engine
from ..components import (
    PrimaryButton, SecondaryButton, TokenCard,
    TokenEntry, TokenComboBox, TokenCheckBox,
    StatusBadge,
)
from ..utils.icons import Icons


class CADHeightsPanel(ctk.CTkFrame):
    """Heights & Levels panel for Expert mode CAD track."""

    def __init__(
        self,
        master: any,
        on_settings_change: Optional[Callable[[dict], None]] = None,
        **kwargs: any,
    ) -> None:
        self._theme = get_theme_engine()
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        super().__init__(
            master,
            fg_color=colors.bgElev.value,
            border_color=colors.border.value,
            border_width=1,
            corner_radius=12,
            **kwargs,
        )

        self.on_settings_change = on_settings_change

        # Settings state
        self.settings = {
            "global_room_height": 3.0,
            "global_workplane": 0.85,
            "slab_thickness": 0.2,
            "exterior_wall_thickness": 0.25,
            "interior_wall_thickness": 0.15,
            "per_room_heights": {},
            "units": "metres",
            "min_room_area": 0.5,
        }

        self.per_room_heights: dict[str, float] = {}
        self.detected_rooms: list[dict] = []

        self._build_ui()

    def _build_ui(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # Header
        header = ctk.CTkFrame(self, fg_color="transparent", height=44)
        header.grid(row=0, column=0, sticky="ew", padx=12, pady=8)
        header.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            header,
            text=f"{Icons.SETTINGS}  Heights & Levels",
            font=("Inter", 12, "bold"),
            text_color=colors.textMuted.value,
        ).grid(row=0, column=0, sticky="w")

        # Collapse button
        self.collapsed = False
        self.toggle_btn = ctk.CTkButton(
            header,
            text=Icons.CHEVRON_UP,
            width=28,
            height=28,
            fg_color="transparent",
            text_color=colors.textMuted.value,
            hover_color=colors.surface.value,
            corner_radius=6,
            command=self._toggle_collapse,
        )
        self.toggle_btn.grid(row=0, column=1, sticky="e")

        # Content
        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        self.content.grid_columnconfigure(0, weight=1)

        self._build_global_settings()
        self._build_per_room_overrides()

    def _build_global_settings(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        card = TokenCard(self.content, elevated=True, padded=True)
        card.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(
            card,
            text=f"{Icons.SETTINGS}  Global Settings",
            font=("Inter", 12, "bold"),
            text_color=colors.text.value,
        ).pack(anchor="w", pady=(0, 12))

        # Grid layout
        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.pack(fill="x")
        grid.grid_columnconfigure(1, weight=1)
        grid.grid_columnconfigure(3, weight=1)

        # Row 0: Room height + Workplane
        ctk.CTkLabel(grid, text="Room Height (m):", font=("Inter", 11), anchor="w").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)
        self.room_height_var = tk.StringVar(value="3.0")
        self.room_height_entry = TokenEntry(grid, textvariable=self._make_callback("global_room_height"), width=100)
        self.room_height_entry.grid(row=0, column=1, sticky="w", pady=4)

        ctk.CTkLabel(grid, text="Workplane (m):", font=("Inter", 11), anchor="w").grid(row=0, column=2, sticky="w", padx=(24, 8), pady=4)
        self.workplane_var = tk.StringVar(value="0.85")
        self.workplane_entry = TokenEntry(grid, textvariable=self._make_callback("global_workplane"), width=100)
        self.workplane_entry.grid(row=0, column=3, sticky="w", pady=4)

        # Row 1: Slab thickness + Exterior wall thickness
        ctk.CTkLabel(grid, text="Slab Thickness (m):", font=("Inter", 11), anchor="w").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=4)
        self.slab_thickness_var = tk.StringVar(value="0.2")
        self.slab_entry = TokenEntry(grid, textvariable=self._make_callback("slab_thickness"), width=100)
        self.slab_entry.grid(row=1, column=1, sticky="w", pady=4)

        ctk.CTkLabel(grid, text="Ext. Wall Thickness (m):", font=("Inter", 11), anchor="w").grid(row=1, column=2, sticky="w", padx=(24, 8), pady=4)
        self.ext_wall_var = tk.StringVar(value="0.25")
        self.ext_wall_entry = TokenEntry(grid, textvariable=self._make_callback("exterior_wall_thickness"), width=100)
        self.ext_wall_entry.grid(row=1, column=3, sticky="w", pady=4)

        # Row 2: Interior wall thickness + Units
        ctk.CTkLabel(grid, text="Int. Wall Thickness (m):", font=("Inter", 11), anchor="w").grid(row=2, column=0, sticky="w", padx=(0, 8), pady=4)
        self.int_wall_var = tk.StringVar(value="0.15")
        self.int_wall_entry = TokenEntry(grid, textvariable=self._make_callback("interior_wall_thickness"), width=100)
        self.int_wall_entry.grid(row=2, column=1, sticky="w", pady=4)

        ctk.CTkLabel(grid, text="Drawing Units:", font=("Inter", 11), anchor="w").grid(row=2, column=2, sticky="w", padx=(24, 8), pady=4)
        self.units_var = tk.StringVar(value="metres")
        self.units_combo = ctk.CTkComboBox(
            grid,
            values=["metres", "millimetres", "centimetres", "feet", "inches"],
            variable=self.units_var,
            width=140,
            command=lambda v: self._on_setting_change("units", v),
        )
        self.units_combo.grid(row=2, column=3, sticky="w", pady=4)

        # Row 3: Min room area
        ctk.CTkLabel(grid, text="Min Room Area (m²):", font=("Inter", 11), anchor="w").grid(row=3, column=0, sticky="w", padx=(0, 8), pady=4)
        self.min_area_var = tk.StringVar(value="0.5")
        TokenEntry(grid, textvariable=self._make_callback("min_room_area"), width=100).grid(row=3, column=1, sticky="w", pady=4)

    def _build_per_room_overrides(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        card = TokenCard(self.content, elevated=True, padded=True)
        card.pack(fill="both", expand=True)
        card.grid_rowconfigure(1, weight=1)
        card.grid_columnconfigure(0, weight=1)

        # Header
        header = ctk.CTkFrame(card, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        ctk.CTkLabel(
            card,
            text=f"{Icons.EDIT}  Per-Room Height Overrides",
            font=("Inter", 12, "bold"),
            text_color=colors.text.value,
        ).grid(row=0, column=0, sticky="w")

        # Bulk actions
        bulk_frame = ctk.CTkFrame(card, fg_color="transparent")
        bulk_frame.grid(row=0, column=1, sticky="e")

        from ..components import SecondaryButton
        SecondaryButton(
            bulk_frame,
            text=f"{Icons.EDIT}  Set All to Global",
            command=self._set_all_global,
            width=150,
        ).pack(side="left", padx=(0, 8))

        SecondaryButton(
            bulk_frame,
            text=f"{Icons.REFRESH}  Clear All",
            command=self._clear_overrides,
            width=120,
        ).pack(side="left")

        # Room height table (using text widget for simplicity)
        self.heights_text = ctk.CTkTextbox(self, height=160, font=("JetBrains Mono", 10))
        self.heights_text.grid(row=1, column=0, sticky="nsew")
        self.heights_text.configure(state="disabled")

    def _make_callback(self, key: str) -> Callable[[str], None]:
        def callback(value: str) -> None:
            try:
                self.settings[key] = float(value)
            except ValueError:
                self.settings[key] = value
            if self.on_settings_change:
                self.on_settings_change(self.settings)
        return callback

    def _on_setting_change(self, key: str, value: str) -> None:
        try:
            self.settings[key] = float(value)
        except ValueError:
            self.settings[key] = value
        if self.on_settings_change:
            self.on_settings_change(self.settings)

    def set_detected_rooms(self, rooms: list[dict]) -> None:
        """Update the panel with detected rooms."""
        self.detected_rooms = rooms
        self._rebuild_heights_table()

    def _rebuild_heights_table(self) -> None:
        self.heights_text.configure(state="normal")
        self.heights_text.delete("1.0", "end")

        self.heights_text.insert("end", f"{'Room':<25} {'Height (m)':>10}  {'Source':<12}\n")
        self.heights_text.insert("end", "-" * 50 + "\n")

        for room in self.detected_rooms:
            name = room["name"]
            height = self.per_room_heights.get(name, self.settings["global_room_height"])
            source = "Override" if name in self.per_room_heights else "Global"
            self.heights_text.insert("end", f"{name:<25} {height:>10.2f}  {source:<12}\n")

        self.heights_text.configure(state="disabled")

    def set_room_height(self, room_name: str, height: float) -> None:
        """Set height override for a specific room."""
        self.per_room_heights[room_name] = height
        self._rebuild_heights_table()

    def clear_room_override(self, room_name: str) -> None:
        """Clear height override for a specific room."""
        if room_name in self.per_room_heights:
            del self.per_room_heights[room_name]
        self._rebuild_heights_table()

    def _set_all_global(self) -> None:
        global_height = self.settings["global_room_height"]
        for room in self.detected_rooms:
            self.per_room_heights[room["name"]] = global_height
        self._rebuild_heights_table()

    def _clear_overrides(self) -> None:
        self.per_room_heights.clear()
        self._rebuild_heights_table()

    def get_settings(self) -> dict:
        """Get all current settings."""
        return {
            **self.settings,
            "per_room_heights": self.per_room_heights.copy(),
        }

    def _toggle_collapse(self) -> None:
        self.collapsed = not self.collapsed
        if self.collapsed:
            self.content.grid_remove()
            self.toggle_btn.configure(text=Icons.CHEVRON_DOWN)
        else:
            self.content.grid()
            self.toggle_btn.configure(text=Icons.CHEVRON_UP)