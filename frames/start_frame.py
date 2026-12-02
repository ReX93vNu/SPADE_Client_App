import customtkinter as ctk
from frames.base_frame import BaseSpadeFrame
from db_helper import get_connection, save_test_record


class StartFrame(BaseSpadeFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)

        # Test result storage
        self.results = {"pH": 0.0, "N": 0.0, "P": 0.0, "K": 0.0}
        self.calibrations = {}
        self.current_step = 1

        self._build_main_area()

    def tkraise(self, *args, **kwargs):
        super().tkraise(*args, **kwargs)
        self.current_step = 1
        self.results = {"pH": 0.0, "N": 0.0, "P": 0.0, "K": 0.0}

        fert_name = getattr(self.controller, "selected_fertilizer_name", "") or "None Selected"
        self.lbl_sample.configure(text=f"Sample: {fert_name}")

        self._load_calibrations()
        self._render_step()

    def _load_calibrations(self):
        """Pulls the most recent calibration slope and intercept for all sensors."""
        conn = get_connection()
        cursor = conn.cursor()

        sensors = ["pH", "Nitrogen-ISE", "Potassium-ISE", "Phosphorus-TCS3200"]
        for sensor in sensors:
            cursor.execute('''
                SELECT slope, intercept FROM CalibrationProfile 
                WHERE sensor_type = ? ORDER BY timestamp DESC LIMIT 1
            ''', (sensor,))
            row = cursor.fetchone()
            if row:
                self.calibrations[sensor] = {"slope": row[0], "intercept": row[1]}
            else:
                self.calibrations[sensor] = {"slope": 1.0, "intercept": 0.0}  # Fallback defaults

        conn.close()

    def _build_main_area(self):
        self.main_area = ctk.CTkFrame(self, fg_color="transparent")
        self.main_area.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)
        self.main_area.grid_rowconfigure(1, weight=1)
        self.main_area.grid_columnconfigure(0, weight=1)

        self.top_bar = ctk.CTkFrame(self.main_area, fg_color="transparent")
        self.top_bar.grid(row=0, column=0, sticky="ew", pady=(0, 6))

        ctk.CTkButton(
            self.top_bar,
            text="← Cancel Test",
            width=115,
            height=32,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#c92a2a",
            hover_color="#a61e1e",
            command=lambda: self.controller.show_frame("MainMenuFrame"),
        ).pack(side="left")

        self.lbl_sample = ctk.CTkLabel(
            self.top_bar,
            text="Sample: None Selected",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#1ba345",
            anchor="e",
        )
        self.lbl_sample.pack(side="right", padx=(8, 2))

        self.content = ctk.CTkFrame(self.main_area, fg_color="#ffffff", corner_radius=10)
        self.content.grid(row=1, column=0, sticky="nsew", pady=(0, 0))

        # Persistent widgets updated in-place to prevent X11 canvas redraw glitches
        self.lbl_title = ctk.CTkLabel(
            self.content,
            text="",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="#000000",
        )
        self.lbl_title.pack(pady=(16, 10))

        self.lbl_instructions = ctk.CTkLabel(
            self.content,
            text="",
            font=ctk.CTkFont(size=12),
            text_color="#333333",
            wraplength=370,
            justify="center",
        )
        self.lbl_instructions.pack(pady=(0, 14))

        self.lbl_results = ctk.CTkLabel(
            self.content,
            text="",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#1ba345",
            justify="center",
        )

        self.btn_action = ctk.CTkButton(
            self.content,
            text="",
            width=220,
            height=38,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#1ba345",
            hover_color="#148236",
            corner_radius=8,
        )
        self.btn_action.pack()

    def _render_step(self):
        steps_config = {
            1: (
                "pH Analysis",
                "1. Connect the pH sensor via the BNC connector.\n2. Submerge the tip into the prepared pH solution (do not touch bottom).\n3. Wait 1 minute, then click Record.",
                "Record pH",
                self._record_ph,
            ),
            2: (
                "pH Cleanup",
                "Remove the pH sensor.\nClean it with distilled water and store it properly.",
                "Continue",
                lambda: self._advance_step(3),
            ),
            3: (
                "Potassium (K+) Analysis",
                "1. Connect the Potassium ISE via the BNC connector.\n2. Submerge the tip into the prepared Potassium solution + ISA.\n3. Wait 5 minutes, then click Record.",
                "Record Potassium",
                self._record_k,
            ),
            4: (
                "Potassium Cleanup",
                "Remove the Potassium ISE.\nClean it with distilled water and store it properly.",
                "Continue",
                lambda: self._advance_step(5),
            ),
            5: (
                "Nitrate (NO3-) Analysis",
                "1. Connect the Nitrate ISE via the BNC connector.\n2. Submerge the tip into the prepared Nitrate solution + ISA.\n3. Wait 5 minutes, then click Record.",
                "Record Nitrate",
                self._record_n,
            ),
            6: (
                "Nitrate Cleanup",
                "Remove the Nitrate ISE.\nClean it with distilled water and store it properly.",
                "Continue",
                lambda: self._advance_step(7),
            ),
            7: (
                "Phosphorus (P) Analysis",
                "1. Prepare the Phosphorus sample following the test kit manual.\n2. Place the developed sample tube inside the case opening and close the cap.\n3. Ensure the red LED is on, then click Record.",
                "Record Phosphorus",
                self._record_p,
            ),
            8: (
                "Test Complete",
                "All sensors logged successfully. Review the results below.",
                "Save & Return to Menu",
                self._save_final_record,
            ),
        }

        title_text, instruction_text, btn_text, action = steps_config[self.current_step]
        is_final = self.current_step == 8

        self.lbl_title.configure(text=title_text)
        self.lbl_title.pack_configure(pady=(12 if is_final else 16, 6 if is_final else 10))

        self.lbl_instructions.configure(text=instruction_text)
        self.lbl_instructions.pack_configure(pady=(0, 8 if is_final else 14))

        if is_final:
            fert_name = getattr(self.controller, "selected_fertilizer_name", "Unknown Sample")
            res_text = (
                f"Sample: {fert_name}\n"
                f"pH: {self.results['pH']:.2f}  |  Nitrogen: {self.results['N']:.2f} ppm\n"
                f"Phosphorus: {self.results['P']:.2f} ppm  |  Potassium: {self.results['K']:.2f} ppm"
            )
            self.lbl_results.configure(text=res_text)
            self.lbl_results.pack(before=self.btn_action, pady=(0, 10))
        else:
            self.lbl_results.pack_forget()

        self.btn_action.configure(text=btn_text, command=action)
        self.content.update_idletasks()

    def _advance_step(self, next_step):
        self.current_step = next_step
        self._render_step()

    # --- Sensor Reading & Math Logic ---

    def _read_adc_voltage(self):
        """Placeholder: Query ADS1115 for voltage."""
        return 2.5  # Mock voltage

    def _record_ph(self):
        v = self._read_adc_voltage()
        cal = self.calibrations["pH"]
        self.results["pH"] = (v - cal["intercept"]) / cal["slope"]
        self._advance_step(2)

    def _record_k(self):
        v = self._read_adc_voltage()
        cal = self.calibrations["Potassium-ISE"]
        self.results["K"] = (v - cal["intercept"]) / cal["slope"]
        self._advance_step(4)

    def _record_n(self):
        v = self._read_adc_voltage()
        cal = self.calibrations["Nitrogen-ISE"]
        self.results["N"] = (v - cal["intercept"]) / cal["slope"]
        self._advance_step(6)

    def _record_p(self):
        """Placeholder: Query TCS3200 for frequency and apply Beer-Lambert math."""
        freq_sample = 8000  # Mock frequency
        cal = self.calibrations["Phosphorus-TCS3200"]
        self.results["P"] = freq_sample / 100
        self._advance_step(8)

    def _save_final_record(self):
        fertilizer_id = getattr(self.controller, "selected_fertilizer_id", None)
        user_id = getattr(self.controller, "current_user_id", None)

        if not fertilizer_id:
            self.controller.show_frame("FertilizerSelectFrame")
            return

        save_test_record(
            fertilizer_id=fertilizer_id,
            nitrogen_value=self.results["N"],
            phosphorus_value=self.results["P"],
            potassium_value=self.results["K"],
            ph_level=self.results["pH"],
            user_id=user_id,
        )

        # Reset selected sample after saving so the next test requires a fresh choice
        self.controller.selected_fertilizer_id = None
        self.controller.selected_fertilizer_name = ""

        self.controller.show_frame("MainMenuFrame")