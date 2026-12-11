"""Design token loader — reads JSON token files and provides typed access."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .schema import (
    ColorTokens,
    SpacingTokens,
    RadiusTokens,
    ElevationTokens,
    TypographyTokens,
    MotionTokens,
    BreakpointTokens,
)


class TokenLoader:
    """Loads and caches design tokens from JSON files."""

    def __init__(self, token_dir: Path | None = None) -> None:
        if token_dir is None:
            # Token files are in ui_tokens/ at project root (two levels up from ui/tokens)
            self.token_dir = Path(__file__).parent.parent.parent / "ui_tokens"
        else:
            self.token_dir = token_dir
        self._cache: dict[str, Any] = {}

    def load_colors(self) -> ColorTokens:
        if "colors" not in self._cache:
            data = json.loads((self.token_dir / "colors.json").read_text(encoding="utf-8"))
            # JSON has wrapper with "modes" key
            modes_data = data.get("modes", data)
            self._cache["colors"] = ColorTokens.model_validate({"modes": modes_data})
        return self._cache["colors"]

    def load_spacing(self) -> SpacingTokens:
        if "spacing" not in self._cache:
            data = json.loads((self.token_dir / "spacing.json").read_text(encoding="utf-8"))
            tokens_data = data.get("tokens", data)
            self._cache["spacing"] = SpacingTokens.model_validate(tokens_data)
        return self._cache["spacing"]

    def load_radius(self) -> RadiusTokens:
        if "radius" not in self._cache:
            data = json.loads((self.token_dir / "radius.json").read_text(encoding="utf-8"))
            tokens_data = data.get("tokens", data)
            self._cache["radius"] = RadiusTokens.model_validate(tokens_data)
        return self._cache["radius"]

    def load_elevation(self) -> ElevationTokens:
        if "elevation" not in self._cache:
            data = json.loads((self.token_dir / "elevation.json").read_text(encoding="utf-8"))
            tokens_data = data.get("tokens", data)
            self._cache["elevation"] = ElevationTokens.model_validate(tokens_data)
        return self._cache["elevation"]

    def load_typography(self) -> TypographyTokens:
        if "typography" not in self._cache:
            data = json.loads((self.token_dir / "typography.json").read_text(encoding="utf-8"))
            tokens_data = data.get("tokens", data)

            # Unwrap "value" from each entry where present
            def unwrap(obj: dict) -> dict:
                result = {}
                for k, v in obj.items():
                    if isinstance(v, dict) and "value" in v and isinstance(v["value"], dict):
                        # Nested object with value wrapper (typeScale entries)
                        result[k] = v["value"]
                    elif isinstance(v, dict) and "value" in v and not isinstance(v["value"], dict):
                        # Simple value wrapper (fontFamily, fontWeight)
                        result[k] = {"value": v["value"], "type": v.get("type", "fontFamily" if "fontFamily" in obj else "fontWeight")}
                    elif isinstance(v, dict):
                        result[k] = unwrap(v)
                    else:
                        result[k] = v
                return result

            validated = {
                "fontFamily": unwrap(tokens_data["fontFamily"]),
                "fontWeight": unwrap(tokens_data["fontWeight"]),
                "typeScale": unwrap(tokens_data["typeScale"]),
            }
            self._cache["typography"] = TypographyTokens.model_validate(validated)
        return self._cache["typography"]

    def load_motion(self) -> MotionTokens:
        if "motion" not in self._cache:
            data = json.loads((self.token_dir / "motion.json").read_text(encoding="utf-8"))
            tokens_data = data.get("tokens", data)
            self._cache["motion"] = MotionTokens.model_validate(tokens_data)
        return self._cache["motion"]

    def load_breakpoints(self) -> BreakpointTokens:
        if "breakpoints" not in self._cache:
            data = json.loads((self.token_dir / "breakpoints.json").read_text(encoding="utf-8"))
            tokens_data = data.get("tokens", data)
            self._cache["breakpoints"] = BreakpointTokens.model_validate(tokens_data)
        return self._cache["breakpoints"]

    def load_all(self) -> dict[str, Any]:
        """Load all token sets at once."""
        return {
            "colors": self.load_colors(),
            "spacing": self.load_spacing(),
            "radius": self.load_radius(),
            "elevation": self.load_elevation(),
            "typography": self.load_typography(),
            "motion": self.load_motion(),
            "breakpoints": self.load_breakpoints(),
        }

    def clear_cache(self) -> None:
        self._cache.clear()


# Global loader instance
_loader = TokenLoader()


def get_loader() -> TokenLoader:
    return _loader