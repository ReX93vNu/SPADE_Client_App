import customtkinter as ctk


def open_ctk_keyboard(parent, target_entry, is_password=False):
    root = parent.winfo_toplevel()
    root.update_idletasks()

    # Destroy any existing keyboard panel so they never stack
    if hasattr(root, "_active_keyboard") and root._active_keyboard is not None:
        try:
            root._active_keyboard.destroy()
        except Exception:
            pass

    win_h = root.winfo_height()
    if win_h <= 1:
        win_h = 480

    kb_height = max(185, min(215, int(win_h * 0.55)))
    row_h = max(24, (kb_height - 34) // 6)
    key_font = ctk.CTkFont(size=14 if row_h >= 28 else 12, weight="bold")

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

    # Live preview bar at top of keyboard
    top_bar = ctk.CTkFrame(kb, fg_color="#1f2328", height=row_h, corner_radius=0)
    top_bar.pack(fill="x", padx=4, pady=(4, 2))
    top_bar.pack_propagate(False)

    preview_var = ctk.StringVar(
        value="•" * len(target_entry.get()) if is_password else target_entry.get()
    )
    ctk.CTkLabel(
        top_bar,
        textvariable=preview_var,
        font=key_font,
        text_color="#ffffff",
    ).pack(side="left", padx=10)

    def refresh_preview():
        val = target_entry.get()
        preview_var.set("•" * len(val) if is_password else val)

    def type_char(ch):
        target_entry.insert("end", ch)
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
            ctk.CTkButton(
                row_frame,
                text=key,
                width=10,
                height=row_h,
                font=key_font,
                fg_color="#3a3c42",
                hover_color="#4e5159",
                command=lambda k=key: type_char(k),
            ).grid(row=0, column=col_idx, sticky="ew", padx=1)

    actions = ctk.CTkFrame(kb, fg_color="transparent")
    actions.pack(fill="x", padx=4, pady=(2, 4))
    action_specs = [
        ("Space", "#3a3c42", "#4e5159", lambda: type_char(" "), 3),
        ("⌫ Del", "#3a3c42", "#4e5159", backspace, 2),
        ("Clear", "#3a3c42", "#4e5159", clear_entry, 2),
        ("Done", "#1ba345", "#148236", close_kb, 2),
    ]
    for col_idx, (label, fg, hover, cmd, weight) in enumerate(action_specs):
        actions.grid_columnconfigure(col_idx, weight=weight)
        ctk.CTkButton(
            actions,
            text=label,
            width=10,
            height=row_h,
            fg_color=fg,
            hover_color=hover,
            font=key_font,
            command=cmd,
        ).grid(row=0, column=col_idx, sticky="ew", padx=2)