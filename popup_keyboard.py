import customtkinter as ctk


def open_ctk_keyboard(parent, target_entry, is_password=False):
    root = parent.winfo_toplevel()

    # Destroy any existing keyboard panel so they never stack
    if hasattr(root, "_active_keyboard") and root._active_keyboard is not None:
        try:
            root._active_keyboard.destroy()
        except Exception:
            pass

    kb = ctk.CTkFrame(
        root,
        height=235,
        fg_color="#2b3036",
        corner_radius=0,
        border_width=2,
        border_color="#1ba345",
    )
    kb.pack_propagate(False)
    kb.place(relx=0, rely=1.0, relwidth=1.0, anchor="sw")
    root._active_keyboard = kb

    # Live preview bar at top of keyboard so you can see what you're typing even if field is lower
    top_bar = ctk.CTkFrame(kb, fg_color="#1f2328", height=34, corner_radius=0)
    top_bar.pack(fill="x", padx=4, pady=(4, 2))
    top_bar.pack_propagate(False)

    preview_var = ctk.StringVar(
        value="•" * len(target_entry.get()) if is_password else target_entry.get()
    )
    ctk.CTkLabel(
        top_bar,
        textvariable=preview_var,
        font=ctk.CTkFont(size=15, weight="bold"),
        text_color="#ffffff",
    ).pack(side="left", padx=12)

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
        row_frame.pack(pady=1)
        for key in row:
            ctk.CTkButton(
                row_frame,
                text=key,
                width=68,
                height=34,
                font=ctk.CTkFont(size=16, weight="bold"),
                fg_color="#3a3c42",
                hover_color="#4e5159",
                command=lambda k=key: type_char(k),
            ).pack(side="left", padx=2)

    actions = ctk.CTkFrame(kb, fg_color="transparent")
    actions.pack(pady=(3, 4))
    ctk.CTkButton(
        actions, text="Space", width=150, height=34, fg_color="#3a3c42", command=lambda: type_char(" ")
    ).pack(side="left", padx=4)
    ctk.CTkButton(
        actions, text="⌫ Del", width=130, height=34, fg_color="#3a3c42", command=backspace
    ).pack(side="left", padx=4)
    ctk.CTkButton(
        actions, text="Clear", width=110, height=34, fg_color="#3a3c42", command=clear_entry
    ).pack(side="left", padx=4)
    ctk.CTkButton(
        actions,
        text="Done",
        width=130,
        height=34,
        fg_color="#1ba345",
        hover_color="#148236",
        font=ctk.CTkFont(size=15, weight="bold"),
        command=close_kb,
    ).pack(side="left", padx=4)