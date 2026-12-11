"""Token-styled card/panel components — Velvet theme."""

from __future__ import annotations

import customtkinter as ctk
from typing import Optional, Callable

from ..theme import get_theme_engine


class TokenCard(ctk.CTkFrame):
    """Elevated card with frosted-glass effect and subtle border."""

    def __init__(
        self,
        master: any,
        elevated: bool = True,
        padded: bool = True,
        interactive: bool = False,
        on_click: Optional[Callable] = None,
        **kwargs: any,
    ) -> None:
        theme = get_theme_engine()
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        if elevated:
            fg_color = theme.get_color("bgCard")
            border_color = theme.get_color("border")
        else:
            fg_color = "transparent"
            border_color = "transparent"

        super().__init__(
            master,
            fg_color=fg_color,
            border_color=border_color,
            border_width=1 if elevated else 0,
            corner_radius=12,
            **kwargs,
        )

        self._elevated = elevated
        self._interactive = interactive

        if padded:
            self._content = ctk.CTkFrame(self, fg_color="transparent")
            self._content.pack(fill="both", expand=True, padx=16, pady=16)
        else:
            self._content = self

        if interactive:
            self.bind("<Enter>", self._on_enter)
            self.bind("<Leave>", self._on_leave)
            if on_click:
                self.bind("<Button-1>", lambda e: on_click())
                self.configure(cursor="hand2")

    def _on_enter(self, event: any) -> None:
        if hasattr(self, "_hover_animation"):
            return
        # Subtle hover effect
        self.configure(border_color=self._theme.get_color("borderFocus"))

    def _on_leave(self, event: any) -> None:
        self.configure(border_color=self._theme.get_color("border"))


class TokenPanel(ctk.CTkFrame):
    """Flat panel for content sections — no elevation, subtle border."""

    def __init__(
        self,
        master: any,
        padded: bool = True,
        **kwargs: any,
    ) -> None:
        theme = get_theme_engine()
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        super().__init__(
            master,
            fg_color=theme.get_color("surface"),
            border_color=theme.get_color("borderSubtle"),
            border_width=1,
            corner_radius=8,
            **kwargs,
        )

        if padded:
            self._content = ctk.CTkFrame(self, fg_color="transparent")
            self._content.pack(fill="both", expand=True, padx=16, pady=16)
        else:
            self._content = self


class TokenDropZone(ctk.CTkFrame):
    """Drag-and-drop zone with visual feedback — Velvet style."""

    def __init__(
        self,
        master: any,
        accepted_types: list[str] = None,
        on_drop: callable = None,
        placeholder: str = "Drag & drop files here, or click to browse...",
        **kwargs: any,
    ) -> None:
        theme = get_theme_engine()
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        self._accepted_types = accepted_types or [".ifc", ".dwg", ".dxf", ".evo"]
        self._on_drop_callback = on_drop
        self._is_drag_over = False

        super().__init__(
            master,
            fg_color=theme.get_color("surface"),
            border_color=theme.get_color("border"),
            border_width=2,
            corner_radius=12,
        )

        # Register as drop target
        try:
            self.drop_target_register(ctk.DND_FILES)
            self.dnd_bind("<<Drop>>", self._on_drop)
            self.dnd_bind("<<DragEnter>>", self._on_drag_enter)
            self.dnd_bind("<<DragLeave>>", self._on_drag_leave)
        except Exception:
            pass  # DnD not available on this platform

        # Build UI
        self._build_ui()

    def _build_ui(self) -> None:
        theme = get_theme_engine()
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        # Icon
        self._icon_label = ctk.CTkLabel(
            self,
            text="📁",
            font=("Inter", 32, "normal"),
            text_color=theme.get_color("textMuted"),
        )
        self._icon_label.pack(pady=(24, 8))

        # Placeholder text
        self._placeholder_label = ctk.CTkLabel(
            self,
            text="Drag & drop files here, or click Browse...",
            font=("Inter", 13, "normal"),
            text_color=theme.get_color("textSecondary"),
            wraplength=300,
        )
        self._placeholder_label.pack(pady=(0, 8))

        # Supported formats note
        self._formats_label = ctk.CTkLabel(
            self,
            text="Supported: .ifc  •  .dwg  •  .dxf  •  .evo",
            font=("Inter", 11, "normal"),
            text_color=theme.get_color("textMuted"),
        )
        self._formats_label.pack(pady=(0, 16))

        # Browse button
        from .button import PrimaryButton
        self._browse_btn = PrimaryButton(
            self,
            text="Browse Files",
            command=self._browse_files,
        )
        self._browse_btn.pack(pady=(0, 16))

        # File info (hidden until file dropped)
        self._file_info_frame = ctk.CTkFrame(self, fg_color="transparent")
        self._file_info_frame.pack(fill="x", padx=16, pady=(0, 16))
        self._file_info_frame.pack_forget()

    def _on_drag_enter(self, event: any) -> None:
        self._is_drag_over = True
        self.configure(border_color=self._theme.get_color("accent"))
        self.configure(fg_color=self._theme.get_color("accentSubtle"))

    def _on_drag_leave(self, event: any) -> None:
        self._is_drag_over = False
        self.configure(border_color=self._theme.get_color("border"))
        self.configure(fg_color=self._theme.get_color("surface"))

    def _on_drop(self, event: any) -> None:
        self._is_drag_over = False
        self.configure(border_color=self._theme.get_color("border"))
        self.configure(fg_color=self._theme.get_color("surface"))

        files = self.tk.splitlist(event.data)
        for file_path in files:
            path = file_path.strip()
            if any(path.lower().endswith(ext) for ext in self._accepted_types):
                self._show_file_info(path)
                if self._on_drop_callback:
                    self._on_drop_callback(path)
                break

    def _show_file_info(self, file_path: str) -> None:
        from pathlib import Path
        from .badge import StatusBadge

        self._placeholder_label.pack_forget()
        self._formats_label.pack_forget()
        self._icon_label.pack_forget()
        self._browse_btn.pack_forget()

        self._file_info_frame.pack(fill="x", padx=16, pady=16)

        # Clear previous
        for widget in self._file_info_frame.winfo_children():
            widget.destroy()

        path = Path(file_path)

        # File icon based on extension
        ext = path.suffix.lower()
        icons = {".ifc": "📦", ".dwg": "📐", ".dxf": "📐", ".evo": "🏗️"}
        icon = icons.get(ext, "📄")

        # File info
        info_frame = ctk.CTkFrame(self._file_info_frame, fg_color="transparent")
        info_frame.pack(fill="x")

        ctk.CTkLabel(
            info_frame,
            text=icons.get(ext, "📄"),
            font=("Inter", 24, "normal"),
        ).pack(side="left", padx=(0, 12))

        details = ctk.CTkFrame(info_frame, fg_color="transparent")
        details.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            details,
            text=path.name,
            font=("Inter", 13, "bold"),
            text_color=self._theme.get_color("text"),
            anchor="w",
        ).pack(anchor="w")

        ctk.CTkLabel(
            details,
            text=f"{ext.upper()[1:]}  •  {path.stat().st_size / 1024:.1f} KB",
            font=("Inter", 11, "normal"),
            text_color=self._theme.get_color("textSecondary"),
            anchor="w",
        ).pack(anchor="w")

        # Badge
        StatusBadge(
            details,
            status="info",
            text=ext.upper()[1:],
            size="sm",
        ).pack(anchor="w", pady=(4, 0))

        # Remove button
        from .button import GhostButton
        GhostButton(
            self._file_info_frame,
            text="Remove",
            icon="✕",
            size="sm",
            command=self._clear_file,
        ).pack(side="right", padx=(12, 0))

    def _clear_file(self) -> None:
        self._file_info_frame.pack_forget()
        self._file_info_frame.destroy()
        self._file_info_frame = ctk.CTkFrame(self, fg_color="transparent")
        self._icon_label.pack(pady=(24, 8))
        self._placeholder_label.pack(pady=(0, 8))
        self._formats_label.pack(pady=(0, 16))
        self._browse_btn.pack(pady=(0, 16))

    def _browse_files(self) -> None:
        from tkinter import filedialog
        filetypes = []
        for ext in self._accepted_types:
            filetypes.append((f"{ext.upper()[1:]} files", f"*{ext}"))
        filetypes.append(("All files", "*.*"))

        file_path = filedialog.askopenfilename(filetypes=filetypes)
        if file_path:
            self._on_drop_callback(file_path) if self._on_drop_callback else self._show_file_info(file_path)