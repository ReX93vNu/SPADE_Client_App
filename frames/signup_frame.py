import threading
import customtkinter as ctk
from popup_keyboard import open_ctk_keyboard
from api_client import register_account


class SignUpFrame(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="#d9d9d9", corner_radius=0)
        self.controller = controller
        self._build_ui()

    def tkraise(self, *args, **kwargs):
        super().tkraise(*args, **kwargs)
        self.username_entry.delete(0, "end")
        self.password_entry.delete(0, "end")
        self.confirm_entry.delete(0, "end")
        self.status_label.configure(text="", text_color="#cc0000")
        self.btn_signup.configure(state="normal", text="Create Account")

    def _build_ui(self):
        header = ctk.CTkFrame(self, fg_color="#3a3c42", height=54, corner_radius=0)
        header.pack(fill="x")
        header.pack_propagate(False)

        ctk.CTkLabel(
            header,
            text="Create SPADE Account",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color="#ffffff",
        ).pack(side="left", padx=24)

        ctk.CTkLabel(
            header,
            text="Tap field or ⌨ to type",
            font=ctk.CTkFont(size=14),
            text_color="#cccccc",
        ).pack(side="right", padx=24)

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=48, pady=(8, 14))

        self.username_entry = self._add_field(body, "Username")
        self.password_entry = self._add_field(body, "Password", is_password=True)
        self.confirm_entry = self._add_field(body, "Confirm Password", is_password=True)

        self.status_label = ctk.CTkLabel(
            body, text="", font=ctk.CTkFont(size=13, weight="bold"), text_color="#cc0000"
        )
        self.status_label.pack(pady=(2, 2))

        btn_row = ctk.CTkFrame(body, fg_color="transparent")
        btn_row.pack(fill="x", pady=(2, 6))
        btn_row.grid_columnconfigure((0, 1), weight=1)

        self.btn_signup = ctk.CTkButton(
            btn_row,
            text="Create Account",
            height=44,
            font=ctk.CTkFont(size=18, weight="bold"),
            fg_color="#1ba345",
            hover_color="#148236",
            command=self._handle_signup,
        )
        self.btn_signup.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        ctk.CTkButton(
            btn_row,
            text="← Back to Login",
            height=44,
            font=ctk.CTkFont(size=18, weight="bold"),
            fg_color="#ffffff",
            text_color="#2b3036",
            border_width=2,
            border_color="#3a3c42",
            hover_color="#f0f0f0",
            command=lambda: self.controller.show_frame("LoginFrame"),
        ).grid(row=0, column=1, sticky="ew", padx=(8, 0))

    def _add_field(self, parent, placeholder, is_password=False):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=3)

        entry = ctk.CTkEntry(
            row,
            placeholder_text=placeholder,
            show="•" if is_password else "",
            height=46,
            font=ctk.CTkFont(size=18),
        )
        entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        entry.bind(
            "<Button-1>",
            lambda e, ent=entry: open_ctk_keyboard(self, ent, is_password=is_password),
        )

        ctk.CTkButton(
            row,
            text="⌨",
            width=54,
            height=46,
            font=ctk.CTkFont(size=21),
            fg_color="#3a3c42",
            command=lambda ent=entry: open_ctk_keyboard(self, ent, is_password=is_password),
        ).pack(side="left")

        return entry

    def _handle_signup(self):
        username = self.username_entry.get().strip().lower()
        password = self.password_entry.get()
        confirm = self.confirm_entry.get()

        if not username or not password:
            self.status_label.configure(
                text="Please fill in all fields.", text_color="#cc0000"
            )
            return
        if password != confirm:
            self.status_label.configure(
                text="Passwords do not match.", text_color="#cc0000"
            )
            return

        if getattr(self.controller, "_active_keyboard", None):
            try:
                self.controller._active_keyboard.destroy()
            except Exception:
                pass
            self.controller._active_keyboard = None

        self.btn_signup.configure(state="disabled", text="Creating...")
        self.status_label.configure(text="Registering on server...", text_color="#3a3c42")
        threading.Thread(
            target=self._signup_worker, args=(username, password), daemon=True
        ).start()

    def _signup_worker(self, username, password):
        ok, result = register_account(username, password)
        self.after(0, lambda: self._on_signup_complete(ok, result))

    def _on_signup_complete(self, ok, result):
        self.btn_signup.configure(state="normal", text="Create Account")
        if not ok:
            self.status_label.configure(text=result, text_color="#cc0000")
            return

        self.status_label.configure(text="")
        self.controller.set_logged_in_user(result["username"])
        self.controller.current_user_id = result["user_id"]
        self.controller.access_token = result["access_token"]
        self.controller.refresh_token = result["refresh_token"]
        self.controller.show_frame("MainMenuFrame")