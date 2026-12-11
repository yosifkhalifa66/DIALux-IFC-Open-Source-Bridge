"""CAD Guided Flow — 3-step wizard for CAD track."""

from __future__ import annotations

import customtkinter as ctk
import tkinter as tk
import os
import tempfile
from pathlib import Path
from typing import Callable, Optional, List, Dict, Any

from ..theme import get_theme_engine
from ..components import (
    PrimaryButton, SecondaryButton, GhostButton, TokenCard,
    TokenEntry, TokenComboBox, StagedProgressBar, StatusBadge,
    get_toast_manager,
)
from ..utils.icons import Icons
from ..utils.platform import is_windows
from .cad_review_step import CADReviewStep
from .cad_heights_panel import CADHeightsPanel


class CADGuidedFlow(ctk.CTkToplevel):
    """3-step guided wizard for CAD track: Open → Review → Heights & Export."""

    STEP_OPEN = 0
    STEP_REVIEW = 1
    STEP_HEIGHTS = 2

    def __init__(
        self,
        master: any,
        on_complete: Callable[[dict], None],
        on_cancel: Callable[[], None],
    ) -> None:
        super().__init__(master)
        
        self._theme = get_theme_engine()
        self.on_complete = on_complete
        self.on_cancel = on_cancel
        
        self.title("CAD Guided Flow")
        self.geometry("720x580")
        self.minsize(680, 540)
        self.resizable(True, True)
        
        # State
        self.current_step = self.STEP_OPEN
        self.selected_file: Optional[str] = None
        self.detected_rooms: list[dict] = []
        self.detected_boundary: list = []
        self.drawing_info: dict = {}
        self.geometry_scale: float = 1.0
        self.converter_available = False
        self.converter_path = ""
        
        # Room height settings
        self.global_room_height = 3.0
        self.global_workplane = 0.85
        self.global_slab_thickness = 0.2
        self.global_wall_thickness = 0.25
        
        # Per-room overrides
        self.per_room_heights: dict[str, float] = {}
        
        self._build_ui()
        self._check_converter()
        self._update_step_ui()
        
        # Center on parent
        self.transient(master)
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self.on_cancel)

    def _build_ui(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        self.configure(fg_color=colors.bg.value)

        # Main layout
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # Stepper header
        self.stepper_frame = ctk.CTkFrame(self, fg_color=colors.bgElev.value, height=64, corner_radius=0)
        self.stepper_frame.grid(row=0, column=0, sticky="ew")
        self.stepper_frame.grid_propagate(False)
        self.stepper_frame.grid_columnconfigure((0, 1, 2), weight=1)

        self.step_indicators = []
        step_data = [
            ("open", Icons.FOLDER, "Open Plan"),
            ("review", Icons.SEARCH, "Review Boundaries"),
            ("heights", Icons.SETTINGS, "Heights & Export"),
        ]
        
        for i, (step_id, icon, label) in enumerate(step_data):
            indicator = self._create_step_indicator(self.stepper_frame, step_id, icon, label, i)
            indicator.grid(row=0, column=i, sticky="nsew", padx=8, pady=8)
            self.step_indicators.append(indicator)

        # Content area
        self.content_frame = ctk.CTkFrame(self, fg_color=colors.bg.value)
        self.content_frame.grid(row=1, column=0, sticky="nsew", padx=24, pady=16)
        self.content_frame.grid_rowconfigure(0, weight=1)
        self.content_frame.grid_columnconfigure(0, weight=1)

        # Step content frames
        self.step_frames = {}
        for step_id in ["open", "review", "heights"]:
            frame = ctk.CTkFrame(self.content_frame, fg_color="transparent")
            frame.grid(row=0, column=0, sticky="nsew")
            frame.grid_rowconfigure(0, weight=1)
            frame.grid_columnconfigure(0, weight=1)
            self.step_frames[step_id] = frame

        # Build each step
        self._build_open_step()
        self._build_review_step()
        self._build_heights_step()

        # Navigation bar
        self.nav_frame = ctk.CTkFrame(self, fg_color=colors.bgElev.value, height=56, corner_radius=0)
        self.nav_frame.grid(row=2, column=0, sticky="ew")
        self.nav_frame.grid_propagate(False)
        self.nav_frame.grid_columnconfigure(0, weight=1)

        self.prev_btn = GhostButton(
            self.nav_frame,
            text=f"{Icons.CHEVRON_LEFT}  Back",
            command=self._prev_step,
            width=120,
        )
        self.prev_btn.pack(side="left", padx=16, pady=8)

        self.next_btn = PrimaryButton(
            self.nav_frame,
            text=f"Next  {Icons.CHEVRON_RIGHT}",
            command=self._next_step,
            width=160,
        )
        self.next_btn.pack(side="right", padx=16, pady=8)

    def _create_step_indicator(self, parent, step_id: str, icon: str, label: str, index: int) -> ctk.CTkFrame:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(0, weight=1)

        # Circle with number/icon
        circle = ctk.CTkFrame(frame, fg_color=colors.surface.value, width=40, height=40, corner_radius=20)
        circle.pack(pady=(8, 4))
        circle.pack_propagate(False)

        if index == 0:
            circle_label = ctk.CTkLabel(circle, text=icon, font=("Inter", 16), text_color=colors.accent.value)
        else:
            circle_label = ctk.CTkLabel(circle, text=str(index + 1), font=("Inter", 14, "bold"), text_color=colors.textMuted.value)
        circle_label.pack(expand=True)

        # Label
        lbl = ctk.CTkLabel(frame, text=label, font=("Inter", 11), text_color=colors.textMuted.value)
        lbl.pack(pady=(0, 8))

        return frame

    def _build_open_step(self) -> None:
        frame = self.step_frames["open"]
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        # File selection card
        file_card = TokenCard(frame, elevated=True, padded=True)
        file_card.pack(fill="x", pady=(0, 16))

        ctk.CTkLabel(
            file_card,
            text=f"{Icons.FOLDER}  Select CAD Plan",
            font=("Inter", 14, "bold"),
            text_color=colors.text.value,
        ).pack(anchor="w", pady=(0, 8))

        # File path display
        self.file_path_var = tk.StringVar()
        self.file_entry = ctk.CTkEntry(
            file_card,
            textvariable=self.file_path_var,
            placeholder_text="Drag & drop a .dxf or .dwg file here, or click Browse...",
            font=("Inter", 11),
            height=40,
        )
        self.file_entry.pack(fill="x", pady=(0, 8))
        self.file_entry.bind("<Button-1>", self._browse_file)

        # Converter status
        self.converter_frame = ctk.CTkFrame(file_card, fg_color="transparent")
        self.converter_frame.pack(fill="x", pady=(8, 0))

        self.converter_status_lbl = ctk.CTkLabel(
            self.converter_frame,
            text=f"{Icons.INFO}  Checking DWG converter...",
            font=("Inter", 11),
            text_color=colors.textMuted.value,
        )
        self.converter_status_lbl.pack(side="left")

        # Drag & drop
        self.file_entry.drop_target_register(ctk.DND_FILES)
        self.file_entry.dnd_bind("<<Drop>>", self._on_drop)

        # Supported formats note
        ctk.CTkLabel(
            file_card,
            text="Supported: .dxf (always)  •  .dwg (requires AutoCAD Core Console)",
            font=("Inter", 10),
            text_color=colors.textMuted.value,
        ).pack(anchor="w", pady=(12, 0))

        # Settings card
        settings_card = TokenCard(frame, elevated=True, padded=True)
        settings_card.pack(fill="x")

        ctk.CTkLabel(
            settings_card,
            text=f"{Icons.SETTINGS}  Import Settings",
            font=("Inter", 14, "bold"),
            text_color=colors.text.value,
        ).pack(anchor="w", pady=(0, 12))

        # Units
        units_frame = ctk.CTkFrame(settings_card, fg_color="transparent")
        units_frame.pack(fill="x", pady=4)

        ctk.CTkLabel(units_frame, text="Drawing Units:", font=("Inter", 11), width=120, anchor="w").pack(side="left")

        self.units_var = tk.StringVar(value="metres")
        self.units_combo = TokenComboBox(
            units_frame,
            values=["metres", "millimetres", "centimetres", "feet", "inches"],
            variable=self.units_var,
            width=180,
        )
        self.units_combo.pack(side="left", padx=(8, 0))

        # Override checkbox
        self.override_var = tk.BooleanVar(value=False)
        self.override_check = ctk.CTkCheckBox(
            settings_card,
            text="Override DXF header units",
            variable=self.override_var,
            font=("Inter", 11),
        )
        self.override_check.pack(anchor="w", pady=(8, 0))

        # Min room area
        area_frame = ctk.CTkFrame(settings_card, fg_color="transparent")
        area_frame.pack(fill="x", pady=4)

        ctk.CTkLabel(area_frame, text="Min Room Area (m²):", font=("Inter", 11), width=120, anchor="w").pack(side="left")

        self.min_area_var = tk.StringVar(value="0.5")
        self.min_area_entry = TokenEntry(
            area_frame,
            textvariable=self.min_area_var,
            width=100,
            placeholder="0.5",
        )
        self.min_area_entry.pack(side="left", padx=(8, 0))

    def _build_review_step(self) -> None:
        frame = self.step_frames["review"]
        
        # Use the full CADReviewStep component
        self.review_step = CADReviewStep(
            frame,
            on_complete=self._on_review_complete,
            on_back=lambda: self._prev_step(),
        )
        self.review_step.grid(row=0, column=0, sticky="nsew")
        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(0, weight=1)

    def _build_heights_step(self) -> None:
        frame = self.step_frames["heights"]
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        frame.grid_rowconfigure(1, weight=1)
        frame.grid_columnconfigure(0, weight=1)

        # Header
        ctk.CTkLabel(
            frame,
            text=f"{Icons.SETTINGS}  Heights & Levels",
            font=("Inter", 14, "bold"),
            text_color=colors.text.value,
        ).grid(row=0, column=0, sticky="w", pady=(0, 16))

        # Global settings card
        global_card = TokenCard(frame, elevated=True, padded=True)
        global_card.grid(row=1, column=0, sticky="ew", pady=(0, 16))

        ctk.CTkLabel(
            global_card,
            text=f"{Icons.SETTINGS}  Global Settings",
            font=("Inter", 13, "bold"),
            text_color=colors.text.value,
        ).pack(anchor="w", pady=(0, 12))

        # Global settings grid
        grid = ctk.CTkFrame(global_card, fg_color="transparent")
        grid.pack(fill="x")
        grid.grid_columnconfigure(1, weight=1)
        grid.grid_columnconfigure(3, weight=1)

        # Row 0: Room height
        ctk.CTkLabel(grid, text="Room Height (m):", font=("Inter", 11), anchor="w").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)
        self.room_height_var = tk.StringVar(value="3.0")
        TokenEntry(grid, textvariable=self.room_height_var, width=100).grid(row=0, column=1, sticky="w", pady=4)

        # Row 1: Workplane
        ctk.CTkLabel(grid, text="Workplane (m):", font=("Inter", 11), anchor="w").grid(row=0, column=2, sticky="w", padx=(24, 8), pady=4)
        self.workplane_var = tk.StringVar(value="0.85")
        TokenEntry(grid, textvariable=self.workplane_var, width=100).grid(row=0, column=3, sticky="w", pady=4)

        # Row 2: Slab thickness
        ctk.CTkLabel(grid, text="Slab Thickness (m):", font=("Inter", 11), anchor="w").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=4)
        self.slab_thickness_var = tk.StringVar(value="0.2")
        TokenEntry(grid, textvariable=self.slab_thickness_var, width=100).grid(row=1, column=1, sticky="w", pady=4)

        # Row 3: Wall thickness
        ctk.CTkLabel(grid, text="Wall Thickness (m):", font=("Inter", 11), anchor="w").grid(row=1, column=2, sticky="w", padx=(24, 8), pady=4)
        self.wall_thickness_var = tk.StringVar(value="0.25")
        TokenEntry(grid, textvariable=self.wall_thickness_var, width=100).grid(row=1, column=3, sticky="w", pady=4)

        # Per-room overrides card
        per_room_card = TokenCard(frame, elevated=True, padded=True)
        per_room_card.grid(row=2, column=0, sticky="nsew", pady=(0, 16))
        per_room_card.grid_rowconfigure(1, weight=1)
        per_room_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            per_room_card,
            text=f"{Icons.EDIT}  Per-Room Height Overrides",
            font=("Inter", 13, "bold"),
            text_color=colors.text.value,
        ).grid(row=0, column=0, sticky="w", pady=(0, 8))

        # Room height table
        self.heights_tree = ctk.CTkTextbox(per_room_card, height=120, font=("JetBrains Mono", 10))
        self.heights_tree.grid(row=1, column=0, sticky="nsew")
        self.heights_tree.configure(state="disabled")

        # Bulk edit buttons
        bulk_frame = ctk.CTkFrame(per_room_card, fg_color="transparent")
        bulk_frame.grid(row=2, column=0, sticky="ew", pady=(8, 0))

        SecondaryButton(
            bulk_frame,
            text=f"{Icons.EDIT}  Set All to Global",
            command=self._set_all_heights_global,
            width=160,
        ).pack(side="left", padx=(0, 8))

        SecondaryButton(
            bulk_frame,
            text=f"{Icons.REFRESH}  Clear Overrides",
            command=self._clear_height_overrides,
            width=160,
        ).pack(side="left")

    def _check_converter(self) -> None:
        if not is_windows():
            self.converter_available = False
            self.converter_path = ""
            self._update_converter_status()
            return

        # Check common paths
        common_paths = [
            r"C:\Program Files\Autodesk\AutoCAD 2024\accoreconsole.exe",
            r"C:\Program Files\Autodesk\AutoCAD 2023\accoreconsole.exe",
            r"C:\Program Files (x86)\Autodesk\AutoCAD 2024\accoreconsole.exe",
            r"C:\Program Files (x86)\Autodesk\AutoCAD 2023\accoreconsole.exe",
        ]

        import shutil
        for path in common_paths:
            if os.path.exists(path):
                self.converter_available = True
                self.converter_path = path
                break
            found = shutil.which("accoreconsole.exe")
            if found:
                self.converter_available = True
                self.converter_path = found
                break

        self._update_converter_status()

    def _update_converter_status(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        if self.converter_available:
            self.converter_status_lbl.configure(
                text=f"{Icons.SUCCESS}  DWG converter found: {os.path.basename(self.converter_path)}",
                text_color=colors.semantic.pass_.value,
            )
        else:
            self.converter_status_lbl.configure(
                text=f"{Icons.WARNING}  No DWG converter found. Install AutoCAD or use DXF.",
                text_color=colors.semantic.warn.value,
            )

    def _browse_file(self, event=None) -> None:
        filetypes = [
            ("CAD Files", "*.dxf *.dwg"),
            ("DXF Files", "*.dxf"),
            ("DWG Files", "*.dwg"),
            ("All Files", "*.*"),
        ]
        filepath = tk.filedialog.askopenfilename(
            title="Select CAD Plan",
            filetypes=filetypes,
        )
        if filepath:
            self.selected_file = filepath
            self.file_path_var.set(filepath)
            self._update_next_state()

    def _on_drop(self, event) -> None:
        # Handle drag & drop
        files = self.tk.splitlist(event.data)
        if files:
            filepath = files[0]
            if filepath.lower().endswith(('.dxf', '.dwg')):
                self.selected_file = filepath
                self.file_path_var.set(filepath)
                self._update_next_state()

    def _update_next_state(self) -> None:
        self.next_btn.configure(state="normal" if self.selected_file else "disabled")

    def _update_step_ui(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        step_ids = ["open", "review", "heights"]
        for i, step_id in enumerate(step_ids):
            indicator = self.step_indicators[i]
            is_current = (step_id == ["open", "review", "heights"][self.current_step])
            is_completed = i < self.current_step

            # Update circle
            for widget in indicator.winfo_children():
                if isinstance(widget, ctk.CTkFrame):  # circle
                    if is_current:
                        widget.configure(fg_color=colors.accent.value)
                        for w in widget.winfo_children():
                            if isinstance(w, ctk.CTkLabel):
                                w.configure(text_color=colors.textInverse.value)
                    elif is_completed:
                        widget.configure(fg_color=colors.semantic.pass_.value)
                        for w in widget.winfo_children():
                            if isinstance(w, ctk.CTkLabel):
                                w.configure(text="✓", text_color=colors.text.value)
                    else:
                        widget.configure(fg_color=colors.surface.value)
                        for w in widget.winfo_children():
                            if isinstance(w, ctk.CTkLabel):
                                w.configure(text=str(i + 1), text_color=colors.textMuted.value)

            # Update label
            for widget in indicator.winfo_children():
                if isinstance(widget, ctk.CTkLabel) and widget.cget("font") == ("Inter", 11):
                    if is_current:
                        widget.configure(text_color=colors.accent.value)
                    elif is_completed:
                        widget.configure(text_color=colors.semantic.pass_.value)
                    else:
                        widget.configure(text_color=colors.textMuted.value)

        # Show/hide step frames
        for step_id, frame in self.step_frames.items():
            if step_id == ["open", "review", "heights"][self.current_step]:
                frame.grid()
            else:
                frame.grid_remove()

        # Update nav buttons
        self.prev_btn.configure(state="normal" if self.current_step > 0 else "disabled")
        if self.current_step == 2:  # Last step
            self.next_btn.configure(text="Export  " + Icons.SUCCESS)
        else:
            self.next_btn.configure(text=f"Next  {Icons.CHEVRON_RIGHT}")

    def _prev_step(self) -> None:
        if self.current_step > 0:
            self.current_step -= 1
            self._update_step_ui()

    def _next_step(self) -> None:
        if self.current_step == 0:
            if not self.selected_file:
                return
            self._run_detection()
        elif self.current_step == 1:
            # Save review data
            pass
        elif self.current_step == 2:
            self._on_export()
            return

        self.current_step += 1
        self._update_step_ui()

    def _run_detection(self) -> None:
        from ..dwg_importer import DwgRoomImporter
        import tempfile

        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        # Show progress
        self.next_btn.configure(state="disabled", text="Detecting...")
        self.update()

        try:
            importer = DwgRoomImporter(
                source_unit=self.units_var.get(),
                room_height_m=float(self.room_height_var.get()),
                workplane_m=float(self.workplane_var.get()),
                minimum_room_area_m2=float(self.min_area_var.get()),
                override_unit=self.units_var.get() if self.override_var.get() else None,
            )

            with tempfile.TemporaryDirectory() as tmpdir:
                result = importer.export(self.selected_file, tmpdir)

                self.detected_rooms = result.get("rooms", [])
                self.detected_boundary = result.get("building_contour", [])
                self.drawing_info = result.get("drawing_info", {})
                self.geometry_scale = result.get("drawing_scale_to_meters", 1.0)

                # Update review step
                self._populate_review()

                # Initialize per-room heights
                self.per_room_heights = {}
                for room in self.detected_rooms:
                    self.per_room_heights[room["name"]] = float(self.room_height_var.get())
                self._update_heights_table()

                get_toast_manager().success("Detection Complete", f"Found {len(self.detected_rooms)} rooms")

        except Exception as e:
            get_toast_manager().error("Detection Failed", str(e))
            self.next_btn.configure(state="normal", text=f"Next  {Icons.CHEVRON_RIGHT}")
            return

        # Populate the review step with detected rooms
        if hasattr(self, 'review_step'):
            self.review_step.set_rooms(self.detected_rooms, self.detected_boundary)

        self.current_step = 1
        self._update_step_ui()

    def _on_review_complete(self, reviewed_rooms: List[Dict]) -> None:
        """Called when review step completes with accepted rooms."""
        self.reviewed_rooms = reviewed_rooms
        # Populate heights panel with reviewed rooms
        self._update_heights_table()
        self.current_step = 2
        self._update_step_ui()

    def _update_heights_table(self) -> None:
        if not hasattr(self, 'heights_tree'):
            return
        self.heights_tree.configure(state="normal")
        self.heights_tree.delete("1.0", "end")
        
        self.heights_tree.insert("end", f"{'Room':<25} {'Height (m)':>10}  {'Source':<12}\n")
        self.heights_tree.insert("end", "-" * 50 + "\n")
        
        rooms = getattr(self, 'reviewed_rooms', self.detected_rooms)
        for room in rooms:
            name = room["name"]
            height = self.per_room_heights.get(name, float(self.room_height_var.get()))
            source = "Override" if name in self.per_room_heights else "Global"
            self.heights_tree.insert("end", f"{name:<25} {height:>10.2f}  {source:<12}\n")
        
        self.heights_tree.configure(state="disabled")

    def _set_all_heights_global(self) -> None:
        global_height = float(self.room_height_var.get())
        for room in getattr(self, 'reviewed_rooms', self.detected_rooms):
            self.per_room_heights[room["name"]] = global_height
        self._update_heights_table()
        get_toast_manager().info("Heights Updated", "All rooms set to global height")

    def _clear_height_overrides(self) -> None:
        self.per_room_heights.clear()
        self._update_heights_table()
        get_toast_manager().info("Overrides Cleared", "All rooms use global height")

    def _on_export(self) -> None:
        # Collect all settings
        reviewed_rooms = getattr(self, 'reviewed_rooms', self.detected_rooms)
        settings = {
            "file": self.selected_file,
            "units": self.units_var.get(),
            "override_unit": self.units_var.get() if self.override_var.get() else None,
            "min_area": float(self.min_area_var.get()),
            "room_height": float(self.room_height_var.get()),
            "workplane": float(self.workplane_var.get()),
            "slab_thickness": float(self.slab_thickness_var.get()),
            "wall_thickness": float(self.wall_thickness_var.get()),
            "per_room_heights": self.per_room_heights,
            "reviewed_rooms": reviewed_rooms,
        }
        self.on_complete(settings)
        self.destroy()

    def on_cancel(self) -> None:
        self.on_cancel()
        self.destroy()