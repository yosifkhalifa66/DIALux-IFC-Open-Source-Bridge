"""Theme engine — applies refined design system to customtkinter."""

from __future__ import annotations

import customtkinter as ctk
import sys
import json
from pathlib import Path
from typing import Any

from .tokens.loader import get_loader


class ThemeEngine:
    """Manages application theming with design token integration."""

    def __init__(self) -> None:
        self._mode: str = "dark"  # "dark", "light", "system"
        self._tokens = get_loader().load_all()
        self._ctk_theme: dict[str, Any] = {}
        self._css_vars: dict[str, str] = {}

    @property
    def mode(self) -> str:
        return self._mode

    @mode.setter
    def mode(self, value: str) -> None:
        if value not in ("dark", "light", "system"):
            raise ValueError(f"Invalid theme mode: {value}")
        self._mode = value
        self._apply_theme()

    def _get_effective_mode(self) -> str:
        if self._mode == "system":
            try:
                import winreg
                key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
                value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
                winreg.CloseKey(key)
                return "light" if value == 1 else "dark"
            except Exception:
                return "dark"
        return self._mode

    def _apply_theme(self) -> None:
        """Apply theme to customtkinter and update CSS variables."""
        effective = self._get_effective_mode()
        colors = self._tokens["colors"].modes[effective]
        spacing = self._tokens["spacing"]
        radius = self._tokens["radius"]

        # Set appearance mode - this is the key
        ctk.set_appearance_mode(effective)

        # Build and apply CTk theme
        self._ctk_theme = self._build_ctk_theme(colors, spacing, radius)
        ctk.ThemeManager.theme.update(self._ctk_theme)

        # Update CSS variables for custom widget styling
        self._css_vars = self._build_css_vars(colors, spacing, radius)
        self._apply_css_vars()

        # Force refresh of all CTk widgets
        self._refresh_widgets()

    def _build_ctk_theme(self, colors: Any, spacing: Any, radius: Any) -> dict[str, Any]:
        """Build customtkinter theme dictionary from design tokens."""
        return {
            "CTk": {
                "fg_color": [colors.bg.value, colors.bg.value],
            },
            "CTkToplevel": {
                "fg_color": [colors.bg.value, colors.bg.value],
            },
            "CTkFrame": {
                "fg_color": [colors.bgCard.value, colors.bgCard.value],
                "border_color": [colors.border.value, colors.border.value],
                "border_width": 1,
                "corner_radius": int(radius.radius.md.value.replace("px", "")),
            },
            "CTkLabel": {
                "fg_color": "transparent",
                "text_color": [colors.text.value, colors.text.value],
                "corner_radius": 0,
            },
            "CTkButton": {
                "fg_color": [colors.accent.value, colors.accent.value],
                "hover_color": [colors.accentHover.value, colors.accentHover.value],
                "text_color": [colors.textInverse.value, colors.textInverse.value],
                "text_color_disabled": [colors.textMuted.value, colors.textMuted.value],
                "border_color": [colors.border.value, colors.border.value],
                "border_width": 0,
                "corner_radius": int(radius.radius.md.value.replace("px", "")),
                "height": int(spacing.layout.buttonHeight.value.replace("px", "")),
            },
            "CTkEntry": {
                "fg_color": [colors.surface.value, colors.surface.value],
                "border_color": [colors.border.value, colors.border.value],
                "border_width": 1,
                "text_color": [colors.text.value, colors.text.value],
                "placeholder_text_color": [colors.textMuted.value, colors.textMuted.value],
                "corner_radius": int(radius.radius.md.value.replace("px", "")),
                "height": int(spacing.layout.inputHeight.value.replace("px", "")),
            },
            "CTkComboBox": {
                "fg_color": [colors.surface.value, colors.surface.value],
                "border_color": [colors.border.value, colors.border.value],
                "border_width": 1,
                "text_color": [colors.text.value, colors.text.value],
                "text_color_disabled": [colors.textMuted.value, colors.textMuted.value],
                "button_color": [colors.accent.value, colors.accent.value],
                "button_hover_color": [colors.accentHover.value, colors.accentHover.value],
                "dropdown_fg_color": [colors.bgCard.value, colors.bgCard.value],
                "dropdown_text_color": [colors.text.value, colors.text.value],
                "corner_radius": int(radius.radius.md.value.replace("px", "")),
                "height": int(spacing.layout.inputHeight.value.replace("px", "")),
            },
            "CTkCheckBox": {
                "fg_color": [colors.accent.value, colors.accent.value],
                "hover_color": [colors.accentHover.value, colors.accentHover.value],
                "checkmark_color": [colors.textInverse.value, colors.textInverse.value],
                "border_color": [colors.border.value, colors.border.value],
                "border_width": 2,
                "corner_radius": int(radius.radius.sm.value.replace("px", "")),
                "text_color_disabled": [colors.textMuted.value, colors.textMuted.value],
            },
            "CTkRadioButton": {
                "fg_color": [colors.accent.value, colors.accent.value],
                "hover_color": [colors.accentHover.value, colors.accentHover.value],
                "border_color": [colors.border.value, colors.border.value],
                "border_width": 2,
            },
            "CTkSwitch": {
                "fg_color": [colors.border.value, colors.border.value],
                "progress_color": [colors.accent.value, colors.accent.value],
                "button_color": [colors.text.value, colors.text.value],
                "button_hover_color": [colors.textMuted.value, colors.textMuted.value],
            },
            "CTkProgressBar": {
                "fg_color": [colors.bg.value, colors.bg.value],
                "progress_color": [colors.accent.value, colors.accent.value],
                "border_color": [colors.border.value, colors.border.value],
                "border_width": 0,
                "corner_radius": 9999,
            },
            "CTkSlider": {
                "fg_color": [colors.border.value, colors.border.value],
                "progress_color": [colors.accent.value, colors.accent.value],
                "button_color": [colors.accent.value, colors.accent.value],
                "button_hover_color": [colors.accentHover.value, colors.accentHover.value],
            },
            "CTkTabview": {
                "fg_color": [colors.bg.value, colors.bg.value],
                "segmented_button_fg_color": [colors.surface.value, colors.surface.value],
                "segmented_button_selected_color": [colors.accent.value, colors.accent.value],
                "segmented_button_selected_hover_color": [colors.accentHover.value, colors.accentHover.value],
                "segmented_button_unselected_color": [colors.surface.value, colors.surface.value],
                "segmented_button_unselected_hover_color": [colors.surfaceHover.value, colors.surfaceHover.value],
                "text_color": [colors.text.value, colors.text.value],
                "selected_text_color": [colors.textInverse.value, colors.textInverse.value],
            },
            "CTkScrollbar": {
                "fg_color": [colors.bg.value, colors.bg.value],
                "button_color": [colors.border.value, colors.border.value],
                "button_hover_color": [colors.textMuted.value, colors.textMuted.value],
                "corner_radius": 9999,
                "border_spacing": 4,
            },
            "CTkOptionMenu": {
                "fg_color": [colors.surface.value, colors.surface.value],
                "button_color": [colors.accent.value, colors.accent.value],
                "button_hover_color": [colors.accentHover.value, colors.accentHover.value],
                "text_color": [colors.text.value, colors.text.value],
                "dropdown_fg_color": [colors.bgCard.value, colors.bgCard.value],
                "dropdown_text_color": [colors.text.value, colors.text.value],
                "corner_radius": int(radius.radius.md.value.replace("px", "")),
                "height": int(spacing.layout.inputHeight.value.replace("px", "")),
            },
            "CTkFont": {
                "size": 13,
                "weight": "normal",
                "family": "Inter",
            },
        }

    def _build_css_vars(self, colors: Any, spacing: Any, radius: Any) -> dict[str, str]:
        """Build CSS custom properties for custom widget styling."""
        vars_dict = {}

        # Flatten all color tokens
        def flatten(obj: Any, prefix: str = "") -> None:
            if isinstance(obj, dict):
                for k, v in obj.items():
                    if hasattr(v, "value"):
                        vars_dict[f"--color-{prefix}{k}"] = v.value
                    else:
                        flatten(v, f"{prefix}{k}-")

        flatten(colors, "")

        # Add spacing
        spacing_tokens = self._tokens["spacing"]
        for k, v in spacing.space.__dict__.items():
            if not k.startswith("_"):
                vars_dict[f"--space-{k}"] = v.value
        for k, v in spacing.layout.__dict__.items():
            vars_dict[f"--layout-{k}"] = v.value

        # Add radius
        radius_tokens = self._tokens["radius"]
        for k, v in radius.radius.__dict__.items():
            vars_dict[f"--radius-{k}"] = v.value

        # Add elevation
        elevation = self._tokens["elevation"]
        for k, v in elevation.elevation.__dict__.items():
            vars_dict[f"--elevation-{k}"] = v.value

        return vars_dict

    def _apply_css_vars(self) -> None:
        """Apply CSS variables to root window for custom widget styling."""
        pass

    def _refresh_widgets(self) -> None:
        """Trigger theme refresh on all existing widgets."""
        pass

    def get_css_vars(self) -> dict[str, str]:
        """Get current CSS variables for custom widget styling."""
        return self._css_vars.copy()

    def get_color(self, path: str, mode: str | None = None) -> str:
        """Get a color value by dot-notation path (e.g., 'accent')."""
        effective = mode or self._get_effective_mode()
        colors = self._tokens["colors"].modes[effective]

        parts = path.split(".")
        obj: Any = colors
        for part in parts:
            if hasattr(obj, part):
                obj = getattr(obj, part)
            elif isinstance(obj, dict) and part in obj:
                obj = obj[part]
            else:
                raise KeyError(f"Color path not found: {path}")
        return obj.value if hasattr(obj, "value") else str(obj)

    def get_spacing(self, key: str) -> str:
        """Get spacing value by key."""
        spacing = self._tokens["spacing"]
        if hasattr(spacing.space, key):
            return getattr(spacing.space, key).value
        if hasattr(spacing.layout, key):
            return getattr(spacing.layout, key).value
        raise KeyError(f"Spacing key not found: {key}")

    def get_radius(self, key: str) -> str:
        """Get radius value by key."""
        radius = self._tokens["radius"]
        if hasattr(radius.radius, key):
            return getattr(radius.radius, key).value
        raise KeyError(f"Radius key not found: {key}")

    def get_duration(self, key: str) -> str:
        """Get motion duration by key."""
        motion = self._tokens["motion"]
        if hasattr(motion.duration, key):
            return getattr(motion.duration, key).value
        raise KeyError(f"Duration key not found: {key}")

    def get_easing(self, key: str) -> str:
        """Get easing function by key."""
        motion = self._tokens["motion"]
        if hasattr(motion.easing, key):
            return getattr(motion.easing, key).value
        raise KeyError(f"Easing key not found: {key}")

    def get_effective_mode(self) -> str:
        if self._mode == "system":
            try:
                import winreg
                key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
                value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
                winreg.CloseKey(key)
                return "light" if value == 1 else "dark"
            except Exception:
                return "dark"
        return self._mode

    def _get_effective_mode(self) -> str:
        if self._mode == "system":
            try:
                import winreg
                key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
                value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
                winreg.CloseKey(key)
                return "light" if value == 1 else "dark"
            except Exception:
                return "dark"
        return self._mode


# Global theme engine instance
_theme_engine = ThemeEngine()


def get_theme_engine() -> ThemeEngine:
    return _theme_engine


def initialize_theme(mode: str = "dark") -> ThemeEngine:
    _theme_engine.mode = mode
    return _theme_engine