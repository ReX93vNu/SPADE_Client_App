import customtkinter as ctk
from frames.base_frame import BaseSpadeFrame
from db_helper import insert_fertilizer
from popup_keyboard import open_ctk_keyboard

ORGANIC_FERTILIZERS = [
    "Vermicompost (Worm Castings)",
    "Compost (Plant / Kitchen Waste)",
    "Bio-Organic Fertilizer (BOF)",
    "Bokashi Compost",
    "Aged Chicken Manure",
    "Aged Cow Manure",
    "Aged Goat Manure",
    "Bat Guano",
    "Fish Amino Acid (FAA)",
    "Fermented Plant Juice (FPJ)",
    "Fermented Fruit Juice (FFJ)",
    "Calcium Phosphate (CalPhos)",
    "Indigenous Microorganisms (IMO)",
    "Fish Emulsion",
    "Liquid Seaweed / Kelp Extract",
    "Bone Meal",
    "Blood Meal",
    "Fish Meal",
    "Green Manure (Legume Cover Crop)",
    "Alfalfa Meal",
    "Wood Ash",
    "Rock Phosphate",
    "Volcanic Rock Dust",
]


class AddFertilizerFrame(BaseSpadeFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)
        self.selected_type = ORGANIC_FERTILIZERS[0]
        self._build_main_area()
        self._build_type_picker_overlay()

    def tkraise(self, *args, **kwargs):
        super().tkraise(*args, **kwargs)
        self._close_type_picker()
        self.lbl_error.configure(text="")
        self.name_entry.delete(0, "end")
        self.source_entry.delete(0, "end")
        self.selected_type = ORGANIC_FERTILIZERS[0]
        self.btn_type.configure(text=f"{self.selected_type}  ▼")
        self.update_idletasks()

    def _build_main_area(self):
        self.main_area = ctk.CTkFrame(self, fg_color="transparent")
        self.main_area.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)
        self.main_area.grid_rowconfigure(1, weight=1)
        self.main_area.grid_columnconfigure(0, weight=1)

        # Top Bar
        top_bar = ctk.CTkFrame(self.main_area, fg_color="transparent")
        top_bar.grid(row=0, column=0, sticky="ew", pady=(0, 6))

        ctk.CTkButton(
            top_bar,
            text="← Back",
            width=80,
            height=32,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#c92a2a",
            hover_color="#a61e1e",
            command=lambda: self.controller.show_frame("FertilizerSelectFrame"),
        ).pack(side="left")

        ctk.CTkLabel(
            top_bar,
            text="Log New Fertilizer",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color="#000000",
        ).pack(side="left", padx=12)

        # White Form Card
        card = ctk.CTkFrame(self.main_area, fg_color="#ffffff", corner_radius=10)
        card.grid(row=1, column=0, sticky="nsew")
        card.grid_columnconfigure(1, weight=1)

        # Name
        ctk.CTkLabel(card, text="Name:", font=ctk.CTkFont(size=12, weight="bold"), text_color="#000000").grid(
            row=0, column=0, sticky="w", padx=10, pady=(12, 6)
        )
        self.name_entry = ctk.CTkEntry(
            card, placeholder_text="e.g., CDO Vermicast Batch A", height=28, font=ctk.CTkFont(size=11)
        )
        self.name_entry.grid(row=0, column=1, sticky="ew", padx=(0, 10), pady=(12, 6))

        # Type (Triggers Touch-Scrollable Picker Overlay, styled to match CTkEntry)
        ctk.CTkLabel(card, text="Type:", font=ctk.CTkFont(size=12, weight="bold"), text_color="#000000").grid(
            row=1, column=0, sticky="w", padx=10, pady=6
        )
        self.btn_type = ctk.CTkButton(
            card,
            text=f"{self.selected_type}  ▼",
            width=230,
            height=28,
            anchor="w",
            font=ctk.CTkFont(size=11, weight="bold"),
            fg_color="#343638",
            text_color="#ffffff",
            hover_color="#3f4246",
            border_width=2,
            border_color="#565b5e",
            corner_radius=6,
            command=self._open_type_picker,
        )
        self.btn_type.grid(row=1, column=1, sticky="ew", padx=(0, 10), pady=6)

        # Manufacturer / Source
        ctk.CTkLabel(card, text="Source:", font=ctk.CTkFont(size=12, weight="bold"), text_color="#000000").grid(
            row=2, column=0, sticky="w", padx=10, pady=6
        )
        self.source_entry = ctk.CTkEntry(
            card, placeholder_text="e.g., City Agri / Local Farm", height=28, font=ctk.CTkFont(size=11)
        )
        self.source_entry.grid(row=2, column=1, sticky="ew", padx=(0, 10), pady=6)

        # Validation Message
        self.lbl_error = ctk.CTkLabel(card, text="", font=ctk.CTkFont(size=10), text_color="#c92a2a")
        self.lbl_error.grid(row=3, column=0, columnspan=2, sticky="w", padx=10, pady=(2, 2))

        # Touch Keyboard Bindings
        self.name_entry.bind("<FocusIn>", lambda e: open_ctk_keyboard(self, self.name_entry))
        self.source_entry.bind("<FocusIn>", lambda e: open_ctk_keyboard(self, self.source_entry))

        # Save & Continue
        ctk.CTkButton(
            card,
            text="Save & Start Sensor Test ▶",
            height=34,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#1ba345",
            hover_color="#148236",
            corner_radius=8,
            command=self._save_and_continue,
        ).grid(row=4, column=0, columnspan=2, sticky="ew", padx=10, pady=(6, 10))

    def _build_type_picker_overlay(self):
        """Persistent scrollable modal overlay sized for 480x320 touchscreens."""
        self.picker_overlay = ctk.CTkFrame(
            self,
            width=456,
            height=296,
            fg_color="#ffffff",
            corner_radius=10,
            border_width=2,
            border_color="#1ba345",
        )
        self.picker_overlay.grid_propagate(False)
        self.picker_overlay.grid_rowconfigure(1, weight=1)
        self.picker_overlay.grid_columnconfigure(0, weight=1)

        # Modal Header
        modal_header = ctk.CTkFrame(self.picker_overlay, fg_color="transparent")
        modal_header.grid(row=0, column=0, sticky="ew", padx=10, pady=(8, 4))

        ctk.CTkLabel(
            modal_header,
            text="Select Fertilizer Type",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#000000",
        ).pack(side="left")

        ctk.CTkButton(
            modal_header,
            text="✕ Close",
            width=72,
            height=26,
            font=ctk.CTkFont(size=11, weight="bold"),
            fg_color="#c92a2a",
            hover_color="#a61e1e",
            command=self._close_type_picker,
        ).pack(side="right")

        # Scrollable Option List
        self.type_scroll = ctk.CTkScrollableFrame(self.picker_overlay, fg_color="transparent")
        self.type_scroll.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))

        for fert_type in ORGANIC_FERTILIZERS:
            ctk.CTkButton(
                self.type_scroll,
                text=fert_type,
                height=30,
                anchor="w",
                font=ctk.CTkFont(size=12),
                fg_color="#f1f3f5",
                text_color="#111111",
                hover_color="#d3f9d8",
                corner_radius=6,
                command=lambda t=fert_type: self._select_type(t),
            ).pack(fill="x", padx=4, pady=2)

    def _open_type_picker(self):
        # Hide popup keyboard if it was open from Name/Source
        if hasattr(self.controller, "_active_keyboard") and self.controller._active_keyboard is not None:
            try:
                self.controller._active_keyboard.destroy()
            except Exception:
                pass
            self.controller._active_keyboard = None

        self.type_scroll._parent_canvas.yview_moveto(0.0)
        self.picker_overlay.place(relx=0.5, rely=0.5, anchor="center")
        self.picker_overlay.lift()
        self.update_idletasks()

    def _close_type_picker(self):
        self.picker_overlay.place_forget()
        self.update_idletasks()

    def _select_type(self, fert_type):
        self.selected_type = fert_type
        self.btn_type.configure(text=f"{fert_type}  ▼")
        self._close_type_picker()

    def _save_and_continue(self):
        name = self.name_entry.get().strip()
        fert_type = self.selected_type.strip()
        source = self.source_entry.get().strip()

        if not name or not source:
            self.lbl_error.configure(text="Please enter both fertilizer Name and Manufacturer/Source.")
            return

        user_id = getattr(self.controller, "current_user_id", None)
        fert_id = insert_fertilizer(name, fert_type, source, user_id=user_id)
        self.controller.selected_fertilizer_id = fert_id
        self.controller.selected_fertilizer_name = name
        self.controller.show_frame("StartFrame")