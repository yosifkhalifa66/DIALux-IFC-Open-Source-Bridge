"""Token-styled badge/status components — Velvet theme."""

from __future__ import annotations

import customtkinter as ctk
from typing import Literal, Optional

from ..theme import get_theme_engine


class StatusBadge(ctk.CTkLabel):
    """Status badge with semantic colors."""

    def __init__(
        self,
        master: any,
        status: Literal["success", "warning", "error", "info", "assumed", "derived", "measured"],
        text: str = "",
        size: Literal["sm", "md"] = "md",
        **kwargs: any,
    ) -> None:
        theme = get_theme_engine()
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        status_colors = {
            "success": ("success", "successText", "successSubtle"),
            "warning": ("warning", "warningText", "warningSubtle"),
            "error": ("error", "errorText", "errorSubtle"),
            "info": ("info", "infoText", "infoSubtle"),
            "assumed": ("assumed", "assumedText", "assumedSubtle"),
            "derived": ("derived", "derivedText", "derivedSubtle"),
            "measured": ("measured", "measuredText", "measuredSubtle"),
        }

        bg_key, text_key, bg_subtle_key = status_colors.get(status, ("info", "infoText", "infoSubtle"))

        bg_color = theme.get_color(f"semantic.{bg_subtle_key}")
        text_color = theme.get_color(f"semantic.{text_key}")

        font_size = 11 if size == "sm" else 12
        padding_x = 8 if size == "sm" else 10
        padding_y = 3 if size == "sm" else 4
        font_weight = "500"

        super().__init__(
            master,
            text=text or status.capitalize(),
            font=("Inter", font_size, "bold" if size == "sm" else "normal"),
            text_color=text_color,
            fg_color=bg_color,
            corner_radius=9999,
            padx=padding_x,
            pady=padding_y,
            **kwargs,
        )


class StageBadge(ctk.CTkLabel):
    """Pipeline stage badge showing current processing stage."""

    def __init__(
        self,
        master: any,
        stage: Literal["ifc", "sim", "native", "lighting", "results", "idle"],
        **kwargs: any,
    ) -> None:
        theme = get_theme_engine()
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        stage_config = {
            "ifc": {"label": "IFC", "color": "accent", "icon": "📦"},
            "sim": {"label": "SIM", "color": "info", "icon": "🔗"},
            "native": {"label": "NATIVE", "color": "accent", "icon": "🏗️"},
            "lighting": {"label": "LIGHTING", "color": "warning", "icon": "☀️"},
            "results": {"label": "RESULTS", "color": "success", "icon": "📊"},
            "idle": {"label": "IDLE", "color": "assumed", "icon": "⏸️"},
        }

        config = stage_config.get(stage, stage_config["idle"])
        if config["color"] == "accent":
            color = colors.accent.value
        else:
            semantic_attr = getattr(colors.semantic, config["color"], None)
            color = semantic_attr.value if semantic_attr else colors.accent.value

        super().__init__(
            master,
            text=f"{config['icon']} {config['label']}",
            font=("Inter", 11, "bold"),
            text_color=colors.textInverse.value,
            fg_color=color,
            corner_radius=6,
            padx=10,
            pady=4,
        )

        self._stage = stage

    def set_stage(self, stage: str) -> None:
        """Update the displayed stage."""
        self._stage = stage
        # Re-initialize with new stage
        self.__init__(self.master, stage)


class StatusDot(ctk.CTkFrame):
    """Small colored dot indicator for status lists."""

    def __init__(
        self,
        master: any,
        status: Literal["success", "warning", "error", "info", "idle"],
        size: int = 8,
        **kwargs: any,
    ) -> None:
        theme = get_theme_engine()
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        status_colors = {
            "success": colors.semantic.success.value,
            "warning": colors.semantic.warning.value,
            "error": colors.semantic.error.value,
            "info": colors.accent.value,
            "idle": colors.textMuted.value,
        }

        color = status_colors.get(status, colors.accent.value)

        super().__init__(
            master,
            width=size,
            height=size,
            corner_radius=size // 2,
            fg_color=status_colors.get(status, colors.accent.value),
            **kwargs,
        )