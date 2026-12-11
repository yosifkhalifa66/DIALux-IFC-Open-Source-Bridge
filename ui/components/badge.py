"""Token-styled badges for status and stage indicators."""

from __future__ import annotations

import customtkinter as ctk

from ..theme import get_theme_engine


class TokenBadge(ctk.CTkLabel):
    """Base badge with token styling."""

    def __init__(
        self,
        master: any,
        text: str = "",
        variant: str = "default",
        **kwargs: any,
    ) -> None:
        self.variant = variant
        self._theme = get_theme_engine()

        kwargs.setdefault("corner_radius", 9999)
        kwargs.setdefault("padx", 8)
        kwargs.setdefault("pady", 2)
        kwargs.setdefault("font", ("Inter", 10, "bold"))

        super().__init__(master, text=text, **kwargs)

        self._apply_variant()
        self.bind("<Map>", lambda e: self._apply_variant())

    def _apply_variant(self) -> None:
        theme = self._theme
        effective = theme._get_effective_mode()
        colors = theme._tokens["colors"].modes[effective]

        variants = {
            "default": {
                "fg_color": colors.surface.value,
                "text_color": colors.textMuted.value,
            },
            "success": {
                "fg_color": colors.semantic.success.value,
                "text_color": colors.text.value,
            },
            "warning": {
                "fg_color": colors.semantic.warning.value,
                "text_color": colors.text.value,
            },
            "error": {
                "fg_color": colors.semantic.error.value,
                "text_color": colors.text.value,
            },
            "assumed": {
                "fg_color": colors.semantic.assumed.value,
                "text_color": colors.text.value,
            },
            "derived": {
                "fg_color": colors.semantic.derived.value,
                "text_color": colors.text.value,
            },
            "measured": {
                "fg_color": colors.semantic.measured.value,
                "text_color": colors.text.value,
            },
            "info": {
                "fg_color": colors.semantic.info.value,
                "text_color": colors.text.value,
            },
            "ifc": {
                "fg_color": colors.accent.value,
                "text_color": colors.text.value,
            },
            "sim": {
                "fg_color": colors.accent.value,
                "text_color": colors.text.value,
            },
            "native": {
                "fg_color": colors.accent.value,
                "text_color": colors.text.value,
            },
            "lighting": {
                "fg_color": colors.accent.value,
                "text_color": colors.text.value,
            },
            "results": {
                "fg_color": colors.accent.value,
                "text_color": colors.text.value,
            },
        }

        config = variants.get(self.variant, variants["default"])
        self.configure(fg_color=config["fg_color"], text_color=config["text_color"])


class StatusBadge(TokenBadge):
    """Semantic status badge (success/warning/error/assumed/derived/measured)."""

    VALID_VARIANTS = ("success", "warning", "error", "assumed", "derived", "measured")

    def __init__(
        self,
        master: any,
        status: str = "assumed",
        **kwargs: any,
    ) -> None:
        if status not in self.VALID_VARIANTS:
            raise ValueError(f"Invalid status: {status}. Must be one of {self.VALID_VARIANTS}")

        label_map = {
            "success": "OK",
            "warning": "LOW",
            "error": "FAIL",
            "assumed": "ASSUMED",
            "derived": "DERIVED",
            "measured": "MEASURED",
        }

        super().__init__(master, text=label_map.get(status, status.upper()), variant=status, **kwargs)
        self.status = status

    def set_status(self, status: str) -> None:
        if status not in self.VALID_VARIANTS:
            raise ValueError(f"Invalid status: {status}")
        self.status = status
        self.variant = status

        label_map = {
            "success": "OK",
            "warning": "LOW",
            "error": "FAIL",
            "assumed": "ASSUMED",
            "derived": "DERIVED",
            "measured": "MEASURED",
        }
        self.configure(text=label_map.get(status, status.upper()))
        self._apply_variant()


class StageBadge(TokenBadge):
    """Pipeline stage badge (ifc/sim/native/lighting/results)."""

    VALID_VARIANTS = ("ifc", "sim", "native", "lighting", "results")

    def __init__(
        self,
        master: any,
        stage: str = "sim",
        **kwargs: any,
    ) -> None:
        if stage not in self.VALID_VARIANTS:
            raise ValueError(f"Invalid stage: {stage}. Must be one of {self.VALID_VARIANTS}")

        label_map = {
            "ifc": "IFC",
            "sim": "SIM",
            "native": "NATIVE",
            "lighting": "LIGHTING",
            "results": "RESULTS",
        }

        super().__init__(master, text=label_map.get(stage, stage.upper()), variant=stage, **kwargs)
        self.stage = stage

    def set_stage(self, stage: str) -> None:
        if stage not in self.VALID_VARIANTS:
            raise ValueError(f"Invalid stage: {stage}")
        self.stage = stage
        self.variant = stage

        label_map = {
            "ifc": "IFC",
            "sim": "SIM",
            "native": "NATIVE",
            "lighting": "LIGHTING",
            "results": "RESULTS",
        }
        self.configure(text=label_map.get(stage, stage.upper()))
        self._apply_variant()


from typing import Literal