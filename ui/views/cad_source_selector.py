"""CAD Source Selector Screen — First screen for CAD track."""

from __future__ import annotations

import customtkinter as ctk
import tkinter as tk
from typing import Callable, Optional

from ..theme import get_theme_engine
from ..components import PrimaryButton, SecondaryButton, GhostButton, TokenCard
from ..utils.icons import Icons, get_action_icon


class CADSourceSelector(ctk.CTkFrame):
    """First screen for CAD track: choose between IFC and CAD plan."""

    def __init__(
        self,
        master: any,
        on_ifc_selected: Callable[[], None],
        on_cad_selected: Callable[[], None],
        on_environment_check: Callable[[], None],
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

        self.on_ifc_selected = on_ifc_selected
        self.on_cad_selected = on_cad_selected
        self.on_environment_check = on_environment_check

        self._build_ui()

    def _build_ui(self) -> None:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        # Center container
        container = ctk.CTkFrame(self, fg_color="transparent")
        container.pack(expand=True, fill="both", padx=48, pady=48)

        # Header
        header = ctk.CTkFrame(container, fg_color="transparent")
        header.pack(fill="x", pady=(0, 32))

        # Logo + Title
        logo_title = ctk.CTkFrame(header, fg_color="transparent")
        logo_title.pack()

        ctk.CTkLabel(
            logo_title,
            text="▲",
            font=("Inter", 32, "bold"),
            text_color=colors.accent.value,
        ).pack(side="left", padx=(0, 12))

        ctk.CTkLabel(
            logo_title,
            text="DIALux IFC Bridge",
            font=("Inter", 24, "bold"),
            text_color=colors.text.value,
        ).pack(side="left")

        ctk.CTkLabel(
            header,
            text="Choose your workflow",
            font=("Inter", 14),
            text_color=colors.textMuted.value,
        ).pack(pady=(8, 0))

        # Two option cards
        cards_frame = ctk.CTkFrame(container, fg_color="transparent")
        cards_frame.pack(fill="both", expand=True, pady=16)
        cards_frame.grid_columnconfigure(0, weight=1)
        cards_frame.grid_columnconfigure(1, weight=1)

        # IFC Card (Primary)
        ifc_card = self._create_option_card(
            cards_frame,
            icon="📐",
            title="I have an IFC file",
            description=(
                "Full BIM translation:\n"
                "• Spaces, storeys, lighting\n"
                "• Native DIALux carriers\n"
                "• Daylight & energy analysis"
            ),
            primary=True,
            on_click=self.on_ifc_selected,
        )
        ifc_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        # CAD Card (Fallback)
        cad_card = self._create_option_card(
            cards_frame,
            icon="📐",
            title="I only have a CAD plan (DWG/DXF)",
            description=(
                "Quick fallback path:\n"
                "• Room boundaries & building shell\n"
                "• Floor slab & height settings\n"
                "• No IFC semantics, no lighting calc"
            ),
            primary=False,
            on_click=self.on_cad_selected,
        )
        cad_card.grid(row=0, column=1, sticky="nsew", padx=(12, 0))

        # Environment check button
        env_btn = GhostButton(
            container,
            text=f"{Icons.SETTINGS}  Check Environment",
            command=self.on_environment_check,
            width=200,
        )
        env_btn.pack(pady=(24, 0))

        # DXF note
        ctk.CTkLabel(
            container,
            text="DXF opens directly. DWG requires AutoCAD Core Console.",
            font=("Inter", 11),
            text_color=colors.textMuted.value,
        ).pack(pady=(16, 0))

    def _create_option_card(
        self,
        master: any,
        icon: str,
        title: str,
        description: str,
        primary: bool,
        on_click: Callable[[], None],
    ) -> TokenCard:
        effective = self._theme._get_effective_mode()
        colors = self._theme._tokens["colors"].modes[effective]

        card = TokenCard(master, elevated=True, padded=True)
        card.pack_propagate(False)
        card.bind("<Button-1>", lambda e: on_click())
        card.configure(cursor="hand2")

        # Icon
        ctk.CTkLabel(
            card,
            text=icon,
            font=("Inter", 32),
            text_color=colors.accent.value if primary else colors.textMuted.value,
        ).pack(pady=(16, 8))

        # Title
        ctk.CTkLabel(
            card,
            text=title,
            font=("Inter", 16, "bold"),
            text_color=colors.text.value,
            wraplength=280,
            justify="center",
        ).pack(pady=(0, 8))

        # Description
        ctk.CTkLabel(
            card,
            text=description,
            font=("Inter", 12),
            text_color=colors.textMuted.value,
            wraplength=280,
            justify="center",
        ).pack(pady=(0, 16))

        # Action button
        btn_class = PrimaryButton if primary else SecondaryButton
        btn = btn_class(
            card,
            text="Start " + ("IFC Workflow" if primary else "CAD Workflow"),
            command=on_click,
            width=240,
        )
        btn.pack(pady=(0, 16))

        # Make whole card clickable
        for widget in [card] + card.winfo_children():
            widget.bind("<Button-1>", lambda e: on_click())

        return card