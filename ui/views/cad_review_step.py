"""CAD Review Step — Visual review and manual correction of detected rooms."""

from __future__ import annotations

import customtkinter as ctk
import tkinter as tk
from typing import Callable, Optional, List, Dict, Any

from ..theme import get_theme_engine
from ..components import (
    PrimaryButton, SecondaryButton, GhostButton, TokenCard,
    StatusBadge,
    get_toast_manager,
)
from ..components.canvas import PlanViewport, RoomView
from dialux_ifc_bridge.cad.edit_ops import (
    EditHistory, AcceptRoom, RejectRoom, MergeRooms, SplitRoom,
    DrawRoom, SetRoomHeight, RenameRoom,
    create_accept_room, create_reject_room, create_merge_rooms,
    create_split_room, create_draw_room, create_set_room_height, create_rename_room,
)
from ..utils.icons import Icons
from ..utils import logger


class CADReviewStep(ctk.CTkFrame):
    """Visual review and manual correction step for CAD track."""

    def __init__(
        self,
        master: any,
        on_complete: Callable[[List[Dict]], None],
        on_back: Callable[[], None],
        **kwargs: any,
    ) -> None:
        self._theme = get_theme_engine()
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        super().__init__(
            master,
            fg_color=colors.bg.value,
            **kwargs,
        )

        self.on_complete = on_complete
        self.on_back = on_back

        # State
        self.rooms: List[RoomView] = []
        self.exterior_contour: List[tuple] = []
        self.edit_history = EditHistory()
        self.toast = get_toast_manager()

        self._build_ui()

    def _build_ui(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # Toolbar
        toolbar = ctk.CTkFrame(self, fg_color=colors.bgElev.value, height=48, corner_radius=0)
        toolbar.grid(row=0, column=0, sticky="ew")
        toolbar.grid_propagate(False)
        toolbar.grid_columnconfigure(1, weight=1)

        # Back button
        GhostButton(
            toolbar,
            text=f"{Icons.CHEVRON_LEFT}  Back",
            command=self._on_back,
            width=100,
        ).grid(row=0, column=0, padx=12, pady=8, sticky="w")

        # Title
        ctk.CTkLabel(
            toolbar,
            text=f"{Icons.SEARCH}  Review Boundaries",
            font=("Inter", 14, "bold"),
            text_color=colors.text.value,
        ).grid(row=0, column=1, pady=8)

        # Status badges
        self.status_frame = ctk.CTkFrame(toolbar, fg_color="transparent")
        self.status_frame.grid(row=0, column=2, padx=12, sticky="e")

        self.accepted_badge = StatusBadge(self.status_frame, status="pass")
        self.accepted_badge.pack(side="left", padx=4)
        self.accepted_badge.configure(text="0 Accepted")

        self.estimated_badge = StatusBadge(self.status_frame, status="assumed")
        self.estimated_badge.pack(side="left", padx=4)
        self.estimated_badge.configure(text="0 Estimated")

        self.rejected_badge = StatusBadge(self.status_frame, status="fail")
        self.rejected_badge.pack(side="left", padx=4)
        self.rejected_badge.configure(text="0 Rejected")

        # Viewport
        self.viewport = PlanViewport(
            self,
            on_room_select=self._on_room_select,
            on_room_edit=self._on_room_edit,
            on_room_draw=self._on_room_draw,
            on_room_split=self._on_room_split,
            on_room_merge=self._on_room_merge,
        )
        self.viewport.grid(row=1, column=0, sticky="nsew", padx=8, pady=8)

        # Room list panel
        self._build_room_list()

        # Bottom action bar
        action_bar = ctk.CTkFrame(self, fg_color=colors.bgElev.value, height=56, corner_radius=0)
        action_bar.grid(row=2, column=0, sticky="ew")
        action_bar.grid_propagate(False)
        action_bar.grid_columnconfigure(0, weight=1)

        # Undo/Redo
        self.undo_btn = GhostButton(
            action_bar,
            text=f"{Icons.CHEVRON_LEFT}  Undo",
            command=self._undo,
            width=120,
            state="disabled",
        )
        self.undo_btn.pack(side="left", padx=12, pady=8)

        self.redo_btn = GhostButton(
            action_bar,
            text=f"Redo  {Icons.CHEVRON_RIGHT}",
            command=self._redo,
            width=120,
            state="disabled",
        )
        self.redo_btn.pack(side="left", padx=4, pady=8)

        # Actions
        action_frame = ctk.CTkFrame(action_bar, fg_color="transparent")
        action_frame.pack(side="right", padx=12, pady=8)

        SecondaryButton(
            action_frame,
            text=f"{Icons.REFRESH}  Re-detect",
            command=self._on_redetect,
            width=130,
        ).pack(side="left", padx=(0, 8))

        SecondaryButton(
            action_frame,
            text=f"{Icons.CHEVRON_LEFT}  Back",
            command=self._on_back,
            width=100,
        ).pack(side="left", padx=(0, 8))

        self.done_btn = PrimaryButton(
            action_frame,
            text=f"{Icons.SUCCESS}  Accept & Continue",
            command=self._on_accept,
            width=180,
        )
        self.done_btn.pack(side="left")

    def _build_room_list(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        # Room list on right side
        list_card = TokenCard(self, elevated=True, padded=True)
        self.list_card = list_card
        list_card.grid(row=0, column=1, rowspan=2, sticky="nsew", padx=(8, 8), pady=8)
        list_card.grid_rowconfigure(1, weight=1)
        list_card.grid_columnconfigure(0, weight=1)

        # Header
        header = ctk.CTkFrame(list_card, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        ctk.CTkLabel(
            header,
            text=f"{Icons.LIST}  Rooms ({0})",
            font=("Inter", 12, "bold"),
            text_color=colors.text.value,
        ).pack(side="left")

        # Filter
        self.filter_var = tk.StringVar()
        filter_entry = ctk.CTkEntry(
            header,
            textvariable=self.filter_var,
            placeholder_text="Filter rooms...",
            width=150,
        )
        self.filter_var.trace_add("write", lambda *args: self._filter_rooms())
        filter_entry.pack(side="right", padx=(8, 0))

        # Room list (using textbox for now)
        self.room_list = ctk.CTkTextbox(self, font=("JetBrains Mono", 10), width=300)
        self.room_list.grid(row=1, column=0, sticky="nsew")
        self.room_list.configure(state="disabled")

    def set_rooms(self, rooms: List[Dict], exterior: List[tuple] = None) -> None:
        """Load rooms into the review step."""
        self.rooms = []
        self.exterior_contour = exterior or []

        # Convert to RoomView objects
        viewport_rooms = []
        for room in rooms:
            viewport_rooms.append(RoomView(
                name=room["name"],
                contour=room["contour_m"],
                area=room.get("ifc_properties", {}).get("candidate_area_m2", 0),
                height=room.get("height_m", 3.0),
                confidence=room.get("confidence", "estimated"),
                status=room.get("status", "estimated"),
            ))

        self.viewport.set_rooms(viewport_rooms, self.exterior_contour)
        self._update_room_list()
        self._update_badges()

    def _update_room_list(self) -> None:
        self.room_list.configure(state="normal")
        self.room_list.delete("1.0", "end")

        filter_text = self.filter_var.get().lower() if hasattr(self, 'filter_var') else ""

        for room in self.viewport.rooms:
            if filter_text and filter_text not in room.name.lower():
                continue

            status_icon = {
                "accepted": "✓",
                "estimated": "?",
                "rejected": "✗",
                "edited": "✎",
            }.get(room.status, "?")

            self.room_list.insert("end", f"{room.status_icon if hasattr(room, 'status_icon') else status_icon} {room.name}  ({room.area:.1f} m²)\n")

        self.room_list.configure(state="disabled")

        # Update room count in header
        if hasattr(self, 'list_card'):
            for widget in self.list_card.winfo_children():
                if isinstance(widget, ctk.CTkFrame):
                    for w in widget.winfo_children():
                        if isinstance(w, ctk.CTkLabel) and "Rooms (" in w.cget("text"):
                            w.configure(text=f"{Icons.LIST}  Rooms ({len(self.viewport.rooms)})")

    def _update_badges(self) -> None:
        accepted = sum(1 for r in self.viewport.rooms if r.status == "accepted")
        estimated = sum(1 for r in self.viewport.rooms if r.status == "estimated")
        rejected = sum(1 for r in self.viewport.rooms if r.status == "rejected")

        self.accepted_badge.set_status("pass")
        self.accepted_badge.configure(text=f"{accepted} Accepted")
        self.estimated_badge.set_status("assumed")
        self.estimated_badge.configure(text=f"{estimated} Estimated")
        self.rejected_badge.set_status("fail")
        self.rejected_badge.configure(text=f"{rejected} Rejected")

    def _on_room_select(self, room: Optional[RoomView]) -> None:
        pass

    def _on_room_edit(self, room: RoomView) -> None:
        # Open edit dialog for room
        self._open_room_edit_dialog(room)

    def _open_room_edit_dialog(self, room: RoomView) -> None:
        dialog = ctk.CTkToplevel(self)
        dialog.title(f"Edit {room.name}")
        dialog.geometry("400x350")
        dialog.transient(self)
        dialog.grab_set()

        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        dialog.grid_columnconfigure(1, weight=1)

        # Name
        ctk.CTkLabel(dialog, text="Name:", font=("Inter", 11), anchor="w").grid(row=0, column=0, sticky="w", padx=16, pady=(16, 4))
        name_var = tk.StringVar(value=room.name)
        ctk.CTkEntry(dialog, textvariable=name_var, width=300).grid(row=0, column=1, padx=16, pady=(16, 4), sticky="ew")

        # Height
        ctk.CTkLabel(dialog, text="Height (m):", font=("Inter", 11), anchor="w").grid(row=1, column=0, sticky="w", padx=16, pady=4)
        height_var = tk.StringVar(value=str(room.height))
        ctk.CTkEntry(dialog, textvariable=height_var, width=300).grid(row=1, column=1, padx=16, pady=4, sticky="ew")

        # Status
        ctk.CTkLabel(dialog, text="Status:", font=("Inter", 11), anchor="w").grid(row=2, column=0, sticky="w", padx=16, pady=4)
        status_var = tk.StringVar(value=room.status)
        status_combo = ctk.CTkComboBox(
            dialog,
            values=["estimated", "accepted", "rejected", "edited"],
            variable=status_var,
            width=300,
        )
        status_combo.grid(row=2, column=1, padx=16, pady=4, sticky="ew")

        # Buttons
        btn_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_frame.grid(row=3, column=0, columnspan=2, pady=16)

        def save():
            old_name = room.name
            new_name = name_var.get().strip()
            new_height = float(height_var.get())
            new_status = status_var.get()

            ops = []

            if new_name != old_name:
                ops.append(create_rename_room(old_name, new_name))

            if new_height != room.height:
                ops.append(create_set_room_height(room.name, new_height))

            if new_status != room.status:
                if new_status == "accepted":
                    ops.append(create_accept_room(room.name))
                elif new_status == "rejected":
                    ops.append(create_reject_room(room.name))

            for op in ops:
                self.viewport.rooms = self.edit_history.execute(op, self.viewport.rooms)

            self._update_badges()
            self.viewport._redraw()
            self.toast.success("Room Updated", f"Changes applied to {room.name}")
            dialog.destroy()

        PrimaryButton(dialog, text="Save", command=save, width=120).pack(side="left", padx=8)
        SecondaryButton(dialog, text="Cancel", command=dialog.destroy, width=100).pack(side="left", padx=8)

    def _on_room_draw(self, contour: List[tuple]) -> None:
        op = create_draw_room(contour, height=3.0)
        self.viewport.rooms = self.edit_history.execute(op, self.viewport.rooms)
        self._update_badges()
        self.toast.success("Room Drawn", "New room added")

    def _on_room_split(self, room: RoomView, split_line: List[tuple]) -> None:
        op = create_split_room(room.name, split_line)
        self.viewport.rooms = self.edit_history.execute(op, self.viewport.rooms)
        self._update_badges()
        self.toast.success("Room Split", f"{room.name} split into two")

    def _on_room_merge(self, rooms: List[RoomView]) -> None:
        if len(rooms) < 2:
            return
        op = create_merge_rooms([r.name for r in rooms])
        self.viewport.rooms = self.edit_history.execute(op, self.viewport.rooms)
        self._update_badges()
        self.toast.success("Rooms Merged", f"{len(rooms)} rooms merged")

    def _undo(self) -> None:
        if self.edit_history.can_undo():
            self.viewport.rooms = self.edit_history.undo(self.viewport.rooms)
            self._update_badges()
            self.viewport._redraw()

    def _redo(self) -> None:
        if self.edit_history.can_redo():
            self.viewport.rooms = self.edit_history.redo(self.viewport.rooms)
            self._update_badges()
            self.viewport._redraw()

    def _on_redetect(self) -> None:
        self.toast.info("Re-detect", "Re-detection not yet implemented")

    def _on_back(self) -> None:
        self.on_back()

    def _on_accept(self) -> None:
        # Convert RoomView back to dict format
        result_rooms = []
        for room in self.viewport.rooms:
            if room.status != "rejected":
                result_rooms.append({
                    "ifc_global_id": f"DWG-{room.name}",
                    "name": room.name,
                    "source_storey": "Ground Floor",
                    "source_storey_elevation_m": 0.0,
                    "floor_z_m": 0.0,
                    "height_m": room.height,
                    "contour_m": room.contour,
                    "ifc_properties": {
                        "source_format": "DWG/DXF",
                        "candidate_area_m2": round(room.area, 4),
                    },
                    "source_offset_xy_m": [0.0, 0.0],
                    "status": room.status,
                    "confidence": room.confidence,
                })

        self.on_complete(result_rooms)

    def _filter_rooms(self) -> None:
        self._update_room_list()