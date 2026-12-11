"""Token-styled progress components — Velvet theme."""

from __future__ import annotations

import customtkinter as ctk
from typing import Literal, Optional

from ..theme import get_theme_engine


class StagedProgressBar(ctk.CTkFrame):
    """Multi-stage progress bar with stage labels and smooth transitions."""

    def __init__(
        self,
        master: any,
        stages: list[str] = None,
        current_stage: str = "",
        **kwargs: any,
    ) -> None:
        theme = get_theme_engine()
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        self._stages = stages or ["ifc", "sim", "native", "lighting", "results"]
        self._current_idx = 0

        super().__init__(master, fg_color="transparent")

        self._build_ui()

        if current_stage:
            self.set_stage(current_stage)

    def _build_ui(self) -> None:
        theme = get_theme_engine()

        # Stage indicators
        self._stage_frame = ctk.CTkFrame(self, fg_color="transparent")
        self._stage_frame.pack(fill="x")

        self._stage_labels = {}
        for i, stage in enumerate(self._stages):
            stage_frame = ctk.CTkFrame(self._stage_frame, fg_color="transparent")
            stage_frame.pack(side="left", expand=True, fill="x", padx=2)

            # Stage indicator dot
            dot = ctk.CTkFrame(
                stage_frame,
                width=10,
                height=10,
                corner_radius=5,
                fg_color=theme.get_color("textMuted"),
            )
            dot.pack(side="left", padx=(0, 6))

            # Stage label
            label = ctk.CTkLabel(
                stage_frame,
                text=stage.upper(),
                font=("Inter", 10, "normal"),
                text_color=theme.get_color("textMuted"),
            )
            label.pack(side="left")

            # Connector line (except last)
            if stage_frame != self._stages[-1]:
                connector = ctk.CTkFrame(
                    self._stage_frame,
                    height=2,
                    fg_color=theme.get_color("border"),
                )
                connector.pack(side="left", expand=True, fill="x", padx=4)

            self._stage_labels[stage] = {"dot": dot, "label": label}

        # Progress bar
        self._progress_bar = ctk.CTkProgressBar(
            self,
            height=4,
            corner_radius=2,
            fg_color=theme.get_color("border"),
            progress_color=theme.get_color("accent"),
        )
        self._progress_bar.pack(fill="x", pady=(12, 0))
        self._progress_bar.set(0)

    def set_stage(self, stage: str) -> None:
        """Set the current active stage."""
        theme = get_theme_engine()
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        if stage not in self._stages:
            return

        self._current_idx = self._stages.index(stage)
        progress = (self._current_idx + 1) / len(self._stages)
        self._progress_bar.set(progress)

        # Update visual state
        for i, stage in enumerate(self._stages):
            widgets = self._stage_labels[stage]
            if i < self._current_idx:
                # Completed
                widgets["dot"].configure(fg_color=theme.get_color("success"))
                widgets["label"].configure(text_color=theme.get_color("success"))
            elif i == self._current_idx:
                # Current
                widgets["dot"].configure(fg_color=theme.get_color("accent"))
                widgets["label"].configure(text_color=theme.get_color("accent"), font=("Inter", 10, "bold"))
            else:
                # Pending
                widgets["dot"].configure(fg_color=theme.get_color("textMuted"))
                widgets["label"].configure(text_color=theme.get_color("textMuted"))

    def set_progress(self, progress: float) -> None:
        """Set overall progress (0.0 to 1.0)."""
        self._progress_bar.set(max(0, min(1, progress)))

    def complete(self) -> None:
        """Mark all stages as complete."""
        self._progress_bar.set(1)
        for stage in self._stages:
            widgets = self._stage_labels[stage]
            widgets["dot"].configure(fg_color=theme.get_color("success"))
            widgets["label"].configure(text_color=theme.get_color("success"))