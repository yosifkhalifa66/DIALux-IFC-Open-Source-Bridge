"""Plan viewport canvas for CAD track - 2D overlay with room boundaries."""

from __future__ import annotations

import customtkinter as ctk
import tkinter as tk
from typing import Callable, Optional, List, Dict, Any
from dataclasses import dataclass
import math

from ..theme import get_theme_engine
from ..utils.icons import Icons


@dataclass
class RoomView:
    """Room data for viewport display."""
    name: str
    contour: List[tuple]  # [(x, y), ...] in world coordinates
    area: float
    height: float
    confidence: str = "estimated"  # estimated, measured, assumed, derived
    status: str = "estimated"  # estimated, accepted, rejected, edited
    source_ref: Optional[Dict] = None  # layer, entity handles, etc.


class PlanViewport(ctk.CTkFrame):
    """2D plan viewport with room overlays and editing tools."""

    MODE_SELECT = "select"
    MODE_DRAW = "draw"
    MODE_EDIT = "edit"
    MODE_SPLIT = "split"
    MODE_MERGE = "merge"

    def __init__(
        self,
        master: any,
        on_room_select: Optional[Callable[[Optional[RoomView]], None]] = None,
        on_room_edit: Optional[Callable[[RoomView], None]] = None,
        on_room_draw: Optional[Callable[[List[tuple]], None]] = None,
        on_room_split: Optional[Callable[[RoomView, List[tuple]], None]] = None,
        on_room_merge: Optional[Callable[[List[RoomView]], None]] = None,
        **kwargs: any,
    ) -> None:
        self._theme = get_theme_engine()
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        super().__init__(
            master,
            fg_color=colors.bgCard.value,
            border_color=colors.border.value,
            border_width=1,
            corner_radius=12,
            **kwargs,
        )

        self.on_room_select = on_room_select
        self.on_room_edit = on_room_edit
        self.on_room_draw = on_room_draw
        self.on_room_split = on_room_split
        self.on_room_merge = on_room_merge

        # State
        self.rooms: List[RoomView] = []
        self.exterior_contour: List[tuple] = []
        self.selected_room: Optional[RoomView] = None
        self.mode = self.MODE_SELECT
        self.zoom = 1.0
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.drag_start: Optional[tuple] = None
        self.draw_points: List[tuple] = []

        # Colors by confidence/status
        self.confidence_colors = {
            "measured": "#00d084",
            "assumed": "#8aa0c8",
            "derived": "#0099cc",
            "estimated": "#ffb400",
        }
        self.status_colors = {
            "estimated": "#ffb400",
            "accepted": "#00d084",
            "rejected": "#ff4444",
            "edited": "#0099cc",
        }

        self._build_ui()

    def _build_ui(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # Canvas
        self.canvas = tk.Canvas(
            self,
            bg=colors.bg.value,
            highlightthickness=0,
            cursor="crosshair",
        )
        self.canvas.grid(row=0, column=0, sticky="nsew")

        # Bindings
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<MouseWheel>", self._on_zoom)
        self.canvas.bind("<Button-4>", self._on_zoom)  # Linux
        self.canvas.bind("<Button-5>", self._on_zoom)  # Linux
        self.canvas.bind("<Button-2>", self._on_pan_start)
        self.canvas.bind("<B2-Motion>", self._on_pan)
        self.canvas.bind("<ButtonRelease-2>", self._on_pan_end)
        self.canvas.bind("<Control-MouseWheel>", self._on_zoom)
        self.canvas.bind("<Delete>", self._on_delete)

        # Toolbar overlay
        self.toolbar = ctk.CTkFrame(self, fg_color="transparent", height=44)
        self.toolbar.place(relx=0.5, rely=0.0, anchor="n", y=8)

        # Mode buttons
        self.mode_buttons = {}
        modes = [
            (self.MODE_SELECT, Icons.SEARCH, "Select"),
            (self.MODE_DRAW, Icons.ADD, "Draw Room"),
            (self.MODE_EDIT, Icons.EDIT, "Edit Vertices"),
            (self.MODE_SPLIT, Icons.SETTINGS, "Split"),
            (self.MODE_MERGE, Icons.SETTINGS, "Merge"),
        ]

        for i, (mode, icon, label) in enumerate(modes):
            btn = ctk.CTkButton(
                self.toolbar,
                text=f"{icon}  {label}",
                width=110,
                height=32,
                font=("Inter", 10),
                command=lambda m=mode: self.set_mode(m),
            )
            btn.pack(side="left", padx=2)
            self.mode_buttons[mode] = btn

        # Zoom controls
        zoom_frame = ctk.CTkFrame(self.toolbar, fg_color="transparent")
        zoom_frame.pack(side="right", padx=8)

        ctk.CTkButton(
            zoom_frame,
            text=Icons.SEARCH + " +",
            width=36,
            height=32,
            command=lambda: self.zoom_at_center(1.25),
        ).pack(side="left", padx=2)

        self.zoom_label = ctk.CTkLabel(
            zoom_frame,
            text="100%",
            font=("Inter", 11),
            width=50,
        )
        self.zoom_label.pack(side="left", padx=4)

        ctk.CTkButton(
            zoom_frame,
            text=Icons.SEARCH + " -",
            width=36,
            height=32,
            command=lambda: self.zoom_at_center(0.8),
        ).pack(side="left", padx=2)

        ctk.CTkButton(
            zoom_frame,
            text=Icons.REFRESH,
            width=36,
            height=32,
            command=self.reset_view,
        ).pack(side="left", padx=2)

        # Status bar
        self.status_bar = ctk.CTkFrame(self, fg_color="transparent", height=28)
        self.status_bar.place(relx=0.0, rely=1.0, anchor="sw", x=8, y=-8)

        self.status_label = ctk.CTkLabel(
            self.status_bar,
            text="Ready",
            font=("Inter", 10),
        )
        self.status_label.pack(side="left", padx=8)

        # Bind resize
        self.bind("<Configure>", self._on_resize)

    def set_rooms(self, rooms: List[RoomView], exterior: List[tuple] = None) -> None:
        """Set rooms and exterior contour."""
        self.rooms = rooms
        if exterior:
            self.exterior_contour = exterior
        self._fit_to_content()
        self._redraw()

    def set_mode(self, mode: str) -> None:
        """Set editing mode."""
        self.mode = mode
        self._update_mode_buttons()
        self._update_cursor()

    def _update_mode_buttons(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        for mode, btn in self.mode_buttons.items():
            if mode == self.mode:
                btn.configure(fg_color=colors.accent.value, text_color=colors.textInverse.value)
            else:
                btn.configure(fg_color=colors.surface.value, text_color=colors.text.value)

    def _update_cursor(self) -> None:
        cursors = {
            self.MODE_SELECT: "crosshair",
            self.MODE_DRAW: "pencil",
            self.MODE_EDIT: "crosshair",
            self.MODE_SPLIT: "crosshair",
            self.MODE_MERGE: "crosshair",
        }
        self.canvas.configure(cursor=cursors.get(self.mode, "crosshair"))

    def _on_resize(self, event) -> None:
        if event.widget == self:
            self._redraw()

    def _canvas_to_world(self, x: float, y: float) -> tuple:
        """Convert canvas coordinates to world coordinates."""
        return (
            (x - self.pan_x) / self.zoom,
            (y - self.pan_y) / self.zoom,
        )

    def _world_to_canvas(self, x: float, y: float) -> tuple:
        """Convert world coordinates to canvas coordinates."""
        return (
            x * self.zoom + self.pan_x,
            y * self.zoom + self.pan_y,
        )

    def _on_click(self, event) -> None:
        wx, wy = self._canvas_to_world(event.x, event.y)

        if self.mode == self.MODE_SELECT:
            self._select_room_at(wx, wy)
        elif self.mode == self.MODE_DRAW:
            self.draw_points.append((wx, wy))
            if len(self.draw_points) >= 3:
                self._finish_draw()
        elif self.mode == self.MODE_EDIT:
            self._start_vertex_edit(wx, wy)
        elif self.mode == self.MODE_SPLIT:
            self._start_split(wx, wy)
        elif self.mode == self.MODE_MERGE:
            self._handle_merge_click(wx, wy)

        self._redraw()

    def _on_drag(self, event) -> None:
        if self.mode == self.MODE_SELECT and self.selected_room:
            # Pan if clicking empty space
            if not self._room_at(self.drag_start[0], self.drag_start[1]):
                dx = event.x - self.drag_start[1]
                dy = event.y - self.drag_start[2]
                self.pan_x += dx
                self.pan_y += dy
                self.drag_start = (event.x, event.y, event.y)
                self._redraw()
        elif self.mode == self.MODE_EDIT and self.drag_start:
            # Move vertex
            self._move_vertex(event.x, event.y)
            self._redraw()

    def _on_release(self, event) -> None:
        self.drag_start = None

    def _on_zoom(self, event) -> None:
        if hasattr(event, 'delta'):
            factor = 1.1 if event.delta > 0 else 0.9
        elif event.num == 4:
            factor = 1.1
        elif event.num == 5:
            factor = 0.9
        else:
            return

        # Zoom at mouse position
        mouse_x, mouse_y = event.x, event.y
        wx_before, wy_before = self._canvas_to_world(mouse_x, mouse_y)
        self.zoom *= factor
        self.zoom = max(0.1, min(10.0, self.zoom))
        wx_after, wy_after = self._canvas_to_world(mouse_x, mouse_y)
        self.pan_x += (wx_before - wx_after) * self.zoom
        self.pan_y += (wy_before - wy_after) * self.zoom
        self._update_zoom_label()
        self._redraw()

    def zoom_at_center(self, factor: float) -> None:
        cx = self.canvas.winfo_width() / 2
        cy = self.canvas.winfo_height() / 2
        wx_before, wy_before = self._canvas_to_world(cx, cy)
        self.zoom *= factor
        self.zoom = max(0.1, min(10.0, self.zoom))
        wx_after, wy_after = self._canvas_to_world(cx, cy)
        self.pan_x += (wx_before - wx_after) * self.zoom
        self.pan_y += (wy_before - wy_after) * self.zoom
        self._update_zoom_label()
        self._redraw()

    def _update_zoom_label(self) -> None:
        self.zoom_label.configure(text=f"{int(self.zoom * 100)}%")

    def _on_pan_start(self, event) -> None:
        self.drag_start = (event.x, event.y, event.y)

    def _on_pan(self, event) -> None:
        if self.drag_start:
            dx = event.x - self.drag_start[0]
            dy = event.y - self.drag_start[1]
            self.pan_x += dx
            self.pan_y += dy
            self.drag_start = (event.x, event.y, event.y)
            self._redraw()

    def _on_pan_end(self, event) -> None:
        self.drag_start = None

    def _on_delete(self, event) -> None:
        if self.mode == self.MODE_EDIT and self.selected_room:
            self._delete_selected_vertex()
        elif self.selected_room and self.mode == self.MODE_SELECT:
            if self.on_room_edit:
                self.on_room_edit(self.selected_room)  # Signal deletion

    def _select_room_at(self, wx: float, wy: float) -> None:
        """Select room at world coordinates."""
        from shapely.geometry import Point, Polygon
        pt = Point(wx, wy)

        for room in reversed(self.rooms):  # Top-most first
            poly = Polygon(room.contour)
            if poly.contains(pt):
                self.selected_room = room
                if self.on_room_select:
                    self.on_room_select(room)
                return
        self.selected_room = None
        if self.on_room_select:
            self.on_room_select(None)

    def _room_at(self, wx: float, wy: float) -> Optional[RoomView]:
        from shapely.geometry import Point, Polygon
        pt = Point(wx, wy)
        for room in reversed(self.rooms):
            if Polygon(room.contour).contains(pt):
                return room
        return None

    def _finish_draw(self) -> None:
        if len(self.draw_points) >= 3:
            # Close polygon
            if self.draw_points[0] != self.draw_points[-1]:
                self.draw_points.append(self.draw_points[0])

            if self.on_room_draw:
                self.on_room_draw(self.draw_points)

        self.draw_points = []
        self._redraw()

    def _start_vertex_edit(self, wx: float, wy: float) -> None:
        """Find nearest vertex to edit."""
        # Implementation would find nearest vertex
        pass

    def _move_vertex(self, x: float, y: float) -> None:
        # Move selected vertex
        pass

    def _delete_selected_vertex(self) -> None:
        pass

    def _start_split(self, wx: float, wy: float) -> None:
        # Start split line
        pass

    def _handle_merge_click(self, wx: float, wy: float) -> None:
        # Handle merge selection
        pass

    def _redraw(self) -> None:
        self.canvas.delete("all")

        if not self.rooms:
            return

        # Calculate bounds for auto-fit if needed
        self._draw_exterior()
        self._draw_rooms()
        self._draw_draw_points()

    def _fit_to_content(self) -> None:
        """Fit all content in view."""
        if not self.rooms:
            return

        all_x = []
        all_y = []

        for room in self.rooms:
            for x, y in room.contour:
                all_x.append(x)
                all_y.append(y)

        if self.exterior_contour:
            for x, y in self.exterior_contour:
                all_x.append(x)
                all_y.append(y)

        if not all_x:
            return

        min_x, max_x = min(all_x), max(all_x)
        min_y, max_y = min(all_y), max(all_y)

        width = max_x - min_x
        height = max_y - min_y

        canvas_w = self.canvas.winfo_width()
        canvas_h = self.canvas.winfo_height()

        if width == 0 or height == 0:
            return

        zoom_x = canvas_w * 0.9 / width
        zoom_y = canvas_h * 0.9 / height
        self.zoom = min(zoom_x, zoom_y)

        self.pan_x = -min_x * self.zoom + (canvas_w - width * self.zoom) / 2
        self.pan_y = -min_y * self.zoom + (canvas_h - height * self.zoom) / 2

        self._update_zoom_label()

    def reset_view(self) -> None:
        self._fit_to_content()
        self._redraw()

    def _draw_exterior(self) -> None:
        if not self.exterior_contour:
            return

        pts = []
        for x, y in self.exterior_contour:
            cx, cy = self._world_to_canvas(x, y)
            pts.extend([cx, cy])

        self.canvas.create_polygon(
            pts,
            outline="#00d084",
            fill="",
            width=2,
            dash=(8, 4),
            tags="exterior",
        )

    def _draw_rooms(self) -> None:
        for room in self.rooms:
            pts = []
            for x, y in room.contour:
                cx, cy = self._world_to_canvas(x, y)
                pts.extend([cx, cy])

            # Color by confidence
            conf_color = self.confidence_colors.get(room.confidence, "#ffb400")
            status_color = self.status_colors.get(room.status, "#ffb400")

            # Use status color for outline if not estimated
            outline_color = status_color if room.status != "estimated" else conf_color

            self.canvas.create_polygon(
                pts,
                outline=outline_color,
                fill=conf_color + "33",  # 20% opacity
                width=2 if room == self.selected_room else 1,
                tags=("room", f"room_{room.name}"),
            )

            # Room label
            if room.contour:
                cx = sum(p[0] for p in room.contour) / len(room.contour)
                cy = sum(p[1] for p in room.contour) / len(room.contour)
                canvas_cx, canvas_cy = self._world_to_canvas(cx, cy)

                self.canvas.create_text(
                    canvas_cx, canvas_cy,
                    text=room.name,
                    font=("Inter", 9, "bold"),
                    fill="#e8edf5",
                    tags=("label", f"label_{room.name}"),
                )

                # Area
                from shapely.geometry import Polygon
                area = Polygon(room.contour).area
                self.canvas.create_text(
                    canvas_cx, canvas_cy + 16,
                    text=f"{area:.1f} m²",
                    font=("Inter", 8),
                    fill="#8aa0c8",
                    tags=("label", f"area_{room.name}"),
                )

    def _draw_draw_points(self) -> None:
        if not self.draw_points:
            return

        pts = []
        for x, y in self.draw_points:
            cx, cy = self._world_to_canvas(x, y)
            pts.extend([cx, cy])
            # Draw vertex
            self.canvas.create_oval(
                cx - 4, cy - 4, cx + 4, cy + 4,
                fill="#00d084",
                outline="#0b1426",
                width=1,
            )

        if len(pts) >= 4:
            self.canvas.create_line(
                pts,
                fill="#00d084",
                width=1,
                dash=(4, 4),
            )

    def _update_status(self, text: str) -> None:
        self.status_label.configure(text=text)


# Need imports
from shapely.geometry import Point, Polygon
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass