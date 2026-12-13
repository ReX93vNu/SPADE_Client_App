import customtkinter as ctk
from frames.base_frame import BaseSpadeFrame
from db_helper import get_logged_fertilizers


class FertilizerSelectFrame(BaseSpadeFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)
        self._name_labels = []
        self._build_main_area()
        self.bind("<Configure>", self._update_wraplengths)

    def tkraise(self, *args, **kwargs):
        super().tkraise(*args, **kwargs)
        self._refresh_list()

    def _build_main_area(self):
        self.main_area = ctk.CTkFrame(self, fg_color="transparent")
        self.main_area.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)
        self.main_area.grid_rowconfigure(1, weight=1)
        self.main_area.grid_columnconfigure(0, weight=1)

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
            command=lambda: self.controller.show_frame("MainMenuFrame"),
        ).pack(side="left")

        ctk.CTkLabel(
            top_bar,
            text="Select Fertilizer",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="#1f2328",
        ).pack(side="left", padx=12)

        # White Card Container
        card = ctk.CTkFrame(self.main_area, fg_color="#ffffff", corner_radius=10)
        card.grid(row=1, column=0, sticky="nsew")
        card.grid_rowconfigure(0, weight=1)
        card.grid_columnconfigure(0, weight=1)

        self.scroll_list = ctk.CTkScrollableFrame(card, fg_color="transparent")
        self.scroll_list.grid(row=0, column=0, sticky="nsew", padx=6, pady=(6, 4))

        ctk.CTkButton(
            card,
            text="+ Log New Fertilizer",
            height=34,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#1ba345",
            hover_color="#148236",
            corner_radius=8,
            command=lambda: self.controller.show_frame("AddFertilizerFrame"),
        ).grid(row=1, column=0, sticky="ew", padx=10, pady=(4, 8))

    def _refresh_list(self):
        for widget in self.scroll_list.winfo_children():
            widget.destroy()
        self._name_labels.clear()

        user_id = getattr(self.controller, "current_user_id", None)
        fertilizers = get_logged_fertilizers(user_id=user_id)
        if not fertilizers:
            ctk.CTkLabel(
                self.scroll_list,
                text="No logged fertilizers yet.\nTap '+ Log New Fertilizer' below to add one.",
                font=ctk.CTkFont(size=12),
                text_color="#555555",
                justify="center",
            ).pack(pady=40)
        else:
            for fert_id, name, fert_type, source, _ in fertilizers:
                self._build_row(fert_id, name, fert_type, source)

        self.scroll_list._parent_canvas.yview_moveto(0.0)
        self.update_idletasks()
        self._update_wraplengths()

    def _build_row(self, fert_id, name, fert_type, source):
        row = ctk.CTkFrame(self.scroll_list, fg_color="#f1f3f5", corner_radius=8)
        row.pack(fill="x", padx=2, pady=3)

        ctk.CTkButton(
            row,
            text="Select ▶",
            width=74,
            height=28,
            font=ctk.CTkFont(size=11, weight="bold"),
            fg_color="#1ba345",
            hover_color="#148236",
            command=lambda fid=fert_id, fname=name: self._choose(fid, fname),
        ).pack(side="right", padx=8, pady=6)

        info = ctk.CTkFrame(row, fg_color="transparent")
        info.pack(side="left", fill="both", expand=True, padx=(8, 4), pady=5)

        name_lbl = ctk.CTkLabel(
            info,
            text=name,
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#000000",
            anchor="w",
            justify="left",
            wraplength=420,
        )
        name_lbl.pack(fill="x")
        self._name_labels.append(name_lbl)

        sub_lbl = ctk.CTkLabel(
            info,
            text=f"{fert_type} • {source}",
            font=ctk.CTkFont(size=10),
            text_color="#495057",
            anchor="w",
            justify="left",
            wraplength=420,
        )
        sub_lbl.pack(fill="x")
        self._name_labels.append(sub_lbl)

    def _update_wraplengths(self, event=None):
        total_w = self.scroll_list.winfo_width()
        if total_w <= 1:
            total_w = 650
        available = max(180, total_w - 135)
        for lbl in self._name_labels:
            if lbl.winfo_exists():
                lbl.configure(wraplength=available)

    def _choose(self, fert_id, fert_name):
        self.controller.selected_fertilizer_id = fert_id
        self.controller.selected_fertilizer_name = fert_name
        self.controller.show_frame("StartFrame")