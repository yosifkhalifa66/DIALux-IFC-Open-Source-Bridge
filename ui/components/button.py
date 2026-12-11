"""Token-styled button components — Velvet theme."""

from __future__ import annotations

import customtkinter as ctk
from typing import Optional, Callable, Literal

from ..theme import get_theme_engine
from ..utils.icons import Icons


class TokenButton(ctk.CTkButton):
    """Base token-styled button with consistent styling."""

    def __init__(
        self,
        master: any,
        text: str = "",
        icon: str = "",
        variant: Literal["primary", "secondary", "ghost", "danger"] = "primary",
        size: Literal["sm", "md", "lg"] = "md",
        command: Optional[Callable] = None,
        **kwargs: any,
    ) -> None:
        theme = get_theme_engine()
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]
        spacing = theme._tokens["spacing"]
        radius = theme._tokens["radius"]
        motion = theme._tokens["motion"]

        # Determine dimensions
        height_map = {"sm": 32, "md": 40, "lg": 48}
        padding_map = {"sm": 12, "md": 16, "lg": 24}
        font_size_map = {"sm": 12, "md": 13, "lg": 14}

        height = height_map[size]
        padding_x = padding_map[size]
        font_size = font_size_map[size]

        # Build display text with icon
        display_text = f"{icon} {text}" if icon else text

        # Variant styling
        if variant == "primary":
            fg_color = colors.accent.value
            hover_color = colors.accentHover.value
            text_color = colors.textInverse.value
            border_color = colors.accent.value
            border_width = 0
        elif variant == "secondary":
            fg_color = colors.surface.value
            hover_color = colors.surfaceHover.value
            text_color = colors.text.value
            border_color = colors.border.value
            border_width = 1
        elif variant == "ghost":
            fg_color = "transparent"
            hover_color = colors.surfaceHover.value
            text_color = colors.text.value
            border_color = colors.border.value
            border_width = 0
        elif variant == "danger":
            fg_color = colors.semantic.error.value
            hover_color = colors.semantic.error.value
            text_color = colors.semantic.errorText.value
            border_color = colors.semantic.error.value
            border_width = 0
        else:
            fg_color = colors.accent.value
            hover_color = colors.accentHover.value
            text_color = colors.textInverse.value
            border_color = colors.accent.value
            border_width = 0

        super().__init__(
            master,
            text=display_text,
            font=("Inter", 13, "normal"),
            height=height,
            corner_radius=8,
            fg_color=fg_color,
            hover_color=hover_color,
            text_color=text_color,
            border_color=border_color,
            border_width=border_width,
            command=command,
            **kwargs,
        )

        # Store original colors for state management
        self._variant = variant
        self._fg_color = fg_color
        self._hover_color = hover_color
        self._text_color = text_color
        self._original_fg = fg_color

        # Bind hover events for smooth transitions
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    def _on_enter(self, event: any) -> None:
        if self._state != "disabled":
            self.configure(cursor="hand2")

    def _on_leave(self, event: any) -> None:
        self.configure(cursor="")


class PrimaryButton(TokenButton):
    """Primary action button — cyan gradient, prominent."""

    def __init__(self, master: any, **kwargs: any) -> None:
        super().__init__(master, variant="primary", **kwargs)


class SecondaryButton(TokenButton):
    """Secondary action button — subtle surface background."""

    def __init__(self, master: any, **kwargs: any) -> None:
        super().__init__(master, variant="secondary", **kwargs)


class GhostButton(TokenButton):
    """Ghost button — no background, minimal visual weight."""

    def __init__(self, master: any, **kwargs: any) -> None:
        super().__init__(master, variant="ghost", **kwargs)


class DangerButton(TokenButton):
    """Danger button — red for destructive actions."""

    def __init__(self, master: any, **kwargs: any) -> None:
        super().__init__(master, variant="danger", **kwargs)


class IconButton(ctk.CTkButton):
    """Icon-only button for toolbars and compact spaces."""

    def __init__(
        self,
        master: any,
        icon: str,
        variant: Literal["primary", "secondary", "ghost", "danger"] = "ghost",
        size: Literal["sm", "md", "lg"] = "md",
        command: Optional[Callable] = None,
        tooltip: str = "",
        **kwargs: any,
    ) -> None:
        theme = get_theme_engine()
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        size_map = {"sm": 28, "md": 36, "lg": 44}
        size_px = size_map[size]

        if variant == "primary":
            fg_color = theme.get_color("accent")
            hover_color = theme.get_color("accentHover")
            text_color = theme.get_color("textInverse")
        elif variant == "secondary":
            fg_color = theme.get_color("surface")
            hover_color = theme.get_color("surfaceHover")
            text_color = theme.get_color("text")
        elif variant == "danger":
            fg_color = theme.get_color("semantic.error")
            hover_color = theme.get_color("semantic.error")
            text_color = theme.get_color("semantic.errorText")
        else:
            fg_color = "transparent"
            hover_color = theme.get_color("surfaceHover")
            text_color = theme.get_color("text")

        super().__init__(
            master,
            text=icon,
            font=("Inter", 16, "normal"),
            width=size_px,
            height=size_px,
            corner_radius=8,
            fg_color=fg_color,
            hover_color=hover_color,
            text_color=text_color,
            border_width=0,
            command=command,
            **kwargs,
        )

        if tooltip:
            self._tooltip = tooltip
            self.bind("<Enter>", self._show_tooltip)
            self.bind("<Leave>", self._hide_tooltip)

    def _show_tooltip(self, event: any) -> None:
        pass  # Tooltip implementation would go here

    def _hide_tooltip(self, event: any) -> None:
        pass