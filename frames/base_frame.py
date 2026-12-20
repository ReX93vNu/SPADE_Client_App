import customtkinter as ctk


class BaseSpadeFrame(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="#d9d9d9", corner_radius=0)
        self.controller = controller

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        self._build_sidebar()

    def _build_sidebar(self):
        self.sidebar = ctk.CTkFrame(self, width=58, corner_radius=0, fg_color="#3a3c42")
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        self.sidebar.grid_columnconfigure(0, weight=1)
        self.sidebar.grid_rowconfigure(2, weight=1)

        self.leaf_label = ctk.CTkLabel(
            self.sidebar,
            text="SP" if not self.controller.img_leaf else "",
            image=self.controller.img_leaf,
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#1ba345",
        )
        self.leaf_label.grid(row=0, column=0, pady=(12, 2))

        self.logo_text = ctk.CTkLabel(
            self.sidebar,
            text="SPADE",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#ffffff",
        )
        self.logo_text.grid(row=1, column=0)

        self.refresh_btn = ctk.CTkButton(
            self.sidebar,
            text="↻",
            width=38,
            height=30,
            font=ctk.CTkFont(size=18, weight="bold"),
            fg_color="#4b4e57",
            hover_color="#1ba345",
            text_color="#ffffff",
            corner_radius=8,
            command=self._handle_refresh,
        )
        self.refresh_btn.grid(row=3, column=0, pady=(0, 6), sticky="s")

        self.battery_label = ctk.CTkLabel(
            self.sidebar,
            text="--%",
            image=self.controller.img_battery,
            compound="top" if self.controller.img_battery else "center",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#b0b5bd",
            justify="center",
        )
        self.battery_label.grid(row=4, column=0, pady=(0, 10), sticky="s")

    def update_battery_display(self, percent, is_charging=False):
        if percent is None:
            text = "--%"
            color = "#b0b5bd"
        else:
            text = f"{percent}%\nCHG" if is_charging else f"{percent}%"
            if is_charging:
                color = "#2ecc71"
            elif percent <= 15:
                color = "#e74c3c"
            elif percent <= 25:
                color = "#f39c12"
            else:
                color = "#ffffff"

        self.battery_label.configure(text=text, text_color=color)

    def _handle_refresh(self):
        if hasattr(self.controller, "refresh_battery_status"):
            self.controller.refresh_battery_status()
        if hasattr(self.controller, "refresh_current_frame"):
            self.controller.refresh_current_frame()
        else:
            self.update_idletasks()
            self.update()