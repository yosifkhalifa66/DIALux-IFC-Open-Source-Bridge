"""CAD detection and editing operations package.

Import classes directly from submodules:
- from dialux_ifc_bridge.cad.detection_improvements import (
    ImprovedDetector, DetectionConfig, WallPairer, GapCloser,
    HatchBoundaryExtractor, RoomLabelExtractor
  )
- from dialux_ifc_ifc_bridge.cad.edit_ops import (
    EditOperation, AcceptRoom, RejectRoom, MergeRooms, SplitRoom,
    DrawRoom, SetRoomHeight, RenameRoom, EditHistory
  )
"""

__all__ = [
    "detection_improvements",
    "edit_ops",
]