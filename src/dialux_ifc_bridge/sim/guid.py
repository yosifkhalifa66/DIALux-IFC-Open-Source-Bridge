"""Deterministic IFC GlobalId <-> UUID conversion helpers."""

from __future__ import annotations

import uuid

_IFC_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$"
_IFC_CHAR_TO_VAL = {ch: idx for idx, ch in enumerate(_IFC_CHARS)}
_SYNTHETIC_NAMESPACE = uuid.UUID("7f3b8c90-4f2d-4a8e-9b1c-2d3e4f5a6b7c")


def ifc_guid_to_uuid(ifc_guid: str) -> str:
    """Convert a 22-char IFC GlobalId to a canonical hyphenated UUID string.

    Falls back to a deterministic UUIDv5 if the input is synthetic (e.g. 'step-123').
    """
    text = str(ifc_guid or "").strip()
    if len(text) == 22 and all(ch in _IFC_CHAR_TO_VAL for ch in text):
        # IFC GlobalId encodes 128 bits: 2-bit top group + 21 x 6-bit groups.
        num = _IFC_CHAR_TO_VAL[text[0]]
        for ch in text[1:]:
            num = (num << 6) | _IFC_CHAR_TO_VAL[ch]
        raw_bytes = num.to_bytes(16, byteorder="big", signed=False)
        return str(uuid.UUID(bytes=raw_bytes))
    try:
        return str(uuid.UUID(text))
    except ValueError:
        return str(uuid.uuid5(_SYNTHETIC_NAMESPACE, text or "empty"))


def uuid_to_ifc_guid(uid: str) -> str:
    """Convert a standard UUID string into a 22-char IFC GlobalId."""
    parsed = uuid.UUID(str(uid))
    num = int.from_bytes(parsed.bytes, byteorder="big", signed=False)
    chars = []
    for _ in range(21):
        chars.append(_IFC_CHARS[num & 0x3F])
        num >>= 6
    chars.append(_IFC_CHARS[num & 0x03])
    return "".join(reversed(chars))
