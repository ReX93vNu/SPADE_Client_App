import customtkinter as ctk


def open_ctk_keyboard(parent, target_entry, is_password=False):
    root = parent.winfo_toplevel()
    root.update_idletasks()

    if hasattr(root, "_active_keyboard") and root._active_keyboard is not None:
        try:
            root._active_keyboard.destroy()
        except Exception:
            pass

    win_h = root.winfo_height()
    if win_h <= 1:
        win_h = 480

    kb_height = max(230, min(400, int(win_h * 0.84)))
    row_h = max(30, (kb_height - 36) // 6)
    key_font = ctk.CTkFont(size=15 if row_h >= 33 else 13, weight="bold")

    kb = ctk.CTkFrame(
        root,
        height=kb_height,
        fg_color="#2b3036",
        corner_radius=0,
        border_width=2,
        border_color="#1ba345",
    )
    kb.pack_propagate(False)
    kb.place(relx=0, rely=1.0, relwidth=1.0, anchor="sw")
    root._active_keyboard = kb

    top_bar = ctk.CTkFrame(kb, fg_color="#181c20", height=row_h, corner_radius=6)
    top_bar.pack(fill="x", padx=6, pady=(6, 3))
    top_bar.pack_propagate(False)

    field_tag = "PW: " if is_password else "UN: "
    preview_var = ctk.StringVar(value=f"{field_tag}{target_entry.get()}")
    ctk.CTkLabel(
        top_bar,
        textvariable=preview_var,
        font=key_font,
        text_color="#ffffff",
        anchor="w",
    ).pack(side="left", fill="x", expand=True, padx=10)

    uppercase = {"enabled": False}
    key_buttons = []

    def format_key(ch):
        if ch.isalpha():
            return ch.upper() if uppercase["enabled"] else ch.lower()
        return ch

    def refresh_preview():
        preview_var.set(f"{field_tag}{target_entry.get()}")

    def refresh_key_labels():
        for btn, base_ch in key_buttons:
            btn.configure(text=format_key(base_ch))
        shift_btn.configure(
            fg_color="#1ba345" if uppercase["enabled"] else "#3a3c42",
            hover_color="#148236" if uppercase["enabled"] else "#4e5159",
        )

    def toggle_uppercase():
        uppercase["enabled"] = not uppercase["enabled"]
        refresh_key_labels()

    def type_char(ch):
        target_entry.insert("end", format_key(ch))
        refresh_preview()

    def backspace():
        current = target_entry.get()
        if current:
            target_entry.delete(0, "end")
            target_entry.insert(0, current[:-1])
            refresh_preview()

    def clear_entry():
        target_entry.delete(0, "end")
        refresh_preview()

    def close_kb():
        root._active_keyboard = None
        kb.destroy()

    rows = [
        ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"],
        ["q", "w", "e", "r", "t", "y", "u", "i", "o", "p"],
        ["a", "s", "d", "f", "g", "h", "j", "k", "l", "_"],
        ["z", "x", "c", "v", "b", "n", "m", "@", ".", "-"],
    ]

    for row in rows:
        row_frame = ctk.CTkFrame(kb, fg_color="transparent")
        row_frame.pack(fill="x", padx=4, pady=1)
        for col_idx, key in enumerate(row):
            row_frame.grid_columnconfigure(col_idx, weight=1, uniform="keys")
            btn = ctk.CTkButton(
                row_frame,
                text=format_key(key),
                width=10,
                height=row_h,
                font=key_font,
                fg_color="#3a3c42",
                hover_color="#4e5159",
                command=lambda k=key: type_char(k),
            )
            btn.grid(row=0, column=col_idx, sticky="ew", padx=1)
            key_buttons.append((btn, key))

    actions = ctk.CTkFrame(kb, fg_color="transparent")
    actions.pack(fill="x", padx=4, pady=(2, 4))
    action_specs = [
        ("⇧ Shift", "#3a3c42", "#4e5159", toggle_uppercase, 2),
        ("Space", "#3a3c42", "#4e5159", lambda: type_char(" "), 3),
        ("⌫ Del", "#3a3c42", "#4e5159", backspace, 2),
        ("Clear", "#3a3c42", "#4e5159", clear_entry, 2),
        ("Done", "#1ba345", "#148236", close_kb, 2),
    ]
    for col_idx, (label, fg, hover, cmd, weight) in enumerate(action_specs):
        actions.grid_columnconfigure(col_idx, weight=weight)
        btn = ctk.CTkButton(
            actions,
            text=label,
            width=10,
            height=row_h,
            fg_color=fg,
            hover_color=hover,
            font=key_font,
            command=cmd,
        )
        btn.grid(row=0, column=col_idx, sticky="ew", padx=2)
        if label == "⇧ Shift":
            shift_btn = btn