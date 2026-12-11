"""Edit operations for CAD track - undoable, scriptable operations."""

from __future__ import annotations

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Callable
from copy import deepcopy
import uuid
import json


@dataclass
class EditOperation(ABC):
    """Base class for all edit operations."""
    operation_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: float = field(default_factory=lambda: __import__('time').time())
    description: str = ""

    @abstractmethod
    def apply(self, rooms: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Apply operation to room list, return new room list."""
        pass

    @abstractmethod
    def reverse(self, rooms: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Reverse operation, return new room list."""
        pass

    def to_json(self) -> str:
        """Serialize operation to JSON."""
        return json.dumps({
            "operation_id": self.operation_id,
            "timestamp": self.timestamp,
            "description": self.description,
            "type": self.__class__.__name__,
            "data": self._serialize_data(),
        })

    @abstractmethod
    def _serialize_data(self) -> Dict[str, Any]:
        pass

    @classmethod
    @abstractmethod
    def from_json(cls, data: Dict[str, Any]) -> "EditOperation":
        pass


@dataclass
class AcceptRoom(EditOperation):
    """Accept a room (change status from estimated to accepted)."""
    room_name: str = ""

    def apply(self, rooms: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        new_rooms = deepcopy(rooms)
        for room in new_rooms:
            if room["name"] == self.room_name:
                room["status"] = "accepted"
        return new_rooms

    def reverse(self, rooms: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        new_rooms = deepcopy(rooms)
        for room in new_rooms:
            if room["name"] == self.room_name:
                room["status"] = "estimated"
        return new_rooms

    def _serialize_data(self) -> Dict[str, Any]:
        return {"room_name": self.room_name}

    @classmethod
    def from_json(cls, data: Dict[str, Any]) -> "AcceptRoom":
        return cls(room_name=data["room_name"])


@dataclass
class RejectRoom(EditOperation):
    """Reject/remove a room."""
    room_name: str = ""
    _removed_room: Optional[Dict] = field(default=None, repr=False)

    def apply(self, rooms: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        new_rooms = deepcopy(rooms)
        for i, room in enumerate(new_rooms):
            if room["name"] == self.room_name:
                self._removed_room = deepcopy(room)
                new_rooms.pop(i)
                break
        return new_rooms

    def reverse(self, rooms: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        new_rooms = deepcopy(rooms)
        if self._removed_room:
            new_rooms.append(self._removed_room)
        return new_rooms

    def _serialize_data(self) -> Dict[str, Any]:
        return {"room_name": self.room_name}

    @classmethod
    def from_json(cls, data: Dict[str, Any]) -> "RejectRoom":
        return cls(room_name=data["room_name"])


@dataclass
class MergeRooms(EditOperation):
    """Merge multiple rooms into one."""
    room_names: List[str] = field(default_factory=list)
    new_name: str = ""
    _original_rooms: List[Dict] = field(default_factory=list, repr=False)

    def apply(self, rooms: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        new_rooms = deepcopy(rooms)
        to_merge = []
        remaining = []

        for room in new_rooms:
            if room["name"] in self.room_names:
                self._original_rooms.append(deepcopy(room))
                to_merge.append(room)
            else:
                remaining.append(room)

        if len(to_merge) >= 2:
            # Merge contours (union)
            from shapely.geometry import Polygon
            from shapely.ops import unary_union

            polygons = [Polygon(r["contour"]) for r in to_merge]
            union = unary_union(polygons)

            if union.geom_type == "Polygon":
                merged_contour = list(union.exterior.coords)[:-1]
            else:
                # Take largest polygon
                largest = max(union.geoms, key=lambda p: p.area)
                merged_contour = list(largest.exterior.coords)[:-1]

            merged_room = {
                "name": self.new_name or f"Merged_{to_merge[0]['name']}",
                "contour": merged_contour,
                "area": union.area,
                "height": max(r.get("height", 3.0) for r in to_merge),
                "confidence": "edited",
                "status": "accepted",
                "merged_from": [r["name"] for r in to_merge],
            }
            remaining.append(merged_room)

        return remaining

    def reverse(self, rooms: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        new_rooms = deepcopy(rooms)
        # Remove merged room
        new_rooms = [r for r in new_rooms if r["name"] != (self.new_name or f"Merged_{self.room_names[0]}")]
        # Restore original rooms
        for orig in self._original_rooms:
            new_rooms.append(orig)
        return new_rooms

    def _serialize_data(self) -> Dict[str, Any]:
        return {
            "room_names": self.room_names,
            "new_name": self.new_name,
        }

    @classmethod
    def from_json(cls, data: Dict[str, Any]) -> "MergeRooms":
        return cls(room_names=data["room_names"], new_name=data["new_name"])


@dataclass
class SplitRoom(EditOperation):
    """Split a room by a cutting line."""
    room_name: str = ""
    split_line: List[tuple] = field(default_factory=list)  # [(x1,y1), (x2,y2)]
    _original_room: Optional[Dict] = field(default=None, repr=False)

    def apply(self, rooms: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        new_rooms = deepcopy(rooms)
        for i, room in enumerate(new_rooms):
            if room["name"] == self.room_name:
                self._original_room = deepcopy(room)
                # Split polygon by line
                from shapely.geometry import Polygon, LineString
                from shapely.ops import split

                poly = Polygon(room["contour"])
                line = LineString(self.split_line)

                result = split(poly, line)
                if len(result.geoms) >= 2:
                    new_rooms.pop(i)
                    for j, geom in enumerate(result.geoms):
                        if geom.geom_type == "Polygon" and geom.area > 0.5:
                            contour = list(geom.exterior.coords)[:-1]
                            new_rooms.append({
                                "name": f"{room['name']}_part{j+1}",
                                "contour": contour,
                                "area": geom.area,
                                "height": room.get("height", 3.0),
                                "confidence": "edited",
                                "status": "estimated",
                                "split_from": room["name"],
                            })
                break
        return new_rooms

    def reverse(self, rooms: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        new_rooms = deepcopy(rooms)
        # Remove split parts
        if self._original_room:
            original_name = self._original_room["name"]
            new_rooms = [r for r in new_rooms if not r.get("split_from") == original_name]
            new_rooms.append(self._original_room)
        return new_rooms

    def _serialize_data(self) -> Dict[str, Any]:
        return {
            "room_name": self.room_name,
            "split_line": self.split_line,
        }

    @classmethod
    def from_json(cls, data: Dict[str, Any]) -> "SplitRoom":
        return cls(room_name=data["room_name"], split_line=data["split_line"])


@dataclass
class DrawRoom(EditOperation):
    """Draw a new room polygon."""
    contour: List[tuple] = field(default_factory=list)
    name: str = ""
    height: float = 3.0
    _added_name: str = field(default="", repr=False)

    def apply(self, rooms: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        new_rooms = deepcopy(rooms)
        from shapely.geometry import Polygon

        poly = Polygon(self.contour)
        self._added_name = f"Drawn_{len(rooms)+1}" if not self.name else self.name

        new_rooms.append({
            "name": self._added_name,
            "contour": self.contour,
            "area": poly.area,
            "height": self.height,
            "confidence": "edited",
            "status": "accepted",
        })
        return new_rooms

    def reverse(self, rooms: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        new_rooms = [r for r in rooms if r["name"] != self._added_name]
        return new_rooms

    def _serialize_data(self) -> Dict[str, Any]:
        return {
            "contour": self.contour,
            "name": self.name,
            "height": self.height,
        }

    @classmethod
    def from_json(cls, data: Dict[str, Any]) -> "DrawRoom":
        return cls(
            contour=data["contour"],
            name=data.get("name", ""),
            height=data.get("height", 3.0),
        )


@dataclass
class SetRoomHeight(EditOperation):
    """Set height override for a room."""
    room_name: str = ""
    new_height: float = 3.0
    _old_height: Optional[float] = field(default=None, repr=False)

    def apply(self, rooms: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        new_rooms = deepcopy(rooms)
        for room in new_rooms:
            if room["name"] == self.room_name:
                self._old_height = room.get("height", 3.0)
                room["height"] = self.new_height
                room["status"] = "edited"
        return new_rooms

    def reverse(self, rooms: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        new_rooms = deepcopy(rooms)
        for room in new_rooms:
            if room["name"] == self.room_name and self._old_height is not None:
                room["height"] = self._old_height
                room["status"] = "estimated"
        return new_rooms

    def _serialize_data(self) -> Dict[str, Any]:
        return {
            "room_name": self.room_name,
            "new_height": self.new_height,
        }

    @classmethod
    def from_json(cls, data: Dict[str, Any]) -> "SetRoomHeight":
        return cls(room_name=data["room_name"], new_height=data["new_height"])


@dataclass
class RenameRoom(EditOperation):
    """Rename a room."""
    old_name: str = ""
    new_name: str = ""

    def apply(self, rooms: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        new_rooms = deepcopy(rooms)
        for room in new_rooms:
            if room["name"] == self.old_name:
                room["name"] = self.new_name
                room["status"] = "edited"
        return new_rooms

    def reverse(self, rooms: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        new_rooms = deepcopy(rooms)
        for room in new_rooms:
            if room["name"] == self.new_name:
                room["name"] = self.old_name
        return new_rooms

    def _serialize_data(self) -> Dict[str, Any]:
        return {"old_name": self.old_name, "new_name": self.new_name}

    @classmethod
    def from_json(cls, data: Dict[str, Any]) -> "RenameRoom":
        return cls(old_name=data["old_name"], new_name=data["new_name"])


class EditHistory:
    """Manages undo/redo history for edit operations."""

    def __init__(self, max_history: int = 100):
        self.max_history = max_history
        self.history: List[EditOperation] = []
        self.current_index = -1

    def execute(self, operation: EditOperation, rooms: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Execute an operation and add to history."""
        # Truncate future history if we're not at the end
        if self.current_index < len(self.history) - 1:
            self.history = self.history[:self.current_index + 1]

        # Apply operation
        new_rooms = operation.apply(rooms)

        # Add to history
        self.history.append(operation)
        self.current_index += 1

        # Trim history
        if len(self.history) > self.max_history:
            self.history = self.history[-self.max_history:]
            self.current_index = self.max_history - 1

        return new_rooms

    def undo(self, rooms: List[Dict[str, Any]]) -> Optional[List[Dict[str, Any]]]:
        if self.current_index < 0:
            return None

        operation = self.history[self.current_index]
        new_rooms = operation.reverse(rooms)
        self.current_index -= 1
        return new_rooms

    def redo(self, rooms: List[Dict[str, Any]]) -> Optional[List[Dict[str, Any]]]:
        if self.current_index >= len(self.history) - 1:
            return None

        self.current_index += 1
        operation = self.history[self.current_index]
        return operation.apply(rooms)

    def can_undo(self) -> bool:
        return self.current_index >= 0

    def can_redo(self) -> bool:
        return self.current_index < len(self.history) - 1

    def get_history_summary(self) -> List[Dict[str, Any]]:
        return [
            {
                "id": op.operation_id,
                "description": op.description or op.__class__.__name__,
                "timestamp": op.timestamp,
                "current": i == self.current_index,
            }
            for i, op in enumerate(self.history)
        ]

    def clear(self) -> None:
        self.history.clear()
        self.current_index = -1


# Factory functions for creating operations
def create_accept_room(room_name: str) -> AcceptRoom:
    return AcceptRoom(description=f"Accept room '{room_name}'", room_name=room_name)


def create_reject_room(room_name: str) -> RejectRoom:
    return RejectRoom(description=f"Reject room '{room_name}'", room_name=room_name)


def create_merge_rooms(room_names: List[str], new_name: str = "") -> MergeRooms:
    return MergeRooms(description=f"Merge rooms: {', '.join(room_names)}", room_names=room_names, new_name=new_name)


def create_split_room(room_name: str, split_line: List[tuple]) -> SplitRoom:
    return SplitRoom(description=f"Split room '{room_name}'", room_name=room_name, split_line=split_line)


def create_draw_room(contour: List[tuple], name: str = "", height: float = 3.0) -> DrawRoom:
    return DrawRoom(description=f"Draw room '{name or 'new'}'", contour=contour, name=name, height=height)


def create_set_room_height(room_name: str, height: float) -> SetRoomHeight:
    return SetRoomHeight(description=f"Set height of '{room_name}' to {height}m", room_name=room_name, new_height=height)


def create_rename_room(old_name: str, new_name: str) -> RenameRoom:
    return RenameRoom(description=f"Rename '{old_name}' to '{new_name}'", old_name=old_name, new_name=new_name)


# JSON serialization for edit log persistence
def serialize_history(history: EditHistory) -> str:
    return json.dumps({
        "operations": [json.loads(op.to_json()) for op in history.history],
        "current_index": history.current_index,
    })


def deserialize_history(json_str: str) -> EditHistory:
    data = json.loads(json_str)
    history = EditHistory()
    history.current_index = data["current_index"]

    type_map = {
        "AcceptRoom": AcceptRoom,
        "RejectRoom": RejectRoom,
        "MergeRooms": MergeRooms,
        "SplitRoom": SplitRoom,
        "DrawRoom": DrawRoom,
        "SetRoomHeight": SetRoomHeight,
        "RenameRoom": RenameRoom,
    }

    for op_data in data["operations"]:
        op_type = op_data["type"]
        cls = type_map.get(op_type)
        if cls:
            op = cls.from_json(op_data)
            history.history.append(op)

    history.current_index = data["current_index"]
    return history