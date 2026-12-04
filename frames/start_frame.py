import math
import time
import customtkinter as ctk
from frames.base_frame import BaseSpadeFrame
from db_helper import get_connection, save_test_record

# Concentration (in ppm) of the known Phosphorus standard used in PCalibrationFrame
P_STANDARD_PPM = 10.0


class StartFrame(BaseSpadeFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)

        # Test result storage
        self.results = {"pH": 0.0, "N": 0.0, "P": 0.0, "K": 0.0}
        self.calibrations = {}
        self.current_step = 1

        # TCS3200 physical BOARD pin mapping
        self.S0_PIN = 7
        self.S1_PIN = 29
        self.S2_PIN = 31
        self.S3_PIN = 32
        self.OUT_PIN = 33
        self.LED_PIN = 36      # TCS3200 onboard white LEDs
        self.RED_LED_PIN = 16  # External Red LED (BCM GPIO 23)

        self._init_hardware()
        self._build_main_area()

    def _init_hardware(self):
        """Initializes ADS1115 (Pin.A1) and TCS3200 GPIO pins for live testing."""
        try:
            import board
            import busio
            import adafruit_ads1x15.ads1115 as ADS
            from adafruit_ads1x15.analog_in import AnalogIn

            try:
                from adafruit_ads1x15.ads1x15 import Pin
                channel_pin = Pin.A1
            except ImportError:
                channel_pin = ADS.P1

            self.i2c = busio.I2C(board.SCL, board.SDA)
            self.ads = ADS.ADS1115(self.i2c)
            self.chan = AnalogIn(self.ads, channel_pin)
            self.adc_active = True
            print("ADS1115 connected on A1 for StartFrame.")
        except (NotImplementedError, ImportError, ValueError, OSError) as exc:
            self.adc_active = False
            print(f"ADS1115 not detected in StartFrame ({exc}). Using fallback simulation.")

        try:
            import RPi.GPIO as GPIO

            GPIO.setwarnings(False)
            GPIO.setmode(GPIO.BOARD)
            GPIO.setup(self.OUT_PIN, GPIO.IN, pull_up_down=GPIO.PUD_UP)
            GPIO.setup(self.S0_PIN, GPIO.OUT)
            GPIO.setup(self.S1_PIN, GPIO.OUT)
            GPIO.setup(self.S2_PIN, GPIO.OUT)
            GPIO.setup(self.S3_PIN, GPIO.OUT)
            GPIO.setup(self.LED_PIN, GPIO.OUT, initial=GPIO.LOW)
            GPIO.setup(self.RED_LED_PIN, GPIO.OUT, initial=GPIO.LOW)

            # 20% scaling, Red filter (S2 LOW, S3 LOW)
            GPIO.output(self.S0_PIN, GPIO.HIGH)
            GPIO.output(self.S1_PIN, GPIO.LOW)
            GPIO.output(self.S2_PIN, GPIO.LOW)
            GPIO.output(self.S3_PIN, GPIO.LOW)

            self.tcs_active = True
            print("TCS3200 connected for StartFrame.")
        except (NotImplementedError, ImportError, RuntimeError) as exc:
            self.tcs_active = False
            print(f"TCS3200 not detected in StartFrame ({exc}). Using fallback simulation.")

    def tkraise(self, *args, **kwargs):
        super().tkraise(*args, **kwargs)
        self.current_step = 1
        self.results = {"pH": 0.0, "N": 0.0, "P": 0.0, "K": 0.0}

        fert_name = getattr(self.controller, "selected_fertilizer_name", "") or "None Selected"
        self.lbl_sample.configure(text=f"Sample: {fert_name}")

        self._load_calibrations()
        self._render_step()

    def _load_calibrations(self):
        """Pulls the most recent calibration parameters matching the calibration frames."""
        conn = get_connection()
        cursor = conn.cursor()

        sensor_queries = {
            "pH": {
                "types": ("pH-4502C", "pH"),
                "default": {"v1": 2.692, "v2": 2.869, "slope": -0.059, "intercept": 3.105},
            },
            "Potassium-ISE": {
                "types": ("Potassium-ISE",),
                "default": {"v1": 2.20, "v2": 2.255, "slope": 0.055, "intercept": 2.145},
            },
            "Nitrate-ISE": {
                "types": ("Nitrate-ISE", "Nitrogen-ISE"),
                "default": {"v1": 2.20, "v2": 2.145, "slope": -0.055, "intercept": 2.255},
            },
            "Phosphorus-TCS3200": {
                "types": ("Phosphorus-TCS3200",),
                "default": {"v1": 15000.0, "v2": 4000.0, "slope": 11000.0, "intercept": 4000.0},
            },
        }

        for key, cfg in sensor_queries.items():
            row = None
            for sensor_name in cfg["types"]:
                cursor.execute(
                    """
                    SELECT ph7_voltage, ph4_voltage, slope, intercept
                    FROM CalibrationProfile
                    WHERE sensor_type = ?
                    ORDER BY id DESC LIMIT 1
                    """,
                    (sensor_name,),
                )
                row = cursor.fetchone()
                if row:
                    break

            if row:
                self.calibrations[key] = {
                    "v1": row[0],
                    "v2": row[1],
                    "slope": row[2],
                    "intercept": row[3],
                }
            else:
                self.calibrations[key] = cfg["default"]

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
                "Remove the pH sensor.\nClean it with DI water and store it in its KCl cap.",
                "Continue",
                lambda: self._advance_step(3),
            ),
            3: (
                "Potassium (K+) Analysis",
                "1. Connect the Potassium ISE via the BNC connector.\n2. Submerge the tip into the prepared Potassium solution + ISA.\n3. Wait for reading to stabilize, then click Record.",
                "Record Potassium",
                self._record_k,
            ),
            4: (
                "Potassium Cleanup",
                "Remove the Potassium ISE.\nClean it with DI water, shake dry, and replace its dry cap.",
                "Continue",
                lambda: self._advance_step(5),
            ),
            5: (
                "Nitrate (NO3-) Analysis",
                "1. Connect the Nitrate ISE via the BNC connector.\n2. Submerge the tip into the prepared Nitrate solution + ISA.\n3. Wait for reading to stabilize, then click Record.",
                "Record Nitrate",
                self._record_n,
            ),
            6: (
                "Nitrate Cleanup",
                "Remove the Nitrate ISE.\nClean it with DI water, shake dry, and replace its dry cap.",
                "Continue",
                lambda: self._advance_step(7),
            ),
            7: (
                "Phosphorus (P) Analysis",
                "1. Prepare the Phosphorus sample following the test kit manual.\n2. Place the developed sample tube inside the chamber and close the cap.\n3. Click Record (the Red LED will turn on automatically).",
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

        self.btn_action.configure(
            text=btn_text,
            state="normal",
            fg_color="#1ba345",
            command=action,
        )
        self.content.update_idletasks()

    def _advance_step(self, next_step):
        self.current_step = next_step
        self._render_step()

    # --- Live Sensor Reading & Math Logic ---

    def _read_adc_voltage(self):
        """Reads averaged voltage from ADS1115 A1 and applies 3.55x divider scaling."""
        multiplier = 3.55

        if self.adc_active:
            samples = []
            for _ in range(15):
                samples.append(self.chan.voltage)
                time.sleep(0.02)
            raw_adc_voltage = sum(samples) / len(samples)
        else:
            import random
            raw_adc_voltage = (2.692 / multiplier) + random.uniform(-0.005, 0.005)

        adjusted_voltage = raw_adc_voltage * multiplier
        print(
            f"[TEST - ADC] Step {self.current_step} | "
            f"Raw A1: {raw_adc_voltage:.4f}V --> True BNC: {adjusted_voltage:.4f}V"
        )
        return adjusted_voltage

    def _read_tcs3200_frequency(self):
        """Turns on the Red LED (Pin 16) during sampling, reads Red-filter Hz, then turns LED off."""
        if self.tcs_active:
            import RPi.GPIO as GPIO

            try:
                GPIO.output(self.S2_PIN, GPIO.LOW)
                GPIO.output(self.S3_PIN, GPIO.LOW)
                GPIO.output(self.LED_PIN, GPIO.LOW)
                GPIO.output(self.RED_LED_PIN, GPIO.HIGH)
                time.sleep(0.02)

                pulses = 0
                prev_state = GPIO.input(self.OUT_PIN)
                start_time = time.perf_counter()
                end_time = start_time + 0.5

                while time.perf_counter() < end_time:
                    curr_state = GPIO.input(self.OUT_PIN)
                    if prev_state == 0 and curr_state == 1:
                        pulses += 1
                    prev_state = curr_state

                elapsed = time.perf_counter() - start_time
                freq = (pulses / elapsed) if elapsed > 0 else 0.0
            finally:
                GPIO.output(self.RED_LED_PIN, GPIO.LOW)
                GPIO.output(self.LED_PIN, GPIO.LOW)
        else:
            import random
            freq = 8000.0 + random.uniform(-100.0, 100.0)

        print(f"[TEST - TCS3200] Measured Frequency: {freq:.1f} Hz")
        return freq

    def _begin_sensor_read(self, callback):
        self.btn_action.configure(text="Reading Sensor...", state="disabled", fg_color="#0d5221")
        self.content.update_idletasks()
        self.after(50, callback)

    def _record_ph(self):
        self._begin_sensor_read(self._finish_ph)

    def _finish_ph(self):
        v = self._read_adc_voltage()
        cal = self.calibrations["pH"]
        slope = cal["slope"] if abs(cal["slope"]) > 1e-6 else -0.059
        ph_val = (v - cal["intercept"]) / slope
        self.results["pH"] = max(0.0, min(14.0, ph_val))
        self._advance_step(2)

    def _record_k(self):
        self._begin_sensor_read(self._finish_k)

    def _finish_k(self):
        v = self._read_adc_voltage()
        cal = self.calibrations["Potassium-ISE"]
        slope = cal["slope"] if abs(cal["slope"]) > 1e-6 else 0.055
        # Invert Nernst decade slope: V = intercept + slope * log10(ppm)
        log_ppm = max(-2.0, min(5.0, (v - cal["intercept"]) / slope))
        self.results["K"] = 10 ** log_ppm
        self._advance_step(4)

    def _record_n(self):
        self._begin_sensor_read(self._finish_n)

    def _finish_n(self):
        v = self._read_adc_voltage()
        cal = self.calibrations["Nitrate-ISE"]
        slope = cal["slope"] if abs(cal["slope"]) > 1e-6 else -0.055
        # Invert Nernst decade slope: V = intercept + slope * log10(ppm)
        log_ppm = max(-2.0, min(5.0, (v - cal["intercept"]) / slope))
        self.results["N"] = 10 ** log_ppm
        self._advance_step(6)

    def _record_p(self):
        self._begin_sensor_read(self._finish_p)

    def _finish_p(self):
        freq_sample = self._read_tcs3200_frequency()
        cal = self.calibrations["Phosphorus-TCS3200"]
        freq_blank = cal["v1"]
        freq_std = cal["v2"]

        # Beer-Lambert absorbance ratio: A = log10(I_blank / I_sample)
        if freq_blank > freq_std > 0 and freq_sample > 0:
            abs_std = math.log10(freq_blank / freq_std)
            abs_sample = max(0.0, math.log10(freq_blank / freq_sample))
            p_ppm = P_STANDARD_PPM * (abs_sample / abs_std) if abs_std > 1e-6 else 0.0
        elif abs(cal["slope"]) > 1e-6:
            p_ppm = max(0.0, P_STANDARD_PPM * ((freq_blank - freq_sample) / cal["slope"]))
        else:
            p_ppm = 0.0

        self.results["P"] = p_ppm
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

        # Automatically push the new record in the background if Auto Sync is On
        if hasattr(self.controller, "trigger_auto_sync"):
            self.controller.trigger_auto_sync()

        # Reset selected sample after saving so the next test requires a fresh choice
        self.controller.selected_fertilizer_id = None
        self.controller.selected_fertilizer_name = ""

        self.controller.show_frame("MainMenuFrame")