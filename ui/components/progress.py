"""Token-styled progress components."""

from __future__ import annotations

import customtkinter as ctk
from typing import Optional, Callable

from ..theme import get_theme_engine


class TokenProgressBar(ctk.CTkProgressBar):
    """Themed progress bar with token colors."""

    def __init__(
        self,
        master: any,
        mode: str = "determinate",
        **kwargs: any,
    ) -> None:
        self._theme = get_theme_engine()
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        super().__init__(
            master,
            fg_color=colors.bg.value,
            progress_color=colors.accent.value,
            border_color=colors.border.value,
            border_width=0,
            corner_radius=9999,
            mode=mode,
            **kwargs,
        )

        self.set(0)


class StagedProgressBar(ctk.CTkFrame):
    """Multi-stage progress bar showing pipeline steps."""

    STAGES = [
        ("ifc", "IFC"),
        ("sim", "SIM"),
        ("native", "NATIVE"),
        ("lighting", "LIGHTING"),
        ("results", "RESULTS"),
    ]

    def __init__(
        self,
        master: any,
        current_stage: str = "ifc",
        **kwargs: any,
    ) -> None:
        self._theme = get_theme_engine()
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        super().__init__(
            master,
            fg_color="transparent",
            **kwargs,
        )

        self.current_stage = current_stage
        self._stage_widgets = []
        self._build_ui()

    def _build_ui(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        stage_frame = ctk.CTkFrame(self, fg_color="transparent")
        stage_frame.pack(fill="x", pady=4)

        for i, (stage_id, label) in enumerate(self.STAGES):
            is_current = stage_id == self.current_stage
            is_completed = self._stage_index(stage_id) < self._stage_index(self.current_stage)

            # Stage indicator
            indicator = ctk.CTkLabel(
                stage_frame,
                text="●",
                font=("Inter", 12),
                text_color=colors.accent.value if is_current or is_completed else colors.border.value,
            )
            indicator.pack(side="left")

            # Label
            lbl = ctk.CTkLabel(
                stage_frame,
                text=label,
                font=("Inter", 9, "bold" if is_current else "normal"),
                text_color=colors.text.value if is_current or is_completed else colors.textMuted.value,
            )
            lbl.pack(side="left", padx=(2, 12))

            # Connector line
            if i < len(self.STAGES) - 1:
                line = ctk.CTkFrame(
                    stage_frame,
                    fg_color=colors.accent.value if is_completed else colors.border.value,
                    height=2,
                    width=30,
                )
                line.pack(side="left", pady=(5, 0))

            self._stage_widgets.append((indicator, lbl))

    def _stage_index(self, stage_id: str) -> int:
        for i, (sid, _) in enumerate(self.STAGES):
            if sid == stage_id:
                return i
        return 0

    def set_stage(self, stage_id: str) -> None:
        self.current_stage = stage_id
        self._rebuild()

    def _rebuild(self) -> None:
        for widget in self.winfo_children():
            widget.destroy()
        self._build_ui()


class RingProgress(ctk.CTkFrame):
    """Circular progress indicator (spinner or determinate ring)."""

    def __init__(
        self,
        master: any,
        size: int = 48,
        determinate: bool = False,
        **kwargs: any,
    ) -> None:
        self._theme = get_theme_engine()
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        super().__init__(
            master,
            fg_color="transparent",
            width=size,
            height=size,
            **kwargs,
        )

        self.size = size
        self.determinate = determinate
        self._value = 0.0
        self._animation_id: Optional[int] = None

        self._canvas = ctk.CTkCanvas(
            self,
            width=size,
            height=size,
            highlightthickness=0,
            bg=colors.bg.value,
        )
        self._canvas.pack()

        if not determinate:
            self._start_spin()

    def _start_spin(self) -> None:
        self._angle = 0
        self._animate()

    def _animate(self) -> None:
        self._angle = (self._angle + 15) % 360
        self._draw_ring()
        self._animation_id = self.after(50, self._animate)

    def _draw_ring(self) -> None:
        self._canvas.delete("all")
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        padding = 4
        radius = (self.size - padding * 2) // 2
        center = self.size // 2

        # Background ring
        self._canvas.create_oval(
            padding, padding,
            self.size - padding, self.size - padding,
            outline=colors.border.value,
            width=3,
        )

        if self.determinate:
            # Determinate arc
            extent = int(self._value * 360)
            self._canvas.create_arc(
                padding, padding,
                self.size - padding, self.size - padding,
                start=90,
                extent=-extent,
                outline=colors.accent.value,
                width=3,
                style="arc",
            )
        else:
            # Spinner arc
            self._canvas.create_arc(
                padding, padding,
                self.size - padding, self.size - padding,
                start=self._angle,
                extent=120,
                outline=colors.accent.value,
                width=3,
                style="arc",
            )

    def set_value(self, value: float) -> None:
        """Set progress value (0.0 to 1.0) for determinate mode."""
        self._value = max(0.0, min(1.0, value))
        if self.determinate:
            self._draw_ring()

    def stop(self) -> None:
        if self._animation_id:
            self.after_cancel(self._animation_id)
            self._animation_id = None

    def destroy(self) -> None:
        self.stop()
        super().destroy()