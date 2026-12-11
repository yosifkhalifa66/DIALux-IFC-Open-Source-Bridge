"""Main application shell — clean, minimal Direction A (Blueprint & Darkroom) design."""

from __future__ import annotations

import customtkinter as ctk
import threading
import tkinter as tk
from pathlib import Path
from typing import Optional

from ui.theme import get_theme_engine
from ui.components import (
    PrimaryButton,
    SecondaryButton,
    GhostButton,
    TokenCard,
    TokenPanel,
    TokenTreeView,
    TokenTable,
    StagedProgressBar,
    TokenEntry,
    TokenComboBox,
    TokenCheckBox,
    StatusBadge,
    StageBadge,
    TokenDropdown,
    initialize_toasts,
    get_toast_manager,
)
from ui.services.environment_service import check_environment
from ui.utils.platform import is_windows
from ui.utils.logger import get_logger
from ui.utils.icons import Icons, get_stage_icon, get_status_icon
from dialux_ifc_bridge.adapters import get_adapter
from dialux_ifc_bridge.native_exporter_v2 import DialuxNativeProjectExporterV2


logger = get_logger(__name__)


class MainShell(ctk.CTk):
    """Main application window — minimal, professional, Direction A."""

    def __init__(self) -> None:
        super().__init__()

        # Window setup
        self.title("DIALux IFC Bridge")
        self.geometry("1280x800")
        self.minsize(1024, 700)

        # Theme
        self._theme = get_theme_engine()
        self._theme.mode = "dark"

        # Initialize toasts
        initialize_toasts(self)

        # State
        self._sidebar_collapsed = False
        self._props_collapsed = False
        self._selected_file: Optional[Path] = None
        self._dialux_install: Optional[Path] = None
        self._host_path: Optional[Path] = None

        # Build UI
        self._build_layout()
        self._apply_theme()

        # Enable drag-and-drop for the main window
        self._setup_drag_drop()

        # Center window
        self.update_idletasks()
        x = (self.winfo_screenwidth() // 2) - (1280 // 2)
        y = (self.winfo_screenheight() // 2) - (800 // 2)
        self.geometry(f"+{x}+{y}")

    def _build_layout(self) -> None:
        """Build the main three-panel layout."""
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        # Grid: [sidebar] [workspace] [properties]
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(1, weight=1)

        # Top bar
        self.top_bar = ctk.CTkFrame(
            self,
            fg_color=colors.bgElev.value,
            height=44,
            corner_radius=0,
        )
        self.top_bar.grid(row=0, column=0, columnspan=3, sticky="ew")
        self.top_bar.grid_propagate(False)
        self._build_top_bar()

        # Sidebar (Project Tree)
        self.sidebar = ctk.CTkFrame(
            self,
            fg_color=colors.bgElev.value,
            border_color=colors.border.value,
            border_width=1,
            corner_radius=0,
            width=280,
        )
        self.sidebar.grid(row=1, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)
        self.sidebar.grid_rowconfigure(1, weight=1)
        self._build_sidebar()

        # Workspace (Center)
        self.workspace = ctk.CTkFrame(
            self,
            fg_color=colors.bg.value,
            corner_radius=0,
        )
        self.workspace.grid(row=1, column=1, sticky="nsew")
        self.workspace.grid_rowconfigure(1, weight=1)
        self.workspace.grid_columnconfigure(0, weight=1)
        self._build_workspace()

        # Properties (Right)
        self.properties = ctk.CTkFrame(
            self,
            fg_color=colors.bgElev.value,
            border_color=colors.border.value,
            border_width=1,
            corner_radius=0,
            width=260,
        )
        self.properties.grid(row=1, column=2, sticky="nsew")
        self.properties.grid_propagate(False)
        self.properties.grid_rowconfigure(1, weight=1)
        self._build_properties()

        # Status bar
        self.status_bar = ctk.CTkFrame(
            self,
            fg_color=colors.bgElev.value,
            height=32,
            corner_radius=0,
        )
        self.status_bar.grid(row=2, column=0, columnspan=3, sticky="ew")
        self.status_bar.grid_propagate(False)
        self._build_status_bar()

    def _build_top_bar(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        # Left: Logo + App name
        left = ctk.CTkFrame(self.top_bar, fg_color="transparent")
        left.pack(side="left", fill="y", padx=16)

        # Logo mark
        logo = ctk.CTkLabel(
            left,
            text="▲",
            font=("Inter", 20, "bold"),
            text_color=colors.accent.value,
        )
        logo.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(
            left,
            text="DIALux IFC Bridge",
            font=("Inter", 14, "bold"),
            text_color=colors.text.value,
        ).pack(side="left")

        # Center: Pipeline stages
        center = ctk.CTkFrame(self.top_bar, fg_color="transparent")
        center.pack(side="left", fill="y", expand=True, padx=20)

        self.stage_badges = {}
        stages = [
            ("ifc", f"{Icons.IFC} IFC"),
            ("sim", f"{Icons.SIM} SIM"),
            ("native", f"{Icons.NATIVE} NATIVE"),
            ("lighting", f"{Icons.LIGHTING} LIGHT"),
            ("results", f"{Icons.RESULTS} RESULTS"),
        ]

        for stage_id, label in stages:
            badge = StageBadge(center, stage=stage_id)
            badge.configure(text=label)
            badge.pack(side="left", padx=4)
            self.stage_badges[stage_id] = badge

        # Right: Actions + Theme toggle
        right = ctk.CTkFrame(self.top_bar, fg_color="transparent")
        right.pack(side="right", fill="y", padx=16)

        # Run button (primary action)
        self.run_btn = PrimaryButton(
            right,
            text=f"{Icons.PLAY}  Run Calculation",
            command=self._on_run,
            width=180,
        )
        self.run_btn.pack(side="left", padx=(0, 8))

        # Theme toggle
        self.theme_btn = GhostButton(
            right,
            text="☀" if effective == "dark" else "☾",
            command=self._toggle_theme,
            width=44,
        )
        self.theme_btn.pack(side="left", padx=(0, 8))

        # Settings
        self.settings_btn = GhostButton(
            right,
            text=Icons.SETTINGS,
            command=self._open_settings,
            width=44,
        )
        self.settings_btn.pack(side="left")

    def _build_sidebar(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        # Header
        header = ctk.CTkFrame(self.sidebar, fg_color="transparent", height=44)
        header.pack(fill="x", padx=12, pady=8)

        ctk.CTkLabel(
            header,
            text="Project Tree",
            font=("Inter", 12, "bold"),
            text_color=colors.textMuted.value,
        ).pack(side="left")

        # Collapse toggle
        self.sidebar_toggle = ctk.CTkButton(
            header,
            text=Icons.CHEVRON_LEFT,
            width=28,
            height=28,
            fg_color="transparent",
            text_color=colors.textMuted.value,
            hover_color=colors.surface.value,
            corner_radius=6,
            command=self._toggle_sidebar,
        )
        self.sidebar_toggle.pack(side="right")

        # Search
        self.search_entry = TokenEntry(
            self.sidebar,
            placeholder="Filter elements...",
        )
        self.search_entry.pack(fill="x", padx=12, pady=(0, 8))
        self.search_entry.bind("<KeyRelease>", self._on_tree_filter)

        # Tree
        self.project_tree = TokenTreeView(
            self.sidebar,
            columns=[{"key": "name", "label": "Element", "width": 220}],
            data=self._get_mock_tree_data(),
            on_select=self._on_tree_select,
        )
        self.project_tree.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def _build_workspace(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        # Header with progress
        header = ctk.CTkFrame(self.workspace, fg_color="transparent", height=60)
        header.pack(fill="x", padx=24, pady=(24, 12))

        # Title
        ctk.CTkLabel(
            header,
            text="Workspace",
            font=("Inter", 18, "bold"),
            text_color=colors.text.value,
        ).pack(side="left")

        # Pipeline progress
        self.progress = StagedProgressBar(header, current_stage="ifc")
        self.progress.pack(side="right")

        # Content area (tabs or single view)
        self.content = ctk.CTkFrame(self.workspace, fg_color=colors.bgCard.value, corner_radius=12)
        self.content.pack(fill="both", expand=True, padx=24, pady=(0, 24))

        self._build_content_view()

    def _build_content_view(self) -> None:
        """Build the main content view - SIM elements table."""
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        self.content.grid_rowconfigure(0, weight=1)
        self.content.grid_columnconfigure(0, weight=1)

        # Toolbar
        toolbar = ctk.CTkFrame(self.content, fg_color="transparent", height=48)
        toolbar.grid(row=0, column=0, sticky="ew", padx=16, pady=12)
        toolbar.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            toolbar,
            text="SIM Elements",
            font=("Inter", 14, "bold"),
            text_color=colors.text.value,
        ).grid(row=0, column=0, sticky="w")

        # Filter
        filter_frame = ctk.CTkFrame(toolbar, fg_color="transparent")
        filter_frame.grid(row=0, column=1, sticky="e")

        self.carrier_filter = TokenComboBox(
            filter_frame,
            values=["All Carriers", "FloorSlab", "SuspendedCeiling", "Column", "Beam", "Wall*", "Opening*", "Luminaire*"],
            width=180,
        )
        self.carrier_filter.pack(side="left", padx=(0, 8))

        self.storey_filter = TokenComboBox(
            filter_frame,
            values=["All Storeys", "Level 00", "Level 01", "Level 02", "Roof"],
            width=150,
        )
        self.storey_filter.pack(side="left", padx=(0, 8))

        # Table
        columns = [
            {"key": "name", "label": "Name", "width": 200, "sortable": True},
            {"key": "type", "label": "Type", "width": 120, "sortable": True},
            {"key": "carrier", "label": "Carrier", "width": 120, "sortable": True},
            {"key": "storey", "label": "Storey", "width": 100, "sortable": True},
            {"key": "area", "label": "Area (m²)", "width": 100, "sortable": True, "anchor": "e"},
            {"key": "height", "label": "Height (m)", "width": 100, "sortable": True, "anchor": "e"},
            {"key": "confidence", "label": "Confidence", "width": 120, "sortable": True},
        ]

        self.sim_table = TokenTable(
            self.content,
            columns=columns,
            data=self._get_mock_table_data(),
            on_select=self._on_table_select,
        )
        self.sim_table.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 16))

    def _build_properties(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        # Header
        header = ctk.CTkFrame(self.properties, fg_color="transparent", height=44)
        header.pack(fill="x", padx=12, pady=8)

        ctk.CTkLabel(
            header,
            text="Properties",
            font=("Inter", 12, "bold"),
            text_color=colors.textMuted.value,
        ).pack(side="left")

        # Collapse toggle
        self.props_toggle = ctk.CTkButton(
            header,
            text=Icons.CHEVRON_RIGHT,
            width=28,
            height=28,
            fg_color="transparent",
            text_color=colors.textMuted.value,
            hover_color=colors.surface.value,
            corner_radius=6,
            command=self._toggle_properties,
        )
        self.props_toggle.pack(side="right")

        # Content
        self.props_content = ctk.CTkFrame(self.properties, fg_color="transparent")
        self.props_content.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        self._build_properties_content()

    def _build_properties_content(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        # No selection state
        self.empty_state = ctk.CTkFrame(self.props_content, fg_color="transparent")
        self.empty_state.pack(fill="both", expand=True)

        ctk.CTkLabel(
            self.empty_state,
            text="No selection",
            font=("Inter", 14, "bold"),
            text_color=colors.textMuted.value,
        ).pack(expand=True)

        ctk.CTkLabel(
            self.empty_state,
            text="Select an element from the workspace\nor project tree to view properties.",
            font=("Inter", 12),
            text_color=colors.textMuted.value,
            justify="center",
        ).pack(expand=True, pady=(8, 0))

    def _build_status_bar(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        # Left: Status
        self.status_label = ctk.CTkLabel(
            self.status_bar,
            text="Ready",
            font=("Inter", 11),
            text_color=colors.textMuted.value,
        )
        self.status_label.pack(side="left", padx=16)

        # Right: Environment badges
        env_frame = ctk.CTkFrame(self.status_bar, fg_color="transparent")
        env_frame.pack(side="right", padx=16)

        self._build_env_badges(env_frame)

    def _build_env_badges(self, parent: ctk.CTkFrame) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        # Mock environment checks
        env_checks = {
            "DIALux": True,
            "Python": True,
            "IfcOpenShell": True,
            "Radiance": False,
        }

        for name, available in env_checks.items():
            badge = ctk.CTkFrame(
                parent,
                fg_color=colors.semantic.success.value if available else colors.semantic.error.value,
                corner_radius=4,
            )
            badge.pack(side="left", padx=4)

            ctk.CTkLabel(
                badge,
                text=name,
                font=("Inter", 8, "bold"),
                text_color=colors.text.value,
                padx=8,
                pady=2,
            ).pack()

    # ==================== Event Handlers ====================

    def _on_run(self) -> None:
        """Run the actual DIALux calculation and open the project."""
        if not hasattr(self, '_last_export_path') or not self._last_export_path:
            get_toast_manager().error("No Project", "Please export a project first before running calculation.")
            return

        get_toast_manager().info("Calculation Started", "Running DIALux calculation...")
        self._run_actual_calculation()

    def _run_actual_calculation(self) -> None:
        """Run the actual DIALux calculation and open the project."""
        from dialux_ifc_bridge.native_exporter_v2 import DialuxNativeProjectExporterV2
        from dialux_ifc_bridge.adapters import get_adapter
        import threading

        def run_calculation():
            try:
                self.after(0, lambda: self.status_label.configure(text="Initializing calculation..."))
                
                # Get adapter
                adapter = get_adapter(
                    dialux_install=Path(self._dialux_install) if hasattr(self, '_dialux_install') else None,
                    host_path=getattr(self, '_host_path', None),
                )

                # Create exporter with the adapter
                exporter = DialuxNativeProjectExporterV2(adapter=adapter)

                # Update progress
                self.after(0, lambda: self.status_label.configure(text="Running DIALux calculation..."))

                # Run calculation
                result = exporter.calculate(
                    self._last_export_path,
                    adapter.capabilities.install_path,
                    progress_callback=lambda p, msg: self.after(0, lambda: self.status_label.configure(text=msg)),
                    cancel_event=threading.Event(),
                )

                # Open the project in DIALux
                self.after(0, lambda: self.status_label.configure(text="Opening project in DIALux..."))
                exporter.open_project(self._last_export_path)

                self.after(0, lambda: self.status_label.configure(text="Calculation complete"))
                get_toast_manager().success("Calculation Complete", "DIALux calculation finished and project opened.")

            except Exception as e:
                logger.error(f"Calculation failed: {e}")
                self.after(0, lambda: get_toast_manager().error("Calculation Failed", str(e)))
                self.after(0, lambda: self.status_label.configure(text="Calculation failed"))

        # Run in background thread
        thread = threading.Thread(target=run_calculation, daemon=True)
        thread.start()

    def _simulate_progress(self) -> None:
        stages = ["ifc", "sim", "native", "lighting", "results"]
        current_idx = 0

        def next_stage() -> None:
            nonlocal current_idx
            if current_idx < len(stages):
                stage = stages[current_idx]
                self.progress.set_stage(stage)
                self.stage_badges[stage].set_stage(stage)
                self.status_label.configure(text=f"Running: {stage.upper()}...")
                current_idx += 1
                self.after(1500, next_stage)
            else:
                self.status_label.configure(text="Calculation complete")
                get_toast_manager().success("Calculation Complete", "All stages finished successfully")

        next_stage()

    def _toggle_theme(self) -> None:
        new_mode = "light" if self._theme.mode == "dark" else "dark"
        self._theme.mode = new_mode
        self._apply_theme()
        self.theme_btn.configure(text="☀" if new_mode == "dark" else "☾")

    def _apply_theme(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        # Update key widgets
        self.configure(fg_color=colors.bg.value)

        # Top bar
        self.top_bar.configure(fg_color=colors.bgElev.value)

        # Sidebar
        self.sidebar.configure(fg_color=colors.bgElev.value, border_color=colors.border.value)

        # Workspace
        self.workspace.configure(fg_color=colors.bg.value)

        # Properties
        self.properties.configure(fg_color=colors.bgElev.value, border_color=colors.border.value)

        # Status bar
        self.status_bar.configure(fg_color=colors.bgElev.value)

        # Rebuild content view for theme update
        for widget in self.content.winfo_children():
            widget.destroy()
        self._build_content_view()

        for widget in self.props_content.winfo_children():
            widget.destroy()
        self._build_properties_content()

    def _toggle_sidebar(self) -> None:
        self._sidebar_collapsed = not self._sidebar_collapsed
        new_width = 56 if self._sidebar_collapsed else 280
        self.sidebar.configure(width=new_width)
        self.sidebar_toggle.configure(text="▶" if self._sidebar_collapsed else "◀")

        # Hide/show content
        for widget in self.sidebar.winfo_children():
            if widget != self.sidebar.winfo_children()[0]:  # Keep header
                widget.pack_forget() if self._sidebar_collapsed else widget.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def _toggle_properties(self) -> None:
        self._props_collapsed = not self._props_collapsed
        new_width = 56 if self._props_collapsed else 260
        self.properties.configure(width=new_width)
        self.props_toggle.configure(text="◀" if self._props_collapsed else "▶")

        for widget in self.properties.winfo_children():
            if widget != self.properties.winfo_children()[0]:
                widget.pack_forget() if self._props_collapsed else widget.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def _on_tree_filter(self, event: Any) -> None:
        query = self.search_entry.get().lower()
        # Filter logic would go here
        pass

    def _on_tree_select(self, selected: list[dict]) -> None:
        if selected:
            self._show_properties(selected[0])

    def _on_table_select(self, selected: list[dict]) -> None:
        if selected:
            self._show_properties(selected[0])

    def _show_properties(self, item: dict) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        # Clear
        for widget in self.props_content.winfo_children():
            widget.destroy()

        # Build properties
        ctk.CTkLabel(
            self.props_content,
            text=item.get("name", "Element"),
            font=("Inter", 14, "bold"),
            text_color=colors.text.value,
        ).pack(anchor="w", pady=(0, 16))

        # Badges row
        badge_frame = ctk.CTkFrame(self.props_content, fg_color="transparent")
        badge_frame.pack(fill="x", pady=(0, 16))

        StatusBadge(badge_frame, status=item.get("confidence", "assumed")).pack(side="left", padx=(0, 8))
        StageBadge(badge_frame, stage=item.get("stage", "sim")).pack(side="left")

        # Properties grid
        props = [
            ("Type", item.get("type", "—")),
            ("Carrier", item.get("carrier", "—")),
            ("Storey", item.get("storey", "—")),
            ("Area", f"{item.get('area', 0):.2f} m²"),
            ("Height", f"{item.get('height', 0):.2f} m"),
            ("GUID", item.get("guid", "—")),
        ]

        for label, value in props:
            row = ctk.CTkFrame(self.props_content, fg_color="transparent")
            row.pack(fill="x", pady=4)

            ctk.CTkLabel(
                row,
                text=label,
                font=("Inter", 11),
                text_color=colors.textMuted.value,
                width=80,
                anchor="w",
            ).pack(side="left")

            ctk.CTkLabel(
                row,
                text=value,
                font=("JetBrains Mono", 11) if label == "GUID" else ("Inter", 11),
                text_color=colors.text.value,
                anchor="w",
            ).pack(side="left", fill="x", expand=True)

    def _open_settings(self) -> None:
        get_toast_manager().info("Settings", "Settings dialog not implemented yet")

    # ==================== Mock Data ====================

    def _get_mock_tree_data(self) -> list[dict]:
        return [
            {
                "name": "Building",
                "type": "IfcBuilding",
                "stage": "ifc",
                "children": [
                    {
                        "name": "Level 00",
                        "type": "IfcBuildingStorey",
                        "stage": "ifc",
                        "children": [
                            {"name": "FloorSlab-001", "type": "IfcSlab", "carrier": "FloorSlab", "storey": "Level 00", "area": 120.5, "height": 0.25, "confidence": "measured", "stage": "sim", "guid": "1a2b3c4d-..."},
                            {"name": "Column-001", "type": "IfcColumn", "carrier": "Column", "storey": "Level 00", "area": 0.16, "height": 3.5, "confidence": "assumed", "stage": "sim", "guid": "2b3c4d5e-..."},
                        ],
                    },
                    {
                        "name": "Level 01",
                        "type": "IfcBuildingStorey",
                        "stage": "ifc",
                        "children": [
                            {"name": "SuspendedCeiling-001", "type": "IfcCovering", "carrier": "SuspendedCeiling", "storey": "Level 01", "area": 95.0, "height": 0.12, "confidence": "derived", "stage": "sim", "guid": "3c4d5e6f-..."},
                        ],
                    },
                ],
            },
        ]

    def _get_mock_table_data(self) -> list[dict]:
        return [
            {"name": "FloorSlab-001", "type": "IfcSlab", "carrier": "FloorSlab", "storey": "Level 00", "area": 120.5, "height": 0.25, "confidence": "measured", "stage": "sim", "guid": "1a2b3c4d-..."},
            {"name": "Column-001", "type": "IfcColumn", "carrier": "Column", "storey": "Level 00", "area": 0.16, "height": 3.5, "confidence": "assumed", "stage": "sim", "guid": "2b3c4d5e-..."},
            {"name": "SuspendedCeiling-001", "type": "IfcCovering", "carrier": "SuspendedCeiling", "storey": "Level 01", "area": 95.0, "height": 0.12, "confidence": "derived", "stage": "sim", "guid": "3c4d5e6f-..."},
            {"name": "Beam-001", "type": "IfcBeam", "carrier": "Beam", "storey": "Level 00", "area": 0.24, "height": 0.45, "confidence": "assumed", "stage": "sim", "guid": "4d5e6f7a-..."},
            {"name": "Wall-001", "type": "IfcWall", "carrier": "Wall*", "storey": "Level 00", "area": 18.5, "height": 3.5, "confidence": "measured", "stage": "sim", "guid": "5e6f7a8b-..."},
            {"name": "Luminaire-001", "type": "IfcFlowTerminal", "carrier": "Luminaire*", "storey": "Level 01", "area": 0.04, "height": 0.08, "confidence": "assumed", "stage": "lighting", "guid": "6f7a8b9c-..."},
        ]


    def _setup_drag_drop(self) -> None:
        """Setup drag-and-drop support for .evo files."""
        try:
            # Register drop target for the main window
            self.drop_target_register(ctk.DND_FILES)
            self.dnd_bind("<<Drop>>", self._on_drop)
            self.dnd_bind("<<DragEnter>>", self._on_drag_enter)
            self.dnd_bind("<<DragLeave>>", self._on_drag_leave)
        except Exception:
            # Drag-and-drop not available on this platform
            pass

    def _on_drag_enter(self, event) -> None:
        """Handle drag enter event."""
        self.configure(cursor="hand2")

    def _on_drag_leave(self, event) -> None:
        """Handle drag leave event."""
        self.configure(cursor="")

    def _on_drop(self, event) -> None:
        """Handle file drop event."""
        self.configure(cursor="")
        
        # Get dropped files
        files = self.tk.splitlist(event.data)
        
        for file_path in files:
            path = Path(file_path)
            if path.suffix.lower() == ".evo":
                # Load the .evo project for calculation
                self._last_export_path = path
                get_toast_manager().info("Project Loaded", f"Loaded {path.name}. Ready for calculation.")
                self.status_label.configure(text=f"Loaded: {path.name}")
                self.run_btn.configure(state="normal")
                break

    # Need imports
    from typing import Any