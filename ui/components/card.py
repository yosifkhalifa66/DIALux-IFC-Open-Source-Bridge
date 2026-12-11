"""Token-styled cards and panels."""

from __future__ import annotations

import customtkinter as ctk
from typing import Optional

from ..theme import get_theme_engine


class TokenCard(ctk.CTkFrame):
    """Elevated card with border and shadow."""

    def __init__(
        self,
        master: any,
        elevated: bool = True,
        padded: bool = True,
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

        self.elevated = elevated
        if padded:
            self.pack_propagate(False)
            self.grid_propagate(False)

        if elevated:
            self.bind("<Enter>", self._on_enter)
            self.bind("<Leave>", self._on_leave)

    def _on_enter(self, event: any) -> None:
        if self.elevated:
            effective = self._theme._get_effective_mode()
            colors = self._theme._tokens["colors"].modes[effective]
            self.configure(border_color=colors.accent.value)

    def _on_leave(self, event: any) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]
        self.configure(border_color=colors.border.value)


class TokenPanel(ctk.CTkFrame):
    """Panel with header, collapsible content."""

    def __init__(
        self,
        master: any,
        title: str = "",
        collapsible: bool = True,
        collapsed: bool = False,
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
        )

        self.collapsible = collapsible
        self._collapsed = collapsed
        self._content_frame: ctk.CTkFrame | None = None

        # Header
        self.header = ctk.CTkFrame(
            self,
            fg_color="transparent",
            height=40,
        )
        self.header.pack(fill="x", padx=0, pady=0)

        if title:
            self.title_label = ctk.CTkLabel(
                self.header,
                text=title,
                font=("Inter", 10, "bold"),
                text_color=colors.textMuted.value,
            )
            self.title_label.pack(side="left", padx=12, pady=8)

        if collapsible:
            self.chevron = ctk.CTkLabel(
                self.header,
                text="▼" if not collapsed else "▶",
                text_color=colors.textMuted.value,
                cursor="hand2",
            )
            self.chevron.pack(side="right", padx=12)
            self.chevron.bind("<Button-1>", self._toggle_collapse)

        # Content frame
        self._content_frame = ctk.CTkFrame(self, fg_color="transparent")
        if not collapsed:
            self._content_frame.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def _toggle_collapse(self, event: any) -> None:
        self._collapsed = not self._collapsed
        if self._collapsed:
            self._content_frame.pack_forget()
            self.chevron.configure(text="▶")
        else:
            self._content_frame.pack(fill="both", expand=True, padx=12, pady=(0, 12))
            self.chevron.configure(text="▼")

    @property
    def content(self) -> ctk.CTkFrame:
        """Get content frame for adding children."""
        if self._content_frame is None:
            self._content_frame = ctk.CTkFrame(self, fg_color="transparent")
        return self._content_frame

    @property
    def collapsed(self) -> bool:
        return self._collapsed


class DockablePanel(ctk.CTkFrame):
    """Panel that can be docked, floated, or collapsed."""

    def __init__(
        self,
        master: any,
        title: str = "",
        default_width: int = 320,
        default_height: int = 200,
        collapsible: bool = True,
        closable: bool = False,
        **kwargs: any,
    ) -> None:
        self._theme = get_theme_engine()
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        self.title = title
        self.default_width = default_width
        self.default_height = default_height
        self.collapsible = collapsible
        self.closable = closable
        self._collapsed = False
        self._floating = False
        self._float_window: ctk.CTkToplevel | None = None

        super().__init__(
            master,
            fg_color=colors.bgElev.value,
            border_color=colors.border.value,
            border_width=1,
            corner_radius=12,
        )

        self._build_ui()

    def _build_ui(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        # Header
        self.header = ctk.CTkFrame(self, fg_color="transparent", height=36)
        self.header.pack(fill="x", side="top")

        # Drag handle
        drag = ctk.CTkLabel(
            self.header,
            text="⋮⋮",
            text_color=colors.textMuted.value,
            cursor="fleur",
        )
        drag.pack(side="left", padx=8)
        drag.bind("<Button-1>", self._start_drag)
        drag.bind("<B1-Motion>", self._do_drag)
        drag.bind("<ButtonRelease-1>", self._end_drag)

        # Title
        if self.title:
            self.title_label = ctk.CTkLabel(
                self.header,
                text=self.title,
                font=("Inter", 10, "bold"),
                text_color=colors.textMuted.value,
            )
            self.title_label.pack(side="left", padx=8)

        # Controls
        controls = ctk.CTkFrame(self.header, fg_color="transparent")
        controls.pack(side="right", padx=4)

        if self.collapsible:
            self.collapse_btn = ctk.CTkButton(
                self.header,
                text="▲",
                command=self._toggle_collapse,
                width=28,
                height=28,
                fg_color="transparent",
                text_color=colors.textMuted.value,
                hover_color=colors.surface.value,
            )
            self.collapse_btn.pack(side="left", padx=2)

        if self.closable:
            close_btn = ctk.CTkButton(
                self.header,
                text="✕",
                command=self._close,
                width=28,
                height=28,
                fg_color="transparent",
                text_color=colors.textMuted.value,
                hover_color=colors.surface.value,
            )
            close_btn.pack(side="left", padx=2)

        # Content
        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.pack(fill="both", expand=True, padx=8, pady=(0, 8))

    def _start_drag(self, event: any) -> None:
        self._drag_start_x = event.x_root
        self._drag_start_y = event.y_root
        self._win_start_x = self.winfo_x()
        self._win_start_y = self.winfo_y()

    def _do_drag(self, event: any) -> None:
        dx = event.x_root - self._drag_start_x
        dy = event.y_root - self._drag_start_y
        self.place(x=self._win_start_x + dx, y=self._win_start_y + dy)

    def _end_drag(self, event: any) -> None:
        pass

    def _toggle_collapse(self) -> None:
        if self._collapsed:
            self.content.pack(fill="both", expand=True, padx=8, pady=(0, 8))
            self.collapse_btn.configure(text="▲")
            self._collapsed = False
        else:
            self.content.pack_forget()
            self.collapse_btn.configure(text="▼")
            self._collapsed = True

    def _close(self) -> None:
        self.destroy()

    def float(self) -> None:
        """Detach panel into floating window."""
        if self._floating:
            return

        self._floating = True
        self._float_window = ctk.CTkToplevel(self)
        self._float_window.title(self.title)
        self._float_window.geometry(f"{self.default_width}x{self.default_height}")
        self._float_window.transient(self.master)

        # Reparent content
        self.content.pack_forget()
        self.content.pack(in_=self._float_window, fill="both", expand=True, padx=8, pady=8)

        self._float_window.protocol("WM_DELETE_WINDOW", self._on_float_close)

    def _on_float_close(self) -> None:
        self._floating = False
        if self._float_window:
            self._float_window.destroy()
            self._float_window = None
        self.content.pack(in_=self, fill="both", expand=True, padx=8, pady=8)

    def _toggle_collapse(self) -> None:
        if self._collapsed:
            self.content.pack(fill="both", expand=True, padx=8, pady=(0, 8))
            self.collapse_btn.configure(text="▲")
            self._collapsed = False
        else:
            self.content.pack_forget()
            self.collapse_btn.configure(text="▼")
            self._collapsed = True

    def _close(self) -> None:
        self.destroy()