import threading
import customtkinter as ctk
from frames.base_frame import BaseSpadeFrame
from db_helper import get_user_details, get_user_auto_sync, set_user_auto_sync
from api_client import sync_all_data


class SettingsFrame(BaseSpadeFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)
        self.auto_sync_enabled = False
        self._build_main_area()

    def tkraise(self, *args, **kwargs):
        super().tkraise(*args, **kwargs)
        self._hide_delete_modal()
        self._hide_account_modal()
        self._load_user_auto_sync_state()

    def _load_user_auto_sync_state(self):
        """Loads the saved Auto Sync state for the currently logged-in user."""
        user_id = getattr(self.controller, "current_user_id", None)
        username = getattr(self.controller, "current_user", None)
        saved_state = get_user_auto_sync(user_id=user_id, username=username)

        self.auto_sync_enabled = saved_state
        self.controller.auto_sync_enabled = saved_state
        self._apply_toggle_visuals(saved_state)

    def _build_main_area(self):
        self.main_area = ctk.CTkFrame(self, fg_color="transparent")
        self.main_area.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)
        self.main_area.grid_columnconfigure(0, weight=1)
        self.main_area.grid_rowconfigure(1, weight=1)

        self.top_bar = ctk.CTkFrame(self.main_area, fg_color="transparent")
        self.top_bar.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        self.top_bar.grid_columnconfigure(1, weight=1)

        ctk.CTkButton(
            self.top_bar,
            text="← Back",
            width=84,
            height=32,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#1ba345",
            hover_color="#148236",
            command=lambda: self.controller.show_frame("MainMenuFrame"),
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            self.top_bar,
            text="Settings",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="#000000",
        ).grid(row=0, column=1, padx=(0, 84))

        self.scroll_menu = ctk.CTkScrollableFrame(
            self.main_area, fg_color="#ffffff", corner_radius=10
        )
        self.scroll_menu.grid(row=1, column=0, sticky="nsew")
        self.scroll_menu.grid_columnconfigure(0, weight=1)

        self._build_settings_content()

    def _build_settings_content(self):
        # Account
        ctk.CTkLabel(
            self.scroll_menu,
            text="ACCOUNT",
            text_color="#000000",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(anchor="w", padx=12, pady=(10, 0))
        ctk.CTkLabel(
            self.scroll_menu,
            text="View operator profile or log out of this device",
            text_color="#555555",
            font=ctk.CTkFont(size=11),
        ).pack(anchor="w", padx=12, pady=(0, 6))

        self.btn_account = ctk.CTkButton(
            self.scroll_menu,
            text="Account Details & Log Out  →",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#000000",
            fg_color="#f5f5f5",
            hover_color="#e8e8e8",
            height=36,
            corner_radius=8,
            anchor="w",
            command=self._show_account_modal,
        )
        self.btn_account.pack(fill="x", padx=12, pady=(2, 8))

        ctk.CTkFrame(self.scroll_menu, height=2, fg_color="#e0e0e0").pack(
            fill="x", padx=12, pady=8
        )

        # Analysis Preferences
        ctk.CTkLabel(
            self.scroll_menu,
            text="ANALYSIS PREFERENCES",
            text_color="#000000",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(anchor="w", padx=12, pady=(2, 4))

        manual_sync_row = ctk.CTkFrame(self.scroll_menu, fg_color="transparent")
        manual_sync_row.pack(fill="x", padx=12, pady=4)

        ctk.CTkLabel(
            manual_sync_row,
            text="Manual Sync",
            text_color="#000000",
            font=ctk.CTkFont(size=12),
        ).pack(side="left")

        self.btn_manual_sync = ctk.CTkButton(
            manual_sync_row,
            text="Sync records",
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#1ba345",
            hover_color="#148236",
            width=120,
            height=32,
            corner_radius=8,
            command=self._trigger_manual_sync,
        )
        self.btn_manual_sync.pack(side="right")

        auto_sync_row = ctk.CTkFrame(self.scroll_menu, fg_color="transparent")
        auto_sync_row.pack(fill="x", padx=12, pady=4)

        ctk.CTkLabel(
            auto_sync_row,
            text="Auto Sync",
            text_color="#000000",
            font=ctk.CTkFont(size=12),
        ).pack(side="left")

        toggle_frame = ctk.CTkFrame(auto_sync_row, fg_color="transparent")
        toggle_frame.pack(side="right")

        self.btn_toggle_off = ctk.CTkButton(
            toggle_frame,
            text="Off",
            font=ctk.CTkFont(size=12, weight="bold"),
            width=50,
            height=32,
            corner_radius=8,
            command=lambda: self._on_toggle_auto_sync(False),
        )
        self.btn_toggle_off.pack(side="left", padx=2)

        self.btn_toggle_on = ctk.CTkButton(
            toggle_frame,
            text="On",
            font=ctk.CTkFont(size=12, weight="bold"),
            width=50,
            height=32,
            corner_radius=8,
            command=lambda: self._on_toggle_auto_sync(True),
        )
        self.btn_toggle_on.pack(side="left", padx=2)

        self._apply_toggle_visuals(self.auto_sync_enabled)
        ctk.CTkFrame(self.scroll_menu, height=2, fg_color="#e0e0e0").pack(
            fill="x", padx=12, pady=8
        )

        # Hardware Calibration
        ctk.CTkLabel(
            self.scroll_menu,
            text="HARDWARE CALIBRATION",
            text_color="#000000",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(anchor="w", padx=12, pady=(2, 0))
        ctk.CTkLabel(
            self.scroll_menu,
            text="Calibrate and configure system sensors",
            text_color="#555555",
            font=ctk.CTkFont(size=11),
        ).pack(anchor="w", padx=12, pady=(0, 6))

        ctk.CTkButton(
            self.scroll_menu,
            text="Calibrate Sensors",
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#1ba345",
            hover_color="#148236",
            height=36,
            corner_radius=8,
            command=lambda: self.controller.show_frame("CalibrationFrame"),
        ).pack(fill="x", padx=12, pady=(4, 8))

        ctk.CTkFrame(self.scroll_menu, height=2, fg_color="#e0e0e0").pack(
            fill="x", padx=12, pady=8
        )

        # Data Management
        ctk.CTkLabel(
            self.scroll_menu,
            text="DATA MANAGEMENT",
            text_color="#000000",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(anchor="w", padx=12, pady=(2, 0))
        ctk.CTkLabel(
            self.scroll_menu,
            text="Manage your stored soil test records",
            text_color="#555555",
            font=ctk.CTkFont(size=11),
        ).pack(anchor="w", padx=12, pady=(0, 6))

        ctk.CTkButton(
            self.scroll_menu,
            text="Clear All Data",
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#1ba345",
            hover_color="#148236",
            height=36,
            corner_radius=8,
            command=self._show_delete_modal,
        ).pack(fill="x", padx=12, pady=(4, 8))

        ctk.CTkFrame(self.scroll_menu, height=2, fg_color="#e0e0e0").pack(
            fill="x", padx=12, pady=8
        )

        # Data Export
        ctk.CTkLabel(
            self.scroll_menu,
            text="DATA EXPORT",
            text_color="#000000",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(anchor="w", padx=12, pady=(2, 0))
        ctk.CTkLabel(
            self.scroll_menu,
            text="Export your records to a CSV file",
            text_color="#555555",
            font=ctk.CTkFont(size=11),
        ).pack(anchor="w", padx=12, pady=(0, 6))

        self.btn_export_data = ctk.CTkButton(
            self.scroll_menu,
            text="Export Data (CSV)",
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#1ba345",
            hover_color="#148236",
            height=36,
            corner_radius=8,
            command=self._trigger_export_data,
        )
        self.btn_export_data.pack(fill="x", padx=12, pady=(4, 8))

        ctk.CTkFrame(self.scroll_menu, height=2, fg_color="#e0e0e0").pack(
            fill="x", padx=12, pady=8
        )

        # App Info
        ctk.CTkLabel(
            self.scroll_menu,
            text="APP INFO",
            text_color="#000000",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(anchor="w", padx=12, pady=(2, 4))
        self.btn_help = ctk.CTkButton(
            self.scroll_menu,
            text="Help & Guide  →",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#000000",
            fg_color="#f5f5f5",
            hover_color="#e8e8e8",
            height=36,
            corner_radius=8,
            anchor="w",
            command=self._open_help_guide,
        )
        self.btn_help.pack(fill="x", padx=12, pady=(0, 14))

    # Account Modal Logic -----------------------------------------------
    def _show_account_modal(self):
        self._hide_account_modal()

        username = getattr(self.controller, "current_user", None) or "Offline Operator"
        user_row = get_user_details(username)
        has_token = bool(getattr(self.controller, "access_token", None))

        if user_row:
            _, uname, email, role, joined, _ = user_row
            joined_str = (joined or "N/A")[:10]
            details_text = (
                f"Username:    {uname}\n"
                f"Email:           {email or 'Not set'}\n"
                f"Role:             {(role or 'Operator').title()}\n"
                f"Joined:         {joined_str}\n"
                f"Cloud Sync:  {'Connected (JWT Active)' if has_token else 'Offline Mode'}"
            )
        else:
            details_text = (
                f"Username:    {username}\n"
                f"Email:           Not linked\n"
                f"Role:             Operator\n"
                f"Cloud Sync:  {'Connected (JWT Active)' if has_token else 'Offline Mode'}"
            )

        self.account_blocker = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        self.account_blocker.place(relx=0, rely=0, relwidth=1, relheight=1)

        self.account_modal = ctk.CTkFrame(
            self.account_blocker,
            fg_color="#ffffff",
            corner_radius=12,
            border_width=2,
            border_color="#cccccc",
        )
        self.account_modal.place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(
            self.account_modal,
            text="Account Details",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="#000000",
        ).pack(pady=(14, 6), padx=24)

        ctk.CTkLabel(
            self.account_modal,
            text=details_text,
            font=ctk.CTkFont(size=12),
            text_color="#333333",
            justify="left",
        ).pack(pady=(0, 14), padx=24)

        btn_frame = ctk.CTkFrame(self.account_modal, fg_color="transparent")
        btn_frame.pack(pady=(0, 14), padx=20, fill="x")
        btn_frame.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkButton(
            btn_frame,
            text="Close",
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#ffffff",
            text_color="#000000",
            border_width=2,
            border_color="#555555",
            height=36,
            corner_radius=8,
            hover_color="#f0f0f0",
            command=self._hide_account_modal,
        ).grid(row=0, column=0, padx=(0, 6), sticky="ew")

        ctk.CTkButton(
            btn_frame,
            text="Log Out",
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#ff0000",
            text_color="#ffffff",
            hover_color="#cc0000",
            height=36,
            corner_radius=8,
            command=self._execute_logout,
        ).grid(row=0, column=1, padx=(6, 0), sticky="ew")

        self.update_idletasks()

    def _hide_account_modal(self):
        if hasattr(self, "account_blocker") and self.account_blocker is not None:
            try:
                self.account_blocker.destroy()
            except Exception:
                pass
            self.account_blocker = None
            self.update_idletasks()

    def _execute_logout(self):
        self._hide_account_modal()
        if hasattr(self.controller, "logout_user"):
            self.controller.logout_user()
        else:
            self.controller.current_user = None
            self.controller.show_frame("LoginFrame")

    # Delete Modal Logic ------------------------------------------------
    def _show_delete_modal(self):
        self.modal_blocker = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        self.modal_blocker.place(relx=0, rely=0, relwidth=1, relheight=1)

        self.modal = ctk.CTkFrame(
            self.modal_blocker,
            fg_color="#ffffff",
            corner_radius=12,
            border_width=2,
            border_color="#cccccc",
        )
        self.modal.place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(
            self.modal,
            text="Delete Past Records",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="#000000",
        ).pack(pady=(16, 8), padx=24)
        ctk.CTkLabel(
            self.modal,
            text="Are you sure you want to delete all past\nsoil test records?",
            font=ctk.CTkFont(size=12),
            text_color="#333333",
        ).pack(pady=(0, 16), padx=24)

        btn_frame = ctk.CTkFrame(self.modal, fg_color="transparent")
        btn_frame.pack(pady=(0, 16), padx=20, fill="x")
        btn_frame.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkButton(
            btn_frame,
            text="Cancel",
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#ffffff",
            text_color="#000000",
            border_width=2,
            border_color="#555555",
            height=36,
            corner_radius=8,
            hover_color="#f0f0f0",
            command=self._hide_delete_modal,
        ).grid(row=0, column=0, padx=(0, 6), sticky="ew")

        ctk.CTkButton(
            btn_frame,
            text="Clear Data",
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#ff0000",
            text_color="#ffffff",
            hover_color="#cc0000",
            height=36,
            corner_radius=8,
            command=self._execute_clear_data,
        ).grid(row=0, column=1, padx=(6, 0), sticky="ew")

        self.update_idletasks()

    def _hide_delete_modal(self):
        if hasattr(self, "modal_blocker") and self.modal_blocker is not None:
            try:
                self.modal_blocker.destroy()
            except Exception:
                pass
            self.modal_blocker = None
            self.update_idletasks()

    def _execute_clear_data(self):
        print("Executing Database WIPE...")
        self._hide_delete_modal()

    # Button Functions ----------------------------------------------------------------
    def _trigger_manual_sync(self):
        self.btn_manual_sync.configure(state="disabled", fg_color="#0d5221", text="Syncing...")
        self.update_idletasks()
        threading.Thread(target=self._manual_sync_worker, daemon=True).start()

    def _manual_sync_worker(self):
        _, _, _, msg = sync_all_data(self.controller)
        self.after(0, lambda: self._finish_manual_sync(msg))

    def _finish_manual_sync(self, msg):
        self.btn_manual_sync.configure(state="normal", text=msg)
        self.after(2200, self._reset_manual_sync)

    def _reset_manual_sync(self):
        self.btn_manual_sync.configure(fg_color="#1ba345", text="Sync records")
        self.update_idletasks()

    def _trigger_export_data(self):
        self.btn_export_data.configure(fg_color="#0d5221", text="Exporting...")
        self.update_idletasks()
        self.after(1500, self._reset_export_data)

    def _reset_export_data(self):
        self.btn_export_data.configure(fg_color="#1ba345", text="Export Data (CSV)")
        self.update_idletasks()

    def _on_toggle_auto_sync(self, state):
        """Updates Auto Sync, persists it for the active user, and syncs immediately if turned On."""
        self.auto_sync_enabled = bool(state)
        self.controller.auto_sync_enabled = self.auto_sync_enabled

        user_id = getattr(self.controller, "current_user_id", None)
        username = getattr(self.controller, "current_user", None)
        set_user_auto_sync(self.auto_sync_enabled, user_id=user_id, username=username)

        self._apply_toggle_visuals(self.auto_sync_enabled)

        if self.auto_sync_enabled and hasattr(self.controller, "trigger_auto_sync"):
            self.controller.trigger_auto_sync()

    def _apply_toggle_visuals(self, state):
        if state:
            self.btn_toggle_on.configure(
                fg_color="#1ba345", text_color="#ffffff", border_width=0
            )
            self.btn_toggle_off.configure(
                fg_color="#f0f0f0",
                text_color="#000000",
                border_width=1,
                border_color="#cccccc",
            )
        else:
            self.btn_toggle_on.configure(
                fg_color="#f0f0f0",
                text_color="#000000",
                border_width=1,
                border_color="#cccccc",
            )
            self.btn_toggle_off.configure(
                fg_color="#1ba345", text_color="#ffffff", border_width=0
            )
        self.update_idletasks()

    def _open_help_guide(self):
        print("Opening User Manual PDF or Window...")