from datetime import datetime
import threading
import requests
from PIL import Image, ImageDraw
import customtkinter as ctk

from frames.base_frame import BaseSpadeFrame
from db_helper import (
    get_all_test_records,
    delete_test_record,
    get_unsynced_data,
    mark_fertilizer_synced,
    mark_record_synced,
)

API_BASE_URL = "https://spade-backend-ziuf.onrender.com/api"

GREEN = "#14a852"
GREEN_HOVER = "#108a43"
GREEN_BG = "#d8f3e2"
RED = "#f01e1e"
RED_HOVER = "#c91818"
RED_BG = "#fadbd8"
YELLOW = "#f5c518"
TRACK_GRAY = "#e2e6ea"


class HistoryFrame(BaseSpadeFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)
        self.selected_record_id = None
        self.current_view = "list"

        self._create_status_icons()
        self._build_ui()

    def tkraise(self, *args, **kwargs):
        super().tkraise(*args, **kwargs)
        self._show_list_view()
        self.load_records()

    # --- Crisp Supersampled Icons (Green Leaf & Red Warning Triangle) ---

    def _create_status_icons(self):
        # 1. Green Leaf Icon (26x26)
        size = 104
        leaf_img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(leaf_img)
        draw.pieslice([12, 16, 92, 92], start=180, end=360, fill=GREEN)
        draw.pieslice([12, 12, 92, 88], start=0, end=180, fill=GREEN)
        draw.polygon([(14, 78), (38, 34), (88, 16), (72, 68)], fill=GREEN)
        draw.line([(20, 82), (76, 28)], fill="#ffffff", width=5)
        self.icon_leaf = ctk.CTkImage(
            light_image=leaf_img.resize((26, 26), Image.LANCZOS), size=(26, 26)
        )

        # 2. Red Warning Triangle Icon with '!' (26x26)
        warn_img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        wdraw = ImageDraw.Draw(warn_img)
        wdraw.polygon([(52, 10), (96, 90), (8, 90)], fill=RED)
        wdraw.rounded_rectangle([47, 36, 57, 65], radius=4, fill="#ffffff")
        wdraw.ellipse([46, 72, 58, 84], fill="#ffffff")
        self.icon_warn = ctk.CTkImage(
            light_image=warn_img.resize((26, 26), Image.LANCZOS), size=(26, 26)
        )

    # --- UI Construction ---

    def _build_ui(self):
        self.main_area = ctk.CTkFrame(self, fg_color="transparent")
        self.main_area.grid(row=0, column=1, sticky="nsew", padx=8, pady=8)
        self.main_area.grid_rowconfigure(1, weight=1)
        self.main_area.grid_columnconfigure(0, weight=1)

        # Top Bar (3-column layout keeps title centered)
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
            width=72,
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

        # 1. Status Header Row
        status_row = ctk.CTkFrame(self.report_card, fg_color="transparent")
        status_row.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 4))

        self.lbl_rep_icon = ctk.CTkLabel(status_row, text="", image=self.icon_leaf)
        self.lbl_rep_icon.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(
            status_row,
            text="Status:",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#000000",
        ).pack(side="left")

        self.lbl_rep_status = ctk.CTkLabel(
            status_row,
            text="Optimal",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=GREEN,
        )
        self.lbl_rep_status.pack(side="left", padx=(5, 0))

        self.lbl_rep_sample = ctk.CTkLabel(
            status_row,
            text="",
            font=ctk.CTkFont(size=10),
            text_color="#6c757d",
            anchor="e",
        )
        self.lbl_rep_sample.pack(side="right")

        # Horizontal Divider
        ctk.CTkFrame(self.report_card, height=1, fg_color="#e5e7eb").grid(
            row=1, column=0, sticky="ew", padx=12
        )

        # 2. 2x2 Metrics Grid (pH, Nitrogen, Phosphorus, Potassium)
        metrics_grid = ctk.CTkFrame(self.report_card, fg_color="transparent")
        metrics_grid.grid(row=2, column=0, sticky="nsew", padx=12, pady=2)
        metrics_grid.grid_columnconfigure(0, weight=1, uniform="mcol")
        metrics_grid.grid_columnconfigure(2, weight=1, uniform="mcol")
        metrics_grid.grid_rowconfigure((0, 2), weight=1)

        # Vertical & Horizontal Grid Dividers
        ctk.CTkFrame(metrics_grid, width=1, fg_color="#e5e7eb").grid(
            row=0, column=1, rowspan=3, sticky="ns", padx=8, pady=4
        )
        ctk.CTkFrame(metrics_grid, height=1, fg_color="#e5e7eb").grid(
            row=1, column=0, columnspan=3, sticky="ew", pady=2
        )

        self.ph_val_lbl, self.ph_bar = self._create_metric_cell(metrics_grid, "pH Level:", 0, 0)
        self.n_val_lbl, self.n_bar = self._create_metric_cell(metrics_grid, "Nitrogen (N):", 0, 2)
        self.p_val_lbl, self.p_bar = self._create_metric_cell(metrics_grid, "Phosphorus (P):", 2, 0)
        self.k_val_lbl, self.k_bar = self._create_metric_cell(metrics_grid, "Potassium (K):", 2, 2)

        # 3. Recommendation Box at Bottom
        self.rec_box = ctk.CTkFrame(
            self.report_card, fg_color=GREEN_BG, corner_radius=8
        )
        self.rec_box.grid(row=3, column=0, sticky="ew", padx=12, pady=(4, 10))

        ctk.CTkLabel(
            self.rec_box,
            text="Recommendation",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#000000",
            anchor="w",
        ).pack(fill="x", padx=10, pady=(6, 1))

        self.lbl_rec_text = ctk.CTkLabel(
            self.rec_box,
            text="Fertilizer is optimal.",
            font=ctk.CTkFont(size=10),
            text_color="#1f2937",
            wraplength=365,
            justify="left",
            anchor="w",
        )
        self.lbl_rec_text.pack(fill="x", padx=10, pady=(0, 7))

    def _create_metric_cell(self, parent, title, row, col):
        cell = ctk.CTkFrame(parent, fg_color="transparent")
        cell.grid(row=row, column=col, sticky="nsew", pady=2)
        cell.grid_columnconfigure(0, weight=1)

        top = ctk.CTkFrame(cell, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew")

        ctk.CTkLabel(
            top,
            text=title,
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#111827",
            anchor="w",
        ).pack(side="left")

        bar = ctk.CTkProgressBar(
            top,
            width=46,
            height=9,
            corner_radius=4,
            fg_color=TRACK_GRAY,
            progress_color=GREEN,
        )
        bar.set(0.65)
        bar.pack(side="right", padx=(4, 0))

        val_lbl = ctk.CTkLabel(
            cell,
            text="",
            font=ctk.CTkFont(size=11),
            text_color="#374151",
            anchor="w",
        )
        val_lbl.grid(row=1, column=0, sticky="w", pady=(1, 0))

        return val_lbl, bar

    # --- Evaluation Rules for Status, Bars, and Recommendations ---

    def _evaluate_record(self, ph, n_val, p_val, k_val):
        # pH evaluation
        if ph < 5.5:
            ph_tag, ph_pct, ph_col = "Acidic", 0.25, RED
        elif ph > 7.5:
            ph_tag, ph_pct, ph_col = "Alkaline", 0.90, RED
        else:
            ph_tag, ph_pct, ph_col = "Neutral", 0.65, GREEN

        # Nitrogen evaluation (ppm)
        if n_val < 90:
            n_tag, n_pct, n_col = "Low", 0.30, YELLOW
        elif n_val > 130:
            n_tag, n_pct, n_col = "High", 0.85, GREEN
        else:
            n_tag, n_pct, n_col = "Optimal", 0.65, GREEN

        # Phosphorus evaluation (ppm)
        if p_val < 30:
            p_tag, p_pct, p_col = "Low", 0.30, YELLOW
        elif p_val > 60:
            p_tag, p_pct, p_col = "High", 0.85, GREEN
        else:
            p_tag, p_pct, p_col = "Optimal", 0.65, GREEN

        # Potassium evaluation (ppm)
        if k_val < 100:
            k_tag, k_pct, k_col = "Low", 0.30, YELLOW
        elif k_val <= 150:
            k_tag, k_pct, k_col = "Medium", 0.50, YELLOW
        else:
            k_tag, k_pct, k_col = "Optimal", 0.75, GREEN

        # Overall Status & Agronomic Recommendation
        if ph < 5.5:
            overall = "Acidic"
            is_good = False
            rec = (
                "Fertilizer is too acidic for most crops. Apply lime to raise pH "
                "and improve nutrient availability. Consult a local agronomist."
            )
        elif ph > 7.5:
            overall = "Alkaline"
            is_good = False
            rec = (
                "Fertilizer is too alkaline for most crops. Incorporate elemental sulfur "
                "or acidic organic matter to lower pH. Consult a local agronomist."
            )
        elif n_val < 90 or p_val < 30 or k_val < 100:
            overall = "Low Nutrient"
            is_good = False
            rec = (
                "One or more macronutrients (NPK) are below optimal levels. "
                "Enrich the compost batch before field application."
            )
        else:
            overall = "Optimal"
            is_good = True
            rec = "Fertilizer is optimal."

        return {
            "overall": overall,
            "is_good": is_good,
            "rec": rec,
            "ph": (f"{ph:.1f} ({ph_tag})", ph_pct, ph_col),
            "n": (f"{n_val:.0f} ppm ({n_tag})", n_pct, n_col),
            "p": (f"{p_val:.0f} ppm ({p_tag})", p_pct, p_col),
            "k": (f"{k_val:.0f} ppm ({k_tag})", k_pct, k_col),
        }

    def _format_date(self, ts_str):
        try:
            dt = datetime.fromisoformat(ts_str)
            return f"{dt.strftime('%B')} {dt.day}, {dt.year}"
        except ValueError:
            return ts_str[:10]

    # --- Data Loading & Card Rendering ---

    def load_records(self):
        for widget in self.list_container.winfo_children():
            widget.destroy()

        records = get_all_test_records()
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
        eval_data = self._evaluate_record(ph_val, n_val, p_val, k_val)
        accent = GREEN if eval_data["is_good"] else RED
        icon = self.icon_leaf if eval_data["is_good"] else self.icon_warn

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

        # Left Colored Status Bar
        strip = ctk.CTkFrame(card, width=10, fg_color=accent, corner_radius=6)
        strip.grid(row=0, column=0, sticky="ns", padx=(2, 6), pady=2)

        # Middle Date + Status Text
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

        lbl_stat = ctk.CTkLabel(
            text_box,
            text=f"Status: {eval_data['overall']}",
            font=ctk.CTkFont(size=10),
            text_color="#212529",
            anchor="w",
        )
        lbl_stat.pack(anchor="w")

        # Right Status Icon
        lbl_icon = ctk.CTkLabel(card, text="", image=icon)
        lbl_icon.grid(row=0, column=2, padx=(4, 10))

        # Make the entire card and child labels clickable
        for w in (card, strip, text_box, lbl_date, lbl_stat, lbl_icon):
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

        eval_data = self._evaluate_record(ph_val, n_val, p_val, k_val)
        is_good = eval_data["is_good"]

        # Update Header & Status Banner
        self.lbl_page_title.configure(text="Test Report")
        self.btn_right.configure(
            text="Delete",
            fg_color=RED,
            hover_color=RED_HOVER,
            command=self._delete_current_report,
        )

        self.lbl_rep_icon.configure(image=self.icon_leaf if is_good else self.icon_warn)
        self.lbl_rep_status.configure(
            text=eval_data["overall"],
            text_color=GREEN if is_good else RED,
        )
        self.lbl_rep_sample.configure(text=f"{fname} ({ftype[:14]})")

        # Update 2x2 Metrics & Progress Bars
        for (lbl, bar), (txt, pct, col) in (
            ((self.ph_val_lbl, self.ph_bar), eval_data["ph"]),
            ((self.n_val_lbl, self.n_bar), eval_data["n"]),
            ((self.p_val_lbl, self.p_bar), eval_data["p"]),
            ((self.k_val_lbl, self.k_bar), eval_data["k"]),
        ):
            lbl.configure(text=txt)
            bar.set(pct)
            bar.configure(progress_color=col)

        # Update Recommendation Box
        self.rec_box.configure(fg_color=GREEN_BG if is_good else RED_BG)
        self.lbl_rec_text.configure(text=eval_data["rec"])

        # Swap Containers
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

    # --- Background Cloud Sync ---

    def _start_sync(self):
        token = getattr(self.controller, "access_token", None)
        if not token:
            self.btn_right.configure(text="Offline")
            self.after(1500, lambda: self.btn_right.configure(text="☁ Sync"))
            return

        self.btn_right.configure(state="disabled", text="Syncing...")
        threading.Thread(target=self._sync_worker, args=(token,), daemon=True).start()

    def _sync_worker(self, token):
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        ferts, records = get_unsynced_data()
        synced = 0

        try:
            for fid, name, ftype, source in ferts:
                res = requests.post(
                    f"{API_BASE_URL}/fertilizers/",
                    json={
                        "fertilizer_id": fid,
                        "name": name,
                        "type": ftype,
                        "manufacturer_or_source": source,
                    },
                    headers=headers,
                    timeout=15,
                )
                if res.status_code in (200, 201):
                    mark_fertilizer_synced(fid)

            for rid, fid, n_val, p_val, k_val, ph_val in records:
                res = requests.post(
                    f"{API_BASE_URL}/test-records/",
                    json={
                        "record_id": rid,
                        "fertilizer": fid,
                        "nitrogen_value": n_val,
                        "phosphorus_value": p_val,
                        "potassium_value": k_val,
                        "ph_level": ph_val,
                    },
                    headers=headers,
                    timeout=15,
                )
                if res.status_code in (200, 201):
                    mark_record_synced(rid)
                    synced += 1
        except requests.RequestException:
            pass

        self.after(0, lambda: self._finish_sync(synced))

    def _finish_sync(self, synced):
        self.btn_right.configure(state="normal", text=f"Synced ({synced})" if synced else "☁ Sync")
        self.load_records()
        self.after(2000, lambda: self.btn_right.configure(text="☁ Sync"))