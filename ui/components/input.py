"""Token-styled input components — Velvet theme."""

from __future__ import annotations

import customtkinter as ctk
from typing import Optional, Callable, List, Any

from ..theme import get_theme_engine


class TokenEntry(ctk.CTkEntry):
    """Styled entry field with consistent styling and focus states."""

    def __init__(
        self,
        master: any,
        placeholder: str = "",
        **kwargs: any,
    ) -> None:
        theme = get_theme_engine()
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        super().__init__(
            master,
            placeholder_text=placeholder,
            font=("Inter", 13, "normal"),
            height=40,
            corner_radius=8,
            fg_color=theme.get_color("surface"),
            border_color=theme.get_color("border"),
            border_width=1,
            text_color=theme.get_color("text"),
            placeholder_text_color=theme.get_color("textMuted"),
            **kwargs,
        )

        # Bind focus events for smooth transitions
        self.bind("<FocusIn>", self._on_focus_in)
        self.bind("<FocusOut>", self._on_focus_out)

    def _on_focus_in(self, event: any) -> None:
        self.configure(
            border_color=self._theme.get_color("borderFocus"),
            fg_color=self._theme.get_color("surfaceHover"),
        )

    def _on_focus_out(self, event: any) -> None:
        self.configure(
            border_color=self._theme.get_color("border"),
            fg_color=self._theme.get_color("surface"),
        )


class TokenComboBox(ctk.CTkComboBox):
    """Styled combobox with consistent styling."""

    def __init__(
        self,
        master: any,
        values: List[str] = None,
        placeholder: str = "",
        **kwargs: any,
    ) -> None:
        theme = get_theme_engine()
        colors = theme._tokens["colors"].modes[theme._get_effective_mode()]

        super().__init__(
            master,
            values=values or [],
            font=("Inter", 13, "normal"),
            height=40,
            corner_radius=8,
            fg_color=theme.get_color("surface"),
            border_color=theme.get_color("border"),
            border_width=1,
            text_color=theme.get_color("text"),
            button_color=theme.get_color("accent"),
            button_hover_color=theme.get_color("accentHover"),
            dropdown_fg_color=theme.get_color("bgCard"),
            dropdown_text_color=theme.get_color("text"),
            dropdown_font=("Inter", 13, "normal"),
            **kwargs,
        )

        if placeholder:
            self.set(placeholder)


class TokenTextArea(ctk.CTkTextbox):
    """Multi-line text area with consistent styling."""

    def __init__(
        self,
        master: any,
        placeholder: str = "",
        **kwargs: any,
    ) -> None:
        theme = get_theme_engine()

        super().__init__(
            master,
            font=("Inter", 13, "normal"),
            corner_radius=8,
            fg_color=theme.get_color("surface"),
            border_color=theme.get_color("border"),
            border_width=1,
            text_color=theme.get_color("text"),
            **kwargs,
        )


class TokenSpinbox(ctk.CTkFrame):
    """Numeric input with increment/decrement buttons."""

    def __init__(
        self,
        master: any,
        min_value: float = 0,
        max_value: float = 100,
        step: float = 1,
        default: float = 0,
        **kwargs: any,
    ) -> None:
        theme = get_theme_engine()

        super().__init__(master, fg_color="transparent")

        self._value = default
        self._min = min_value
        self._max = max_value
        self._step = step

        # Decrement button
        self._decrement_btn = ctk.CTkButton(
            self,
            text="−",
            width=36,
            height=40,
            corner_radius=8,
            font=("Inter", 16, "bold"),
            fg_color="transparent",
            hover_color=theme.get_color("surfaceHover"),
            text_color=theme.get_color("text"),
            command=self._decrement,
        )
        self._decrement_btn.pack(side="left", padx=(0, 4))

        # Entry
        self._entry = TokenEntry(self)
        self._entry.insert(0, str(default))
        self._entry.pack(side="left", fill="x", expand=True, padx=4)

        # Increment button
        self._increment_btn = ctk.CTkButton(
            self,
            text="+",
            width=36,
            height=40,
            corner_radius=8,
            font=("Inter", 16, "bold"),
            fg_color="transparent",
            hover_color=theme.get_color("surfaceHover"),
            text_color=theme.get_color("text"),
            command=self._increment,
        )
        self._increment_btn.pack(side="left", padx=(4, 0))

    def _increment(self) -> None:
        new_val = min(self._value + self._step, self._max)
        self._set_value(new_val)

    def _decrement(self) -> None:
        new_val = max(self._value - self._step, self._min)
        self._set_value(new_val)

    def _set_value(self, value: float) -> None:
        self._value = value
        self._entry.delete(0, "end")
        self._entry.insert(0, str(value))

    def get(self) -> float:
        return self._value

    def set(self, value: float) -> None:
        self._set_value(max(self._min, min(value, self._max)))