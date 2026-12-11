"""Token-styled input components."""

from __future__ import annotations

import customtkinter as ctk
from typing import Optional, Callable, Any

from ..theme import get_theme_engine


class TokenEntry(ctk.CTkEntry):
    """Styled entry with monospace option for GUIDs/numbers."""

    def __init__(
        self,
        master: any,
        monospace: bool = False,
        placeholder: str = "",
        **kwargs: any,
    ) -> None:
        self._theme = get_theme_engine()
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        font = ("JetBrains Mono", 11) if monospace else ("Inter", 12)

        super().__init__(
            master,
            fg_color=colors.surface.value,
            border_color=colors.border.value,
            text_color=colors.text.value,
            placeholder_text_color=colors.textMuted.value,
            placeholder_text=placeholder,
            font=font,
            corner_radius=8,
            height=36,
            **kwargs,
        )

        self.bind("<FocusIn>", self._on_focus_in)
        self.bind("<FocusOut>", self._on_focus_out)

    def _on_focus_in(self, event: any) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]
        self.configure(border_color=colors.accent.value)

    def _on_focus_out(self, event: any) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]
        self.configure(border_color=colors.border.value)


class TokenComboBox(ctk.CTkComboBox):
    """Styled combo box with token colors."""

    def __init__(
        self,
        master: any,
        values: list[str] = None,
        command: Optional[Callable] = None,
        **kwargs: any,
    ) -> None:
        self._theme = get_theme_engine()
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        super().__init__(
            master,
            values=values or [],
            command=command,
            fg_color=colors.surface.value,
            border_color=colors.border.value,
            text_color=colors.text.value,
            button_color=colors.accent.value,
            button_hover_color=colors.accentHover.value,
            dropdown_fg_color=colors.bgCard.value,
            dropdown_text_color=colors.text.value,
            dropdown_hover_color=colors.surfaceHover.value,
            font=("Inter", 12),
            corner_radius=8,
            height=36,
        )


class TokenCheckBox(ctk.CTkCheckBox):
    """Styled checkbox with token colors."""

    def __init__(
        self,
        master: any,
        text: str = "",
        command: Optional[Callable] = None,
        variable: Optional[Any] = None,
        **kwargs: any,
    ) -> None:
        self._theme = get_theme_engine()
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        super().__init__(
            master,
            text=text,
            command=command,
            variable=variable,
            fg_color=colors.accent.value,
            hover_color=colors.accentHover.value,
            checkmark_color=colors.textInverse.value,
            border_color=colors.border.value,
            border_width=2,
            corner_radius=4,
            font=("Inter", 12),
            text_color=colors.text.value,
        )


class TokenRadioButton(ctk.CTkRadioButton):
    """Styled radio button with token colors."""

    def __init__(
        self,
        master: any,
        text: str = "",
        value: Any = 1,
        variable: Optional[Any] = None,
        command: Optional[Callable] = None,
        **kwargs: any,
    ) -> None:
        self._theme = get_theme_engine()
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        super().__init__(
            master,
            text=text,
            value=value,
            variable=variable,
            command=command,
            fg_color=colors.accent.value,
            hover_color=colors.accentHover.value,
            border_color=colors.border.value,
            border_width=2,
            font=("Inter", 12),
            text_color=colors.text.value,
        )


# Need imports
from typing import Callable, Optional, Any