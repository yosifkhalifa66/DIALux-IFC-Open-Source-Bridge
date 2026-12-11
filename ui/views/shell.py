"""Main application shell — Velvet theme redesign."""

from __future__ import annotations

import customtkinter as ctk
import threading
import tkinter as tk
from pathlib import Path
from typing import Optional

from ..theme import get_theme_engine
from ..components import (
    PrimaryButton,
    SecondaryButton,
    GhostButton,
    TokenCard,
    TokenPanel,
    TokenDropZone,
    TokenTable,
    StagedProgressBar,
    TokenEntry,
    TokenComboBox,
    StatusBadge,
    StageBadge,
    TokenTreeView,
    initialize_toasts,
    get_toast_manager,
)
from ..services.environment_service import check_environment
from ..utils.platform import is_windows
from ..utils.logger import get_logger
from ..utils.icons import Icons
from dialux_ifc_bridge.adapters import get_adapter
from dialux_ifc_bridge.native_exporter_v2 import DialuxNativeProjectExporterV2


logger = get_logger(__name__)


class MainShell(ctk.CTk):
    """Main application window — Velvet theme, clean and professional."""

    def __init__(self) -> None:
        super().__init__()

        # Window setup
        self.title("DIALux IFC Bridge")
        self.geometry("1100x750")
        self.minsize(900, 600)

        # Theme
        self._theme = get_theme_engine()
        self._theme.mode = "dark"

        # Initialize toasts
        initialize_toasts(self)

        # State
        self._selected_file: Optional[Path] = None
        self._file_type: Optional[str] = None  # "ifc", "cad", "evo"
        self._dialux_install: Optional[Path] = None
        self._host_path: Optional[Path] = None
        self._sim = None
        self._workflow_mode: Optional[str] = None  # "ifc", "cad"

        # Build UI
        self._build_layout()
        self._apply_theme()

        # Enable drag-and-drop for the main window
        self._setup_drag_drop()

        # Center window
        self.update_idletasks()
        x = (self.winfo_screenwidth() // 2) - (1100 // 2)
        y = (self.winfo_screenheight() // 2) - (750 // 2)
        self.geometry(f"+{x}+{y}")

        # Check environment
        self._refresh_environment()

    def _build_layout(self) -> None:
        """Build the main layout: header, sidebar, workspace, properties."""
        theme = self._theme
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        # Grid: [sidebar] [workspace] [properties]
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(1, weight=1)

        # Top bar
        self.top_bar = ctk.CTkFrame(
            self,
            fg_color=colors.bgElev.value,
            height=48,
            corner_radius=0,
        )
        self.top_bar.grid(row=0, column=0, columnspan=3, sticky="ew")
        self.top_bar.grid_propagate(False)
        self._build_top_bar()

        # Sidebar (Project Tree / Navigation)
        self.sidebar = ctk.CTkFrame(
            self,
            fg_color=colors.bgElev.value,
            border_color=colors.border.value,
            border_width=1,
            corner_radius=0,
            width=220,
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

        # Properties panel (Right)
        self.properties = ctk.CTkFrame(
            self,
            fg_color=colors.bgElev.value,
            border_color=colors.border.value,
            border_width=1,
            corner_radius=0,
            width=280,
        )
        self.properties.grid(row=1, column=2, sticky="nsew")
        self.properties.grid_propagate(False)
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
        theme = self._theme
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        # Left: Logo + App name
        left = ctk.CTkFrame(self.top_bar, fg_color="transparent")
        left.pack(side="left", fill="y", padx=20)

        # Logo mark
        logo = ctk.CTkLabel(
            left,
            text="▲",
            font=("Inter", 22, "bold"),
            text_color=colors.accent.value,
        )
        logo.pack(side="left", padx=(0, 10))

        ctk.CTkLabel(
            left,
            text="DIALux IFC Bridge",
            font=("Inter", 16, "bold"),
            text_color=colors.text.value,
        ).pack(side="left")

        # Center: Pipeline stages
        center = ctk.CTkFrame(self.top_bar, fg_color="transparent")
        center.pack(side="left", fill="y", expand=True, padx=20)

        self.stage_badges = {}
        stages = [
            ("ifc", f"{Icons.CUBE} IFC"),
            ("sim", f"{Icons.GIT_BRANCH} SIM"),
            ("native", f"{Icons.CUBE} NATIVE"),
            ("lighting", f"{Icons.SUN} LIGHTING"),
            ("results", f"{Icons.BAR_CHART} RESULTS"),
        ]

        for stage_id, label in stages:
            badge = StageBadge(center, stage=stage_id)
            badge.pack(side="left", padx=4)
            self.stage_badges[stage_id] = badge

        # Right: Theme toggle + Environment status
        right = ctk.CTkFrame(self.top_bar, fg_color="transparent")
        right.pack(side="right", fill="y", padx=20)

        self.theme_btn = ctk.CTkButton(
            right,
            text="☀",
            width=36,
            height=36,
            corner_radius=8,
            fg_color="transparent",
            hover_color=colors.surfaceHover.value,
            text_color=colors.textMuted.value,
            font=("Inter", 14, "normal"),
            command=self._toggle_theme,
        )
        self.theme_btn.pack(side="left", padx=(0, 8))

        # Environment badges
        self._build_env_badges(right)

    def _build_env_badges(self, parent: ctk.CTkFrame) -> None:
        theme = self._theme
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        env_frame = ctk.CTkFrame(parent, fg_color="transparent")
        env_frame.pack(side="right", padx=(16, 0))

        self._env_badges = {}
        env_checks = {
            "DIALux": "dialux",
            "Python": "python",
            "IfcOpenShell": "ifcopenshell",
        }

        for name, key in env_checks.items():
            badge = ctk.CTkFrame(
                env_frame,
                fg_color=colors.semantic.errorSubtle.value,
                corner_radius=4,
            )
            badge.pack(side="left", padx=4)

            ctk.CTkLabel(
                badge,
                text=name,
                font=("Inter", 10, "bold"),
                text_color=colors.semantic.errorText.value,
                padx=8,
                pady=2,
            ).pack()

            self._env_badges[key] = badge

    def _build_sidebar(self) -> None:
        theme = self._theme
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        # Header
        header = ctk.CTkFrame(self.sidebar, fg_color="transparent", height=44)
        header.pack(fill="x", padx=12, pady=12)
        header.pack_propagate(False)

        ctk.CTkLabel(
            header,
            text="Project",
            font=("Inter", 12, "bold"),
            text_color=colors.textMuted.value,
        ).pack(side="left")

        # Search/Filter
        self.search_entry = TokenEntry(
            self.sidebar,
            placeholder="Filter elements...",
        )
        self.search_entry.pack(fill="x", padx=12, pady=(0, 8))
        self.search_entry.bind("<KeyRelease>", self._on_tree_filter)

        # Tree view
        self.project_tree = TokenTreeView(
            self.sidebar,
            on_select=self._on_tree_select,
        )
        self.project_tree.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def _build_workspace(self) -> None:
        """Build the main content area with the import zone and processing view."""
        theme = self._theme
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        # Header with progress
        header = ctk.CTkFrame(self.workspace, fg_color="transparent", height=64)
        header.pack(fill="x", padx=24, pady=(24, 12))
        header.pack_propagate(False)

        # Title
        ctk.CTkLabel(
            header,
            text="Workspace",
            font=("Inter", 20, "bold"),
            text_color=colors.text.value,
        ).pack(side="left")

        # Pipeline progress
        self.progress = StagedProgressBar(header, current_stage="idle")
        self.progress.pack(side="right")

        # Content area
        self.content = ctk.CTkFrame(self.workspace, fg_color=colors.bgCard.value, corner_radius=16)
        self.content.pack(fill="both", expand=True, padx=24, pady=(0, 24))

        # Start with import zone
        self._show_import_zone()

    def _show_import_zone(self) -> None:
        """Show the main file import drop zone."""
        theme = self._theme
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        # Clear content
        for widget in self.content.winfo_children():
            widget.destroy()

        # Main drop zone card
        drop_card = TokenCard(self.content, elevated=True, padded=False)
        drop_card.pack(fill="both", expand=True, padx=32, pady=32)

        # Content frame
        content_frame = ctk.CTkFrame(drop_card, fg_color="transparent")
        content_frame.pack(fill="both", expand=True, padx=48, pady=48)

        # Icon
        ctk.CTkLabel(
            content_frame,
            text="📁",
            font=("Inter", 64, "normal"),
            text_color=colors.accent.value,
        ).pack(pady=(0, 16))

        # Title
        ctk.CTkLabel(
            content_frame,
            text="Import IFC or CAD File",
            font=("Inter", 24, "bold"),
            text_color=colors.text.value,
        ).pack(pady=(0, 8))

        # Subtitle
        ctk.CTkLabel(
            content_frame,
            text="Drag & drop an IFC, DWG, DXF, or EVO file here,\nor click Browse to select a file.",
            font=("Inter", 14, "normal"),
            text_color=colors.textSecondary.value,
            justify="center",
        ).pack(pady=(0, 24))

        # Drop zone
        self._drop_zone = TokenDropZone(
            content_frame,
            accepted_types=[".ifc", ".dwg", ".dxf", ".evo"],
            on_drop=self._on_file_dropped,
            placeholder="Drag & drop .ifc, .dwg, .dxf, or .evo file here",
        )
        self._drop_zone.pack(fill="x", pady=(0, 24))

        # Or divider
        divider_frame = ctk.CTkFrame(content_frame, fg_color="transparent")
        divider_frame.pack(fill="x", pady=(0, 24))

        ctk.CTkFrame(
            divider_frame,
            height=1,
            fg_color=colors.border.value,
        ).pack(side="left", fill="x", expand=True, padx=(0, 16))

        ctk.CTkLabel(
            divider_frame,
            text="or",
            font=("Inter", 12, "normal"),
            text_color=colors.textMuted.value,
        ).pack(side="left")

        ctk.CTkFrame(
            divider_frame,
            height=1,
            fg_color=colors.border.value,
        ).pack(side="left", fill="x", expand=True, padx=(16, 0))

        # Workflow choice
        choice_frame = ctk.CTkFrame(content_frame, fg_color="transparent")
        choice_frame.pack(fill="x")

        # IFC Workflow
        ifc_card = self._create_workflow_card(
            choice_frame,
            icon="📦",
            title="IFC Workflow",
            description="Import IFC building models with full semantic data.\nNative DIALux carriers, lighting, multi-storey support.",
            primary=True,
            on_click=lambda: self._start_ifc_workflow(None),
        )
        ifc_card.pack(side="left", fill="both", expand=True, padx=(0, 12))

        # CAD Workflow
        cad_card = self._create_workflow_card(
            choice_frame,
            icon="📐",
            title="CAD Workflow",
            description="Import DWG/DXF floor plans.\nGuided review: boundaries → heights → export.",
            primary=False,
            on_click=lambda: self._start_cad_workflow(),
        )
        cad_card.pack(side="left", fill="both", expand=True, padx=(12, 0))

    def _create_workflow_card(
        self,
        parent: ctk.CTkFrame,
        icon: str,
        title: str,
        description: str,
        primary: bool,
        on_click: callable,
    ) -> TokenCard:
        theme = self._theme
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        card = TokenCard(parent, elevated=True, padded=True, interactive=True, on_click=on_click)
        card.pack_propagate(False)

        # Icon
        ctk.CTkLabel(
            card,
            text=icon,
            font=("Inter", 32, "normal"),
            text_color=colors.accent.value if primary else colors.textSecondary.value,
        ).pack(anchor="w", pady=(0, 12))

        # Title
        ctk.CTkLabel(
            card,
            text=title,
            font=("Inter", 16, "bold"),
            text_color=colors.text.value,
            anchor="w",
        ).pack(anchor="w", pady=(0, 8))

        # Description
        ctk.CTkLabel(
            card,
            text=description,
            font=("Inter", 12, "normal"),
            text_color=colors.textSecondary.value,
            anchor="w",
            justify="left",
            wraplength=280,
        ).pack(anchor="w", pady=(0, 16))

        # Action button
        btn_class = PrimaryButton if primary else SecondaryButton
        btn = btn_class(
            card,
            text=f"Start {title}",
            width=200,
            command=lambda: on_click(),
        )
        btn.pack(anchor="w")

        return card

    def _show_processing_view(self, file_path: str, file_type: str) -> None:
        """Show the processing view with file info and progress."""
        theme = self._theme
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        # Clear content
        for widget in self.content.winfo_children():
            widget.destroy()

        # File info card
        info_card = TokenCard(self.content, elevated=True, padded=True)
        info_card.pack(fill="x", padx=32, pady=(32, 16))

        info_header = ctk.CTkFrame(info_card, fg_color="transparent")
        info_header.pack(fill="x", pady=(0, 12))

        # File icon
        icons = {".ifc": "📦", ".dwg": "📐", ".dxf": "📐", ".evo": "🏗️"}
        ext = Path(file_path).suffix.lower()
        ctk.CTkLabel(
            info_header,
            text=icons.get(ext, "📄"),
            font=("Inter", 32, "normal"),
            text_color=colors.accent.value,
        ).pack(side="left", padx=(0, 16))

        # File details
        details = ctk.CTkFrame(info_header, fg_color="transparent")
        details.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            details,
            text=Path(file_path).name,
            font=("Inter", 16, "bold"),
            text_color=colors.text.value,
            anchor="w",
        ).pack(anchor="w")

        ctk.CTkLabel(
            details,
            text=f"{ext.upper()[1:]}  •  {Path(file_path).stat().st_size / 1024:.1f} KB",
            font=("Inter", 12, "normal"),
            text_color=colors.textSecondary.value,
            anchor="w",
        ).pack(anchor="w")

        # Badge
        StatusBadge(
            details,
            status="info" if file_type in ("ifc", "cad") else "success",
            text=ext.upper()[1:],
            size="md",
        ).pack(side="right", padx=(16, 0))

        # Progress card
        self._progress_card = TokenCard(self.content, elevated=True, padded=True)
        self._progress_card.pack(fill="x", padx=32, pady=(0, 16))

        # Progress stages
        ctk.CTkLabel(
            self._progress_card,
            text="Processing Pipeline",
            font=("Inter", 14, "bold"),
            text_color=colors.text.value,
            anchor="w",
        ).pack(anchor="w", pady=(0, 12))

        self.progress = StagedProgressBar(
            self._progress_card,
            stages=["ifc", "sim", "native", "lighting", "results"],
            current_stage="idle",
        )
        self.progress.pack(fill="x")

        # Status
        self._status_label = ctk.CTkLabel(
            self._progress_card,
            text="Ready to process",
            font=("Inter", 12, "normal"),
            text_color=colors.textSecondary.value,
            anchor="w",
        )
        self._pack(anchor="w", pady=(12, 0))

        # Action buttons
        btn_frame = ctk.CTkFrame(self._progress_card, fg_color="transparent")
        btn_frame.pack(fill="x", pady=(16, 0))

        self._run_btn = PrimaryButton(
            btn_frame,
            text="Create DIALux evo Project",
            icon="▶",
            command=self._on_run_calculation,
            width=280,
        )
        self._run_btn.pack(side="left")
        self._run_btn.configure(state="disabled")

        GhostButton(
            btn_frame,
            text="Change File",
            icon="📁",
            command=self._show_import_zone,
        ).pack(side="left", padx=(12, 0))

    def _build_properties(self) -> None:
        theme = self._theme
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        # Header
        header = ctk.CTkFrame(self.properties, fg_color="transparent", height=44)
        header.pack(fill="x", padx=12, pady=8)
        header.pack_propagate(False)

        ctk.CTkLabel(
            header,
            text="Properties",
            font=("Inter", 12, "bold"),
            text_color=colors.textMuted.value,
        ).pack(side="left")

        # Collapse toggle
        self.props_toggle = ctk.CTkButton(
            header,
            text="◀",
            width=28,
            height=28,
            corner_radius=6,
            fg_color="transparent",
            hover_color=colors.surface.value,
            text_color=colors.textMuted.value,
            command=self._toggle_properties,
        )
        self.props_toggle.pack(side="right")

        # Content
        self.props_content = ctk.CTkFrame(self.properties, fg_color="transparent")
        self.props_content.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        self._build_properties_content()

    def _build_properties_content(self) -> None:
        theme = self._theme
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        # Empty state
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
            text="Select a file or element to view properties.",
            font=("Inter", 12, "normal"),
            text_color=colors.textMuted.value,
            justify="center",
        ).pack(expand=True, pady=(8, 0))

    def _build_status_bar(self) -> None:
        theme = self._theme
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        # Left: Status
        self.status_label = ctk.CTkLabel(
            self.status_bar,
            text="Ready",
            font=("Inter", 11, "normal"),
            text_color=colors.textMuted.value,
        )
        self.status_label.pack(side="left", padx=16)

        # Right: Version
        ctk.CTkLabel(
            self.status_bar,
            text="v3.0.0",
            font=("Inter", 10, "normal"),
            text_color=colors.textMuted.value,
        ).pack(side="right", padx=16)

    def _setup_drag_drop(self) -> None:
        """Setup drag-and-drop for the main window."""
        try:
            self.drop_target_register(ctk.DND_FILES)
            self.dnd_bind("<<Drop>>", self._on_drop)
            self.dnd_bind("<<DragEnter>>", self._on_drag_enter)
            self.dnd_bind("<<DragLeave>>", self._on_drag_leave)
        except Exception:
            pass  # DnD not available on this platform

    def _on_drag_enter(self, event) -> None:
        self.configure(cursor="hand2")

    def _on_drag_leave(self, event) -> None:
        self.configure(cursor="")

    def _on_drop(self, event) -> None:
        self.configure(cursor="")
        files = self.tk.splitlist(event.data)

        for file_path in files:
            path = Path(file_path.strip())
            suffix = path.suffix.lower()

            if suffix == ".ifc":
                self._on_file_dropped(str(path))
                break
            elif suffix == ".evo":
                self._last_export_path = path
                get_toast_manager().info("Project Loaded", f"Loaded {path.name}. Ready for calculation.")
                self.status_label.configure(text=f"Loaded: {path.name}")
                self._run_btn.configure(state="normal")
                break
            elif suffix in [".dwg", ".dxf"]:
                self._on_file_dropped(str(path))
                break

    def _on_file_dropped(self, file_path: str) -> None:
        """Handle file drop - detect type and start appropriate workflow."""
        path = Path(file_path)
        suffix = path.suffix.lower()

        if suffix == ".ifc":
            self._file_type = "ifc"
            self._workflow_mode = "ifc"
        elif suffix in [".dwg", ".dxf"]:
            self._file_type = "cad"
            self._workflow_mode = "cad"
        elif suffix == ".evo":
            self._file_type = "evo"
            self._workflow_mode = "evo"
        else:
            get_toast_manager().error("Unsupported File", f"File type {suffix} is not supported.")
            return

        self._selected_file = path
        self._show_processing_view(file_path, self._file_type)

        get_toast_manager().info("File Loaded", f"Loaded {path.name}. Ready to process.")

    def _start_ifc_workflow(self, file_path: Optional[str]) -> None:
        """Start IFC workflow - either with dropped file or browse."""
        if file_path:
            self._on_file_dropped(file_path)
        else:
            from tkinter import filedialog
            file_path = filedialog.askopenfilename(filetypes=[("IFC files", "*.ifc")])
            if file_path:
                self._on_file_dropped(file_path)

    def _start_cad_workflow(self) -> None:
        """Start CAD workflow."""
        from tkinter import filedialog
        file_path = filedialog.askopenfilename(filetypes=[("CAD files", "*.dwg *.dxf"), ("All files", "*.*")])
        if file_path:
            self._on_file_dropped(file_path)

    def _on_run_calculation(self) -> None:
        """Run the DIALux calculation and export."""
        if not hasattr(self, '_last_export_path') or not self._last_export_path:
            get_toast_manager().error("No Project", "Please import a file first before running calculation.")
            return

        get_toast_manager().info("Calculation Started", "Running DIALux calculation...")
        self._run_actual_calculation()

    def _run_actual_calculation(self) -> None:
        """Run the actual DIALux calculation in background thread."""
        from dialux_ifc_bridge.native_exporter_v2 import DialuxNativeProjectExporterV2
        from dialux_ifc_bridge.adapters import get_adapter
        import threading

        def run_calculation():
            try:
                self.after(0, lambda: self.status_label.configure(text="Initializing calculation..."))
                self.after(0, lambda: self.progress.set_stage("ifc"))

                # Get adapter
                adapter = get_adapter(
                    dialux_install=Path(self._dialux_install) if hasattr(self, '_dialux_install') else None,
                    host_path=getattr(self, '_host_path', None),
                )

                # Create exporter with the adapter
                exporter = DialuxNativeProjectExporterV2(adapter=adapter)

                # Update progress
                self.after(0, lambda: self.status_label.configure(text="Running DIALux calculation..."))
                self.after(0, lambda: self.progress.set_stage("native"))

                # Run calculation
                result = exporter.calculate(
                    self._last_export_path,
                    adapter.capabilities.install_path,
                    progress_callback=lambda p, msg: self.after(0, lambda: self.status_label.configure(text=msg)),
                    cancel_event=threading.Event(),
                )

                # Open the project in DIALux
                self.after(0, lambda: self.status_label.configure(text="Opening project in DIALux..."))
                self.after(0, lambda: self.progress.set_stage("results"))
                exporter.open_project(self._last_export_path)

                self.after(0, lambda: self.status_label.configure(text="Calculation complete"))
                get_toast_manager().success("Calculation Complete", "DIALux calculation finished and project opened.")

            except Exception as e:
                logger.error(f"Calculation failed: {e}")
                self.after(0, lambda: get_toast_manager().error("Calculation Failed", str(e)))
                self.after(0, lambda: self.status_label.configure(text="Calculation failed"))

        thread = threading.Thread(target=run_calculation, daemon=True)
        thread.start()

    def _refresh_environment(self) -> None:
        """Check and update environment status."""
        env = check_environment()

        # Update badges
        for key, badge in self._env_badges.items():
            available = getattr(env, f"{key}_available", False)
            theme = self._theme
            colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

            if available:
                badge.configure(fg_color=colors.semantic.successSubtle.value)
                for child in badge.winfo_children():
                    child.configure(text_color=colors.semantic.successText.value)
            else:
                badge.configure(fg_color=colors.semantic.errorSubtle.value)
                for child in badge.winfo_children():
                    child.configure(text_color=colors.semantic.errorText.value)

        if env.dialux_available:
            self._dialux_install = env.dialux_install_path
            self._host_path = env.host_path

    def _toggle_theme(self) -> None:
        new_mode = "light" if self._theme.mode == "dark" else "dark"
        self._theme.mode = new_mode
        self._apply_theme()
        self.theme_btn.configure(text="☀" if new_mode == "dark" else "☾")

    def _apply_theme(self) -> None:
        theme = self._theme
        theme._apply_theme()

        # Update widget colors
        effective = theme._get_effective_mode()
        colors = theme._tokens["colors"].modes[effective]

        self.configure(fg_color=colors.bg.value)

        # Refresh all frames
        for widget in self.winfo_children():
            if isinstance(widget, ctk.CTkFrame):
                widget.configure(fg_color=colors.bg.value)

    def _toggle_properties(self) -> None:
        self._props_collapsed = not self._props_collapsed
        if self._props_collapsed:
            self.properties.grid_remove()
            self.props_toggle.configure(text="▶")
        else:
            self.properties.grid()
            self.props_toggle.configure(text="◀")

    def _on_tree_filter(self, event) -> None:
        pass  # Filter logic

    def _on_tree_select(self, item) -> None:
        pass  # Selection logic


def main() -> int:
    """Main entry point for the UI application."""
    try:
        # Setup logging first
        from ..utils.logger import setup_logging
        setup_logging()

        # Initialize theme (must be before creating any CTk widgets)
        initialize_theme("dark")

        # Set default font for customtkinter (after theme init to avoid being overwritten)
        ctk.ThemeManager.theme["CTkFont"] = {"size": 13, "weight": "normal", "family": "Inter"}

        # Check environment
        env = check_environment()
        print(f"Environment: DIALux={env.dialux_available}, Python={env.python_available}")

        # Create and run main application
        app = MainShell()
        app.mainloop()

        return 0

    except Exception as e:
        print(f"Fatal error: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1