"""Pydantic models for design token validation and typed access."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


# ==================== Color Tokens ====================

class ColorValue(BaseModel):
    value: str
    type: Literal["color"] = "color"
    description: str | None = None


class SemanticColors(BaseModel):
    success: ColorValue
    successSubtle: ColorValue
    successText: ColorValue
    warning: ColorValue
    warningSubtle: ColorValue
    warningText: ColorValue
    error: ColorValue
    errorSubtle: ColorValue
    errorText: ColorValue
    info: ColorValue
    infoSubtle: ColorValue
    infoText: ColorValue
    assumed: ColorValue
    assumedSubtle: ColorValue
    assumedText: ColorValue
    derived: ColorValue
    derivedSubtle: ColorValue
    derivedText: ColorValue
    measured: ColorValue
    measuredSubtle: ColorValue
    measuredText: ColorValue


class GradientColors(BaseModel):
    primary: ColorValue


class ColorMode(BaseModel):
    bg: ColorValue
    bgDeep: ColorValue
    bgElev: ColorValue
    bgCard: ColorValue
    surface: ColorValue
    surfaceHover: ColorValue
    surfacePressed: ColorValue
    border: ColorValue
    borderFocus: ColorValue
    borderSubtle: ColorValue
    text: ColorValue
    textSecondary: ColorValue
    textMuted: ColorValue
    textInverse: ColorValue
    accent: ColorValue
    accentHover: ColorValue
    accentPressed: ColorValue
    accentSubtle: ColorValue
    semantic: SemanticColors
    gradient: GradientColors


class ColorTokens(BaseModel):
    modes: dict[Literal["dark", "light"], ColorMode]


# ==================== Spacing Tokens ====================

class DimensionValue(BaseModel):
    value: str
    type: Literal["dimension"] = "dimension"
    description: str | None = None


class SpaceScale(BaseModel):
    model_config = {"extra": "allow"}

    space_0: DimensionValue = Field(alias="0")
    space_1: DimensionValue = Field(alias="1")
    space_2: DimensionValue = Field(alias="2")
    space_3: DimensionValue = Field(alias="3")
    space_4: DimensionValue = Field(alias="4")
    space_5: DimensionValue = Field(alias="5")
    space_6: DimensionValue = Field(alias="6")
    space_8: DimensionValue = Field(alias="8")
    space_10: DimensionValue = Field(alias="10")
    space_12: DimensionValue = Field(alias="12")
    space_16: DimensionValue = Field(alias="16")


class LayoutConstants(BaseModel):
    sidebarWidth: DimensionValue
    sidebarCollapsed: DimensionValue
    sidebarMin: DimensionValue
    sidebarMax: DimensionValue
    propertiesWidth: DimensionValue
    propertiesCollapsed: DimensionValue
    topBarHeight: DimensionValue
    statusBarHeight: DimensionValue
    tabHeight: DimensionValue
    wizardStepHeight: DimensionValue
    panelHeaderHeight: DimensionValue
    rowHeight: DimensionValue
    rowHeightDense: DimensionValue
    buttonHeight: DimensionValue
    buttonHeightSm: DimensionValue
    inputHeight: DimensionValue
    dropdownHeight: DimensionValue


class SpacingTokens(BaseModel):
    space: SpaceScale
    layout: LayoutConstants


# ==================== Radius Tokens ====================

class RadiusScale(BaseModel):
    none: DimensionValue
    sm: DimensionValue
    md: DimensionValue
    lg: DimensionValue
    xl: DimensionValue
    full: DimensionValue


class RadiusTokens(BaseModel):
    radius: RadiusScale


# ==================== Elevation Tokens ====================

class ElevationScale(BaseModel):
    elevation_0: DimensionValue = Field(alias="0")
    elevation_1: DimensionValue = Field(alias="1")
    elevation_2: DimensionValue = Field(alias="2")
    elevation_3: DimensionValue = Field(alias="3")
    elevation_4: DimensionValue = Field(alias="4")
    inner: DimensionValue


class ElevationTokens(BaseModel):
    elevation: ElevationScale


# ==================== Typography Tokens ====================

class FontFamilyValue(BaseModel):
    value: str
    type: Literal["fontFamily"] = "fontFamily"
    description: str | None = None


class FontWeightValue(BaseModel):
    value: str
    type: Literal["fontWeight"] = "fontWeight"


class TypographyValue(BaseModel):
    fontSize: str
    lineHeight: str
    letterSpacing: str
    fontWeight: str
    fontFamily: str
    textTransform: str | None = None
    type: Literal["typography"] = "typography"
    description: str | None = None


class FontFamilyTokens(BaseModel):
    ui: FontFamilyValue
    mono: FontFamilyValue


class FontWeightTokens(BaseModel):
    regular: FontWeightValue
    medium: FontWeightValue
    semibold: FontWeightValue
    bold: FontWeightValue


class TypeScaleTokens(BaseModel):
    display: TypographyValue
    h1: TypographyValue
    h2: TypographyValue
    h3: TypographyValue
    h4: TypographyValue
    bodyLg: TypographyValue
    body: TypographyValue
    bodySm: TypographyValue
    caption: TypographyValue
    overline: TypographyValue
    monoLg: TypographyValue
    mono: TypographyValue
    monoSm: TypographyValue


class TypographyTokens(BaseModel):
    fontFamily: FontFamilyTokens
    fontWeight: FontWeightTokens
    typeScale: TypeScaleTokens


# ==================== Motion Tokens ====================

class CubicBezierValue(BaseModel):
    value: str
    type: Literal["cubicBezier"] = "cubicBezier"
    description: str | None = None


class DurationValue(BaseModel):
    value: str
    type: Literal["duration"] = "duration"
    description: str | None = None


class EasingTokens(BaseModel):
    standard: CubicBezierValue
    decelerate: CubicBezierValue
    accelerate: CubicBezierValue
    linear: CubicBezierValue


class DurationTokens(BaseModel):
    instant: DurationValue
    micro: DurationValue
    panel: DurationValue
    modal: DurationValue
    page: DurationValue


class MotionTokens(BaseModel):
    easing: EasingTokens
    duration: DurationTokens


# ==================== Breakpoint Tokens ====================

class BreakpointScale(BaseModel):
    sm: DimensionValue
    md: DimensionValue
    lg: DimensionValue
    xl: DimensionValue


class BreakpointTokens(BaseModel):
    breakpoint: BreakpointScale