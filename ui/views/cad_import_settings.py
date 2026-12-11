"""CAD Import Settings Panel — Expert mode panel for import configuration."""

from __future__ import annotations

import customtkinter as ctk
import tkinter as tk
from typing import Callable, Optional, List

from ..theme import get_theme_engine
from ..components import (
    PrimaryButton, SecondaryButton, GhostButton, TokenCard,
    TokenEntry, TokenComboBox, TokenCheckBox,
)
from dialux_ifc_bridge.cad_layer_profile import load_layer_profile, CADLayerProfile, get_layer_profile_loader
from ..utils.icons import Icons


class CADImportSettingsPanel(ctk.CTkFrame):
    """Import Settings panel for Expert mode CAD track."""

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
            "layer_profile": "default",
            "units": "metres",
            "override_units": False,
            "min_room_area": 0.5,
            "geometry_grid_m": 0.001,
            "min_room_width_m": 0.5,
            "gap_close_tolerance": 0.05,  # 50mm
            "wall_pair_tolerance": 0.3,   # 300mm
            "use_hatch_boundaries": False,
            "extract_room_labels": False,
            "converter_path": "",
        }

        self._layer_profile_loader = get_layer_profile_loader()
        self._current_profile: Optional[CADLayerProfile] = None

        self._build_ui()
        self._load_current_profile()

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
            text=f"{Icons.SETTINGS}  Import Settings",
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

        self._build_layer_profile_section()
        self._build_units_section()
        self._build_detection_tolerances()
        self._build_advanced_options()
        self._build_converter_section()

    def _build_layer_profile_section(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        card = TokenCard(self.content, elevated=True, padded=True)
        card.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(
            card,
            text=f"{Icons.FILTER}  Layer Profile",
            font=("Inter", 12, "bold"),
            text_color=colors.text.value,
        ).pack(anchor="w", pady=(0, 12))

        # Profile selector
        profile_frame = ctk.CTkFrame(card, fg_color="transparent")
        profile_frame.pack(fill="x", pady=(0, 8))

        ctk.CTkLabel(profile_frame, text="Profile:", font=("Inter", 11), width=100, anchor="w").pack(side="left")

        self.profile_var = tk.StringVar(value="default")
        self.profile_combo = ctk.CTkComboBox(
            profile_frame,
            variable=self.profile_var,
            values=["default"],  # Will be updated after loading
            width=200,
            command=self._on_profile_change,
        )
        self.profile_combo.pack(side="left", padx=(8, 8))

        SecondaryButton(
            profile_frame,
            text=f"{Icons.EDIT}  Edit Profile",
            command=self._edit_profile,
            width=130,
        ).pack(side="left", padx=(8, 0))

        SecondaryButton(
            profile_frame,
            text=f"{Icons.ADD}  New Profile",
            command=self._new_profile,
            width=130,
        ).pack(side="left", padx=(8, 0))

        # Profile summary
        self.profile_summary = ctk.CTkLabel(
            card,
            text="Default profile: architectural walls, doors, windows, labels, hatches",
            font=("Inter", 10),
            text_color=colors.textMuted.value,
            wraplength=400,
            justify="left",
        )
        self.profile_summary.pack(anchor="w", pady=(8, 0))

    def _build_units_section(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        card = TokenCard(self.content, elevated=True, padded=True)
        card.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(
            card,
            text=f"{Icons.INFO}  Units & Scale",
            font=("Inter", 12, "bold"),
            text_color=colors.text.value,
        ).pack(anchor="w", pady=(0, 12))

        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.pack(fill="x")
        grid.grid_columnconfigure(1, weight=1)
        grid.grid_columnconfigure(3, weight=1)

        ctk.CTkLabel(grid, text="Drawing Units:", font=("Inter", 11), anchor="w").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)
        self.units_var = tk.StringVar(value="metres")
        self.units_combo = ctk.CTkComboBox(
            grid,
            values=["metres", "millimetres", "centimetres", "feet", "inches"],
            variable=self.units_var,
            width=160,
            command=lambda v: self._on_setting("units", v),
        )
        self.units_combo.grid(row=0, column=1, sticky="w", pady=4)

        self.override_var = tk.BooleanVar(value=False)
        self.override_check = ctk.CTkCheckBox(
            card,
            text="Override DXF header $INSUNITS",
            variable=self.override_var,
            font=("Inter", 11),
            command=lambda: self._on_setting("override_units", self.override_var.get()),
        )
        self.override_check.pack(anchor="w", pady=(8, 0))

    def _build_detection_tolerances(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        card = TokenCard(self.content, elevated=True, padded=True)
        card.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(
            card,
            text=f"{Icons.SETTINGS}  Detection Tolerances",
            font=("Inter", 12, "bold"),
            text_color=colors.text.value,
        ).pack(anchor="w", pady=(0, 12))

        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.pack(fill="x")
        grid.grid_columnconfigure(1, weight=1)
        grid.grid_columnconfigure(3, weight=1)

        # Row 0
        ctk.CTkLabel(grid, text="Min Room Area (m²):", font=("Inter", 11), anchor="w").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)
        self.min_area_var = tk.StringVar(value="0.5")
        TokenEntry(grid, textvariable=self._make_cb("min_room_area"), width=100).grid(row=0, column=1, sticky="w", pady=4)

        ctk.CTkLabel(grid, text="Geometry Grid (m):", font=("Inter", 11), anchor="w").grid(row=0, column=2, sticky="w", padx=(24, 8), pady=4)
        self.grid_var = tk.StringVar(value="0.001")
        TokenEntry(grid, textvariable=self._make_cb("geometry_grid_m"), width=100).grid(row=0, column=3, sticky="w", pady=4)

        # Row 1
        ctk.CTkLabel(grid, text="Min Room Width (m):", font=("Inter", 11), anchor="w").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=4)
        self.min_width_var = tk.StringVar(value="0.5")
        TokenEntry(grid, textvariable=self._make_cb("min_room_width_m"), width=100).grid(row=1, column=1, sticky="w", pady=4)

        ctk.CTkLabel(grid, text="Gap Close Tolerance (m):", font=("Inter", 11), anchor="w").grid(row=1, column=2, sticky="w", padx=(24, 8), pady=4)
        self.gap_tol_var = tk.StringVar(value="0.05")
        TokenEntry(grid, textvariable=self._make_cb("gap_close_tolerance"), width=100).grid(row=1, column=3, sticky="w", pady=4)

        # Row 2
        ctk.CTkLabel(grid, text="Wall Pair Tolerance (m):", font=("Inter", 11), anchor="w").grid(row=2, column=0, sticky="w", padx=(0, 8), pady=4)
        self.wall_pair_var = tk.StringVar(value="0.3")
        TokenEntry(grid, textvariable=self._make_cb("wall_pair_tolerance"), width=100).grid(row=2, column=1, sticky="w", pady=4)

    def _build_advanced_options(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        card = TokenCard(self.content, elevated=True, padded=True)
        card.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(
            card,
            text=f"{Icons.SETTINGS}  Advanced Options",
            font=("Inter", 12, "bold"),
            text_color=colors.text.value,
        ).pack(anchor="w", pady=(0, 12))

        self.hatch_var = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            card,
            text="Use hatch boundaries as room boundaries",
            variable=self.hatch_var,
            font=("Inter", 11),
            command=lambda: self._on_setting("use_hatch_boundaries", self.hatch_var.get()),
        ).pack(anchor="w", pady=4)

        self.labels_var = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            card,
            text="Extract room labels from text/block attributes",
            variable=self.labels_var,
            font=("Inter", 11),
            command=lambda: self._on_setting("extract_room_labels", self.labels_var.get()),
        ).pack(anchor="w", pady=4)

        self.gap_close_var = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            card,
            text="Close small gaps between wall endpoints (endpoint snapping)",
            variable=self.gap_close_var,
            font=("Inter", 11),
            command=lambda: self._on_setting("gap_close_enabled", self.gap_close_var.get()),
        ).pack(anchor="w", pady=4)

        self.wall_pair_var = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            card,
            text="Pair parallel wall lines into thick polygons",
            variable=self.wall_pair_var,
            font=("Inter", 11),
            command=lambda: self._on_setting("wall_pair_enabled", self.wall_pair_var.get()),
        ).pack(anchor="w", pady=4)

    def _build_converter_section(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        card = TokenCard(self.content, elevated=True, padded=True)
        card.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(
            card,
            text=f"{Icons.SETTINGS}  DWG Converter",
            font=("Inter", 12, "bold"),
            text_color=colors.text.value,
        ).pack(anchor="w", pady=(0, 12))

        # Converter status
        self.converter_status_lbl = ctk.CTkLabel(
            card,
            text="Checking for DWG converter...",
            font=("Inter", 11),
            text_color=colors.textMuted.value,
        )
        self.converter_status_lbl.pack(anchor="w", pady=(0, 8))

        # Converter path
        path_frame = ctk.CTkFrame(card, fg_color="transparent")
        path_frame.pack(fill="x", pady=(0, 8))

        ctk.CTkLabel(path_frame, text="Converter Path:", font=("Inter", 11), width=100, anchor="w").pack(side="left")

        self.converter_path_var = tk.StringVar(value="")
        self.converter_entry = TokenEntry(path_frame, textvariable=self.converter_path_var, width=300)
        self.converter_entry.pack(side="left", padx=(8, 8), fill="x", expand=True)

        SecondaryButton(
            path_frame,
            text=f"{Icons.FOLDER}  Browse",
            command=self._browse_converter,
            width=100,
        ).pack(side="left", padx=(0, 8))

        SecondaryButton(
            path_frame,
            text=f"{Icons.REFRESH}  Auto-Detect",
            command=self._auto_detect_converter,
            width=120,
        ).pack(side="left")

        # Help text
        ctk.CTkLabel(
            card,
            text="Supported: AutoCAD Core Console (accoreconsole.exe), ODA File Converter",
            font=("Inter", 10),
            text_color=colors.textMuted.value,
            wraplength=400,
        ).pack(anchor="w", pady=(8, 0))

    def _load_current_profile(self) -> None:
        """Load the current layer profile and update UI."""
        try:
            self._current_profile = load_layer_profile(self.profile_var.get())
            self._update_profile_summary()
            self._update_profile_combo()
        except Exception as e:
            from ..utils import logger
            logger.warning(f"Could not load layer profile: {e}")

    def _update_profile_summary(self) -> None:
        if self._current_profile:
            p = self._current_profile
            summary = (
                f"Profile '{self.profile_var.get()}': "
                f"{len(p.wall_layers.patterns)} wall patterns, "
                f"{len(p.door_layers.patterns)} door patterns, "
                f"{len(p.window_layers.patterns)} window patterns, "
                f"{len(p.label_layers.patterns)} label patterns"
            )
            self.profile_summary.configure(text=summary)

    def _update_profile_combo(self) -> None:
        loader = get_layer_profile_loader()
        profiles = loader.list_profiles()
        self.profile_combo.configure(values=profiles)
        if self.profile_var.get() not in profiles and profiles:
            self.profile_var.set(profiles[0])

    def _on_profile_change(self, value: str) -> None:
        self.profile_var.set(value)
        self._load_current_profile()
        self._on_setting("layer_profile", value)

    def _edit_profile(self) -> None:
        # TODO: Open profile editor dialog
        from ..components.toast import get_toast_manager
        get_toast_manager().info("Profile Editor", "Profile editor not yet implemented")

    def _new_profile(self) -> None:
        # TODO: Create new profile dialog
        from ..components.toast import get_toast_manager
        get_toast_manager().info("New Profile", "New profile creation not yet implemented")

    def _browse_converter(self) -> None:
        filepath = tk.filedialog.askopenfilename(
            title="Select DWG Converter",
            filetypes=[("Executable", "*.exe"), ("All Files", "*.*")],
        )
        if filepath:
            self.converter_path_var.set(filepath)
            self._on_setting("converter_path", filepath)

    def _auto_detect_converter(self) -> None:
        import shutil
        import os

        common_paths = [
            r"C:\Program Files\Autodesk\AutoCAD 2024\accoreconsole.exe",
            r"C:\Program Files\Autodesk\AutoCAD 2023\accoreconsole.exe",
            r"C:\Program Files (x86)\Autodesk\AutoCAD 2024\accoreconsole.exe",
            r"C:\Program Files (x86)\Autodesk\AutoCAD 2023\accoreconsole.exe",
        ]

        found = None
        for path in common_paths:
            if os.path.exists(path):
                found = path
                break
            found = shutil.which("accoreconsole.exe")
            if found:
                break

        if found:
            self.converter_path_var.set(found)
            self._on_setting("converter_path", found)
            from ..components.toast import get_toast_manager
            get_toast_manager().success("Converter Found", f"Auto-detected: {found}")
        else:
            from ..components.toast import get_toast_manager
            get_toast_manager().warning("Not Found", "No DWG converter found. Install AutoCAD or use DXF.")

    def _make_cb(self, key: str) -> Callable[[str], None]:
        def callback(value: str) -> None:
            try:
                self.settings[key] = float(value)
            except ValueError:
                self.settings[key] = value
            if self.on_settings_change:
                self.on_settings_change(self.settings)
        return callback

    def _on_setting(self, key: str, value: any) -> None:
        try:
            self.settings[key] = float(value)
        except (ValueError, TypeError):
            self.settings[key] = value
        if self.on_settings_change:
            self.on_settings_change(self.settings)

    def _toggle_collapse(self) -> None:
        self.collapsed = not self.collapsed
        if self.collapsed:
            self.content.grid_remove()
            self.toggle_btn.configure(text=Icons.CHEVRON_DOWN)
        else:
            self.content.grid()
            self.toggle_btn.configure(text=Icons.CHEVRON_UP)

    def get_settings(self) -> dict:
        return self.settings.copy()

    def set_converter_status(self, available: bool, path: str = "") -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        if available:
            self.converter_status_lbl.configure(
                text=f"{Icons.SUCCESS}  Converter found: {os.path.basename(path)}",
                text_color=colors.semantic.pass_.value,
            )
            if path:
                self.converter_path_var.set(path)
        else:
            self.converter_status_lbl.configure(
                text=f"{Icons.WARNING}  No DWG converter found. Install AutoCAD or use DXF.",
                text_color=colors.semantic.warn.value,
            )