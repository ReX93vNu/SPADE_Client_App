from datetime import datetime
import threading
from PIL import Image, ImageDraw
import customtkinter as ctk

from frames.base_frame import BaseSpadeFrame
from db_helper import get_all_test_records, delete_test_record
from api_client import sync_all_data

GREEN = "#14a852"
GREEN_HOVER = "#108a43"
GREEN_BG = "#d8f3e2"
RED = "#f01e1e"
RED_HOVER = "#c91818"
DIVIDER_GRAY = "#cbd2d9"


class HistoryFrame(BaseSpadeFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)
        self.selected_record_id = None
        self.current_view = "list"

        self._create_leaf_icon()
        self._build_ui()

    def tkraise(self, *args, **kwargs):
        super().tkraise(*args, **kwargs)
        self._show_list_view()
        self.load_records()

    # --- Crisp Supersampled Green Leaf Icon ---

    def _create_leaf_icon(self):
        size = 112
        leaf_img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(leaf_img)
        draw.pieslice([12, 16, 100, 100], start=180, end=360, fill=GREEN)
        draw.pieslice([12, 12, 100, 96], start=0, end=180, fill=GREEN)
        draw.polygon([(14, 84), (40, 36), (96, 16), (78, 74)], fill=GREEN)
        draw.line([(20, 90), (82, 30)], fill="#ffffff", width=6)
        self.icon_leaf = ctk.CTkImage(
            light_image=leaf_img.resize((26, 26), Image.LANCZOS), size=(26, 26)
        )

    # --- UI Construction ---

    def _build_ui(self):
        self.main_area = ctk.CTkFrame(self, fg_color="transparent")
        self.main_area.grid(row=0, column=1, sticky="nsew", padx=8, pady=8)
        self.main_area.grid_rowconfigure(1, weight=1)
        self.main_area.grid_columnconfigure(0, weight=1)

        # Top Bar
        self.top_bar = ctk.CTkFrame(self.main_area, fg_color="transparent")
        self.top_bar.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        self.top_bar.grid_columnconfigure(1, weight=1)

        self.btn_back = ctk.CTkButton(
            self.top_bar,
            text="← Back",
            width=82,
            height=30,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color=GREEN,
            hover_color=GREEN_HOVER,
            text_color="#ffffff",
            corner_radius=6,
            command=self._on_back_pressed,
        )
        self.btn_back.grid(row=0, column=0, sticky="w")

        self.lbl_page_title = ctk.CTkLabel(
            self.top_bar,
            text="History",
            font=ctk.CTkFont(size=17, weight="bold"),
            text_color="#000000",
        )
        self.lbl_page_title.grid(row=0, column=1)

        self.btn_right = ctk.CTkButton(
            self.top_bar,
            text="☁ Sync",
            width=84,
            height=28,
            font=ctk.CTkFont(size=11, weight="bold"),
            fg_color="#3a3c42",
            hover_color="#2b2d32",
            text_color="#ffffff",
            corner_radius=6,
            command=self._start_sync,
        )
        self.btn_right.grid(row=0, column=2, sticky="e")

        # View 1: 2-Column Scrollable History Grid
        self.list_container = ctk.CTkScrollableFrame(
            self.main_area,
            fg_color="transparent",
            scrollbar_button_color="#9ea2a8",
        )
        self.list_container.grid(row=1, column=0, sticky="nsew")
        self.list_container.grid_columnconfigure((0, 1), weight=1, uniform="hist_col")

        # View 2: Test Report Detailed Card
        self._build_report_view()

    def _build_report_view(self):
        self.report_card = ctk.CTkFrame(
            self.main_area, fg_color="#ffffff", corner_radius=12
        )
        self.report_card.grid_columnconfigure(0, weight=1)
        self.report_card.grid_rowconfigure(2, weight=1)

        # 1. Name Header Row (replaces Status row)
        name_row = ctk.CTkFrame(self.report_card, fg_color="transparent")
        name_row.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 6))

        self.lbl_rep_icon = ctk.CTkLabel(name_row, text="", image=self.icon_leaf)
        self.lbl_rep_icon.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(
            name_row,
            text="Name:",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color="#000000",
        ).pack(side="left")

        self.lbl_rep_name = ctk.CTkLabel(
            name_row,
            text="",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=GREEN,
            anchor="w",
        )
        self.lbl_rep_name.pack(side="left", padx=(5, 0), fill="x", expand=True)

        # Horizontal Divider under Header
        ctk.CTkFrame(
            self.report_card, height=2, corner_radius=0, fg_color=DIVIDER_GRAY
        ).grid(row=1, column=0, sticky="ew", padx=12)

        # 2. 2x2 Numerical Metrics Grid (pH, Nitrogen, Phosphorus, Potassium)
        metrics_grid = ctk.CTkFrame(self.report_card, fg_color="transparent")
        metrics_grid.grid(row=2, column=0, sticky="nsew", padx=12, pady=(4, 4))
        metrics_grid.grid_columnconfigure(0, weight=1, uniform="mcol")
        metrics_grid.grid_columnconfigure(2, weight=1, uniform="mcol")
        metrics_grid.grid_rowconfigure((0, 2), weight=1, uniform="mrow")

        # Vertical Cross-Divider
        ctk.CTkFrame(
            metrics_grid, width=2, corner_radius=0, fg_color=DIVIDER_GRAY
        ).grid(row=0, column=1, rowspan=3, sticky="ns", padx=6, pady=2)

        # Horizontal Cross-Divider
        ctk.CTkFrame(
            metrics_grid, height=2, corner_radius=0, fg_color=DIVIDER_GRAY
        ).grid(row=1, column=0, columnspan=3, sticky="ew", pady=2)

        self.ph_val_lbl = self._create_metric_cell(metrics_grid, "pH Level:", 0, 0)
        self.n_val_lbl = self._create_metric_cell(metrics_grid, "Nitrogen (N):", 0, 2)
        self.p_val_lbl = self._create_metric_cell(metrics_grid, "Phosphorus (P):", 2, 0)
        self.k_val_lbl = self._create_metric_cell(metrics_grid, "Potassium (K):", 2, 2)

        # 3. Sample Details Bubble at Bottom (matches report layout without status text)
        self.info_box = ctk.CTkFrame(
            self.report_card, fg_color=GREEN_BG, corner_radius=8
        )
        self.info_box.grid(row=3, column=0, sticky="ew", padx=12, pady=(2, 8))

        self.lbl_sample_header = ctk.CTkLabel(
            self.info_box,
            text="Sample Details",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#000000",
            anchor="w",
        )
        self.lbl_sample_header.pack(fill="x", padx=10, pady=(4, 0))

        self.lbl_sample_meta = ctk.CTkLabel(
            self.info_box,
            text="",
            font=ctk.CTkFont(size=11),
            text_color="#1f2937",
            anchor="w",
        )
        self.lbl_sample_meta.pack(fill="x", padx=10, pady=(0, 5))

    def _create_metric_cell(self, parent, title, row, col):
        cell = ctk.CTkFrame(parent, fg_color="transparent")
        cell.grid(row=row, column=col, sticky="nsew", padx=2, pady=2)
        cell.grid_columnconfigure(0, weight=1)
        cell.grid_rowconfigure((0, 1), weight=1)

        ctk.CTkLabel(
            cell,
            text=title,
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#111827",
            anchor="w",
        ).grid(row=0, column=0, sticky="sw", pady=(0, 2))

        val_lbl = ctk.CTkLabel(
            cell,
            text="",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#374151",
            anchor="w",
        )
        val_lbl.grid(row=1, column=0, sticky="nw", pady=(1, 0))

        return val_lbl

    # --- Formatting Helpers ---

    def _format_date(self, ts_str):
        try:
            dt = datetime.fromisoformat(ts_str)
            return f"{dt.strftime('%B')} {dt.day}, {dt.year}"
        except ValueError:
            return ts_str[:10]

    def _format_datetime(self, ts_str):
        try:
            dt = datetime.fromisoformat(ts_str)
            return f"{dt.strftime('%B')} {dt.day}, {dt.year} • {dt.strftime('%I:%M %p').lstrip('0')}"
        except ValueError:
            return ts_str

    def _truncate_text(self, text, max_len=18):
        clean = (text or "Unknown Sample").strip()
        if len(clean) <= max_len:
            return clean
        return clean[: max_len - 1].rstrip() + "…"

    # --- Data Loading & Card Rendering ---

    def load_records(self):
        for widget in self.list_container.winfo_children():
            widget.destroy()

        user_id = getattr(self.controller, "current_user_id", None)
        records = get_all_test_records(user_id=user_id)
        if not records:
            lbl = ctk.CTkLabel(
                self.list_container,
                text="No test records logged yet.\nTap Start on the main menu to run a test.",
                font=ctk.CTkFont(size=12),
                text_color="#495057",
                justify="center",
            )
            lbl.grid(row=0, column=0, columnspan=2, pady=55)
        else:
            for idx, row in enumerate(records):
                r = idx // 2
                c = idx % 2
                self._build_history_card(row, r, c)

        self.list_container._parent_canvas.yview_moveto(0.0)
        self.update_idletasks()

    def _build_history_card(self, row, grid_row, grid_col):
        rec_id, fname, ftype, source, ts, ph_val, n_val, p_val, k_val, _ = row

        card = ctk.CTkFrame(
            self.list_container,
            height=66,
            fg_color="#ffffff",
            corner_radius=10,
            cursor="hand2",
        )
        card.grid(row=grid_row, column=grid_col, sticky="ew", padx=4, pady=4)
        card.grid_propagate(False)
        card.grid_columnconfigure(1, weight=1)
        card.grid_rowconfigure(0, weight=1)

        strip = ctk.CTkFrame(card, width=10, fg_color=GREEN, corner_radius=6)
        strip.grid(row=0, column=0, sticky="ns", padx=(2, 6), pady=2)

        text_box = ctk.CTkFrame(card, fg_color="transparent")
        text_box.grid(row=0, column=1, sticky="w", pady=6)

        lbl_date = ctk.CTkLabel(
            text_box,
            text=self._format_date(ts),
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#000000",
            anchor="w",
        )
        lbl_date.pack(anchor="w")

        lbl_name = ctk.CTkLabel(
            text_box,
            text=f"Name: {self._truncate_text(fname, max_len=18)}",
            font=ctk.CTkFont(size=10),
            text_color="#212529",
            anchor="w",
        )
        lbl_name.pack(anchor="w")

        lbl_icon = ctk.CTkLabel(card, text="", image=self.icon_leaf)
        lbl_icon.grid(row=0, column=2, padx=(4, 10))

        for w in (card, strip, text_box, lbl_date, lbl_name, lbl_icon):
            w.bind("<Button-1>", lambda e, r=row: self._open_report(r))

    # --- View Switching (History Grid <-> Test Report) ---

    def _show_list_view(self):
        self.current_view = "list"
        self.selected_record_id = None
        self.report_card.grid_remove()
        self.list_container.grid(row=1, column=0, sticky="nsew")

        self.lbl_page_title.configure(text="History")
        self.btn_right.configure(
            text="☁ Sync",
            fg_color="#3a3c42",
            hover_color="#2b2d32",
            command=self._start_sync,
        )
        self.update_idletasks()

    def _open_report(self, row):
        rec_id, fname, ftype, source, ts, ph_val, n_val, p_val, k_val, _ = row
        self.current_view = "report"
        self.selected_record_id = rec_id

        self.lbl_page_title.configure(text="Test Report")
        self.btn_right.configure(
            text="Delete",
            fg_color=RED,
            hover_color=RED_HOVER,
            command=self._delete_current_report,
        )

        # Header shows Name: <fertilizer name>
        self.lbl_rep_name.configure(text=self._truncate_text(fname, max_len=24))

        # Numerical results only (no status labels or bars)
        self.ph_val_lbl.configure(text=f"{ph_val:.2f}")
        self.n_val_lbl.configure(text=f"{n_val:.2f} ppm")
        self.p_val_lbl.configure(text=f"{p_val:.2f} ppm")
        self.k_val_lbl.configure(text=f"{k_val:.2f} ppm")

        # Neutral sample details at bottom
        self.lbl_sample_header.configure(
            text=f"Type: {ftype}  |  Source: {source}"
        )
        self.lbl_sample_meta.configure(
            text=f"Recorded: {self._format_datetime(ts)}"
        )

        self.list_container.grid_remove()
        self.report_card.grid(row=1, column=0, sticky="nsew")
        self.update_idletasks()

    def _on_back_pressed(self):
        if self.current_view == "report":
            self._show_list_view()
        else:
            self.controller.show_frame("MainMenuFrame")

    def _delete_current_report(self):
        if self.selected_record_id:
            delete_test_record(self.selected_record_id)
        self._show_list_view()
        self.load_records()

    # --- Background Two-Way Cloud Sync with Auto-Reconnect ---

    def _start_sync(self):
        self.btn_right.configure(state="disabled", text="Syncing...")
        threading.Thread(target=self._sync_worker, daemon=True).start()

    def _sync_worker(self):
        _, _, _, msg = sync_all_data(self.controller)
        self.after(0, lambda: self._finish_sync(msg))

    def _finish_sync(self, msg="☁ Sync"):
        self.btn_right.configure(state="normal", text=msg)
        self.load_records()
        self.after(2500, lambda: self.btn_right.configure(text="☁ Sync"))