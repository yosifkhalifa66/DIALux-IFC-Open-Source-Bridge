"""Token-styled buttons for Direction A (Blueprint & Darkroom)."""

from __future__ import annotations

import customtkinter as ctk
from typing import Callable, Optional

from ..theme import get_theme_engine


class TokenButton(ctk.CTkButton):
    """Base button with token styling."""

    def __init__(
        self,
        master: any,
        text: str = "",
        command: Optional[Callable] = None,
        style: str = "primary",
        **kwargs: any,
    ) -> None:
        self.style = style
        self._theme = get_theme_engine()

        style_config = self._get_style_config(style)
        kwargs.update(style_config)

        super().__init__(master, text=text, command=command, **kwargs)

        self.bind("<Map>", self._on_map)

    def _get_style_config(self, style: str) -> dict:
        theme = self._theme
        effective = theme._get_effective_mode()
        colors = theme._tokens["colors"].modes[effective]
        radius = theme._tokens["radius"].radius.md.value

        configs = {
            "primary": {
                "fg_color": colors.accent.value,
                "hover_color": colors.accentHover.value,
                "text_color": colors.textInverse.value,
                "border_width": 0,
                "corner_radius": int(radius.replace("px", "")),
                "height": 36,
            },
            "secondary": {
                "fg_color": colors.surface.value,
                "hover_color": colors.surfaceHover.value,
                "text_color": colors.text.value,
                "border_color": colors.border.value,
                "border_width": 1,
                "corner_radius": int(radius.replace("px", "")),
                "height": 36,
            },
            "ghost": {
                "fg_color": "transparent",
                "hover_color": colors.surface.value,
                "text_color": colors.text.value,
                "border_width": 0,
                "corner_radius": int(radius.replace("px", "")),
                "height": 36,
            },
            "danger": {
                "fg_color": colors.semantic.error.value,
                "hover_color": colors.semantic.error.value,
                "text_color": "white",
                "border_width": 0,
                "corner_radius": int(radius.replace("px", "")),
                "height": 36,
            },
        }
        return configs.get(style, configs["primary"])

    def _on_map(self, event: any) -> None:
        style_config = self._get_style_config(self.style)
        self.configure(**style_config)


class PrimaryButton(TokenButton):
    def __init__(self, master: any, text: str = "", command: Optional[Callable] = None, **kwargs: any) -> None:
        super().__init__(master, text=text, command=command, style="primary", **kwargs)


class SecondaryButton(TokenButton):
    def __init__(self, master: any, text: str = "", command: Optional[Callable] = None, **kwargs: any) -> None:
        super().__init__(master, text=text, command=command, style="secondary", **kwargs)


class GhostButton(TokenButton):
    def __init__(self, master: any, text: str = "", command: Optional[Callable] = None, **kwargs: any) -> None:
        super().__init__(master, text=text, command=command, style="ghost", **kwargs)


class DangerButton(TokenButton):
    def __init__(self, master: any, text: str = "", command: Optional[Callable] = None, **kwargs: any) -> None:
        super().__init__(master, text=text, command=command, style="danger", **kwargs)


from typing import Callable, Optional