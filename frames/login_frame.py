import threading
import customtkinter as ctk
from popup_keyboard import open_ctk_keyboard
from api_client import login_account


class LoginFrame(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="#d9d9d9", corner_radius=0)
        self.controller = controller
        self._build_ui()

    def tkraise(self, *args, **kwargs):
        super().tkraise(*args, **kwargs)
        self.password_entry.delete(0, "end")
        self.status_label.configure(text="", text_color="#cc0000")
        self.btn_login.configure(state="normal", text="Log In")

    def _build_ui(self):
        # Top compact header bar
        header = ctk.CTkFrame(self, fg_color="#3a3c42", height=54, corner_radius=0)
        header.pack(fill="x")
        header.pack_propagate(False)

        ctk.CTkLabel(
            header,
            text="SPADE Device Login",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color="#ffffff",
        ).pack(side="left", padx=24)

        ctk.CTkLabel(
            header,
            text="Tap field or ⌨ to type",
            font=ctk.CTkFont(size=14),
            text_color="#cccccc",
        ).pack(side="right", padx=24)

        # Full-width form body
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=48, pady=18)

        # Username row
        user_row = ctk.CTkFrame(body, fg_color="transparent")
        user_row.pack(fill="x", pady=6)

        self.username_entry = ctk.CTkEntry(
            user_row,
            placeholder_text="Username",
            height=48,
            font=ctk.CTkFont(size=18),
        )
        self.username_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.username_entry.bind(
            "<Button-1>",
            lambda e: open_ctk_keyboard(self, self.username_entry),
        )

        ctk.CTkButton(
            user_row,
            text="⌨",
            width=56,
            height=48,
            font=ctk.CTkFont(size=22),
            fg_color="#3a3c42",
            command=lambda: open_ctk_keyboard(self, self.username_entry),
        ).pack(side="left")

        # Password row
        pass_row = ctk.CTkFrame(body, fg_color="transparent")
        pass_row.pack(fill="x", pady=6)

        self.password_entry = ctk.CTkEntry(
            pass_row,
            placeholder_text="Password",
            show="•",
            height=48,
            font=ctk.CTkFont(size=18),
        )
        self.password_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.password_entry.bind(
            "<Button-1>",
            lambda e: open_ctk_keyboard(self, self.password_entry, is_password=True),
        )

        ctk.CTkButton(
            pass_row,
            text="⌨",
            width=56,
            height=48,
            font=ctk.CTkFont(size=22),
            fg_color="#3a3c42",
            command=lambda: open_ctk_keyboard(self, self.password_entry, is_password=True),
        ).pack(side="left")

        self.status_label = ctk.CTkLabel(
            body, text="", font=ctk.CTkFont(size=14, weight="bold"), text_color="#cc0000"
        )
        self.status_label.pack(pady=(4, 4))

        # Action row: Log In + Sign Up side-by-side to save vertical space
        btn_row = ctk.CTkFrame(body, fg_color="transparent")
        btn_row.pack(fill="x", pady=(6, 0))
        btn_row.grid_columnconfigure((0, 1), weight=1)

        self.btn_login = ctk.CTkButton(
            btn_row,
            text="Log In",
            height=52,
            font=ctk.CTkFont(size=20, weight="bold"),
            fg_color="#1ba345",
            hover_color="#148236",
            command=self._handle_login,
        )
        self.btn_login.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        ctk.CTkButton(
            btn_row,
            text="Sign Up",
            height=52,
            font=ctk.CTkFont(size=20, weight="bold"),
            fg_color="#ffffff",
            text_color="#2b3036",
            border_width=2,
            border_color="#3a3c42",
            hover_color="#f0f0f0",
            command=lambda: self.controller.show_frame("SignUpFrame"),
        ).grid(row=0, column=1, sticky="ew", padx=(8, 0))

    def _handle_login(self):
        username = self.username_entry.get().strip().lower()
        password = self.password_entry.get()

        if not username or not password:
            self.status_label.configure(
                text="Please enter username and password.", text_color="#cc0000"
            )
            return

        if getattr(self.controller, "_active_keyboard", None):
            try:
                self.controller._active_keyboard.destroy()
            except Exception:
                pass
            self.controller._active_keyboard = None

        self.btn_login.configure(state="disabled", text="Connecting...")
        self.status_label.configure(text="Verifying account...", text_color="#3a3c42")
        threading.Thread(
            target=self._login_worker, args=(username, password), daemon=True
        ).start()

    def _login_worker(self, username, password):
        ok, result = login_account(username, password)
        self.after(0, lambda: self._on_login_complete(ok, result))

    def _on_login_complete(self, ok, result):
        self.btn_login.configure(state="normal", text="Log In")
        if not ok:
            self.status_label.configure(text=result, text_color="#cc0000")
            return

        self.status_label.configure(text="")
        self.controller.set_logged_in_user(result["username"])
        self.controller.current_user_id = result["user_id"]
        self.controller.access_token = result["access_token"]
        self.controller.refresh_token = result["refresh_token"]
        self.controller.show_frame("MainMenuFrame")