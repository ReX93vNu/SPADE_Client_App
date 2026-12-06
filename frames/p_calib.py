import sqlite3
import time
from datetime import datetime
import customtkinter as ctk
from frames.base_frame import BaseSpadeFrame
from db_helper import DB_PATH


class PCalibrationFrame(BaseSpadeFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)
        self.freq_blank = 0.0
        self.freq_standard = 0.0
        self.current_step = 1

        # Mapped to physical BOARD pins on SPADE wiring sheet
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
        """Initializes the TCS3200 using physical board pin numbers."""
        try:
            import RPi.GPIO as GPIO

            GPIO.setwarnings(False)
            GPIO.setmode(GPIO.BOARD)

            GPIO.setup(self.OUT_PIN, GPIO.IN, pull_up_down=GPIO.PUD_UP)
            GPIO.setup(self.S0_PIN, GPIO.OUT)
            GPIO.setup(self.S1_PIN, GPIO.OUT)
            GPIO.setup(self.S2_PIN, GPIO.OUT)
            GPIO.setup(self.S3_PIN, GPIO.OUT)

            # Keep both White (Pin 36) and Red (Pin 16) LEDs OFF until actively reading
            GPIO.setup(self.LED_PIN, GPIO.OUT, initial=GPIO.LOW)
            GPIO.setup(self.RED_LED_PIN, GPIO.OUT, initial=GPIO.LOW)

            # Set Frequency Scaling to 20% (S0 HIGH, S1 LOW) for stable Pi reading
            GPIO.output(self.S0_PIN, GPIO.HIGH)
            GPIO.output(self.S1_PIN, GPIO.LOW)

            # Set to Red Filter (S2 LOW, S3 LOW) to measure absorption of blue P-solution
            GPIO.output(self.S2_PIN, GPIO.LOW)
            GPIO.output(self.S3_PIN, GPIO.LOW)

            self.hardware_active = True
            print("TCS3200 hardware connected successfully on physical pins.")
        except (NotImplementedError, ImportError, RuntimeError) as exc:
            self.hardware_active = False
            print(f"Hardware not detected ({exc}). Running in UI simulation mode.")

    def tkraise(self, *args, **kwargs):
        super().tkraise(*args, **kwargs)
        self._reset_calibration()

    def _reset_calibration(self):
        self.current_step = 1
        self.freq_blank = 0.0
        self.freq_standard = 0.0
        self._render_step()

    def _build_main_area(self):
        self.main_area = ctk.CTkFrame(self, fg_color="transparent")
        self.main_area.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)
        self.main_area.grid_rowconfigure(1, weight=1)
        self.main_area.grid_columnconfigure(0, weight=1)

        self.top_bar = ctk.CTkFrame(self.main_area, fg_color="transparent")
        self.top_bar.grid(row=0, column=0, sticky="ew", pady=(0, 6))

        ctk.CTkButton(
            self.top_bar,
            text="← Back",
            width=84,
            height=32,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#1ba345",
            hover_color="#148236",
            command=lambda: self.controller.show_frame("CalibrationFrame"),
        ).pack(side="left")

        self.content = ctk.CTkFrame(self.main_area, fg_color="#ffffff", corner_radius=10)
        self.content.grid(row=1, column=0, sticky="nsew", pady=(0, 0))

        # Persistent widgets updated in-place to prevent X11 canvas redraw glitches
        self.lbl_title = ctk.CTkLabel(
            self.content,
            text="",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="#000000",
        )
        self.lbl_title.pack(pady=(18, 10))

        self.lbl_instructions = ctk.CTkLabel(
            self.content,
            text="",
            font=ctk.CTkFont(size=12),
            text_color="#333333",
            wraplength=370,
            justify="center",
        )
        self.lbl_instructions.pack(pady=(0, 18))

        self.btn_action = ctk.CTkButton(
            self.content,
            text="",
            width=230,
            height=38,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#1ba345",
            hover_color="#148236",
            corner_radius=8,
        )
        self.btn_action.pack()

    def _render_step(self):
        pad_top = 18
        pad_title_bottom = 10
        pad_bottom = 18

        if self.current_step == 1:
            title = "Step 1: Reagent Blank (0 ppm)"
            instructions = (
                "Mix 3.0 mL DI water + 10 drops reagent, wait 45s.\n"
                "Tap out bubbles, insert tube, and close the cap.\n"
                "Press Continue to record the Reagent Blank."
            )
            btn_text = "Record Blank & Continue"
            action = self._record_blank

        elif self.current_step == 2:
            title = "Step 2: 240 ppm Standard"
            instructions = (
                "Mix 3.0 mL of 240 ppm standard + 10 drops, wait 45s.\n"
                "Tap out bubbles, insert tube, and close the cap.\n"
                "Press Continue to finish calibration."
            )
            btn_text = "Record Standard & Finish"
            action = self._record_standard

        elif self.current_step == 3:
            pad_top = 10
            pad_title_bottom = 6
            pad_bottom = 10

            slope = self.freq_blank - self.freq_standard
            intercept = self.freq_standard

            if slope <= 1.0:
                title = "Calibration Failed"
                instructions = (
                    f"Blank: {self.freq_blank:.0f} Hz  |  Standard: {self.freq_standard:.0f} Hz\n\n"
                    "Standard Hz did not drop below Blank Hz. "
                    "Verify 240 ppm blue color and tube placement, then retry."
                )
                btn_text = "Retry Calibration"
                action = self._reset_calibration
            else:
                title = "Calibration Complete"
                instructions = (
                    f"Hardware configured successfully.\n\n"
                    f"Blank: {self.freq_blank:.0f} Hz  |  Standard: {self.freq_standard:.0f} Hz\n"
                    f"Calculated Slope: {slope:.0f}\n"
                    f"Calculated Intercept: {intercept:.0f}"
                )
                btn_text = "Return to Menu"
                action = lambda: self.controller.show_frame("CalibrationFrame")

                self._save_calibration_profile(
                    self.freq_blank, self.freq_standard, slope, intercept
                )

        self.lbl_title.configure(text=title)
        self.lbl_title.pack_configure(pady=(pad_top, pad_title_bottom))

        self.lbl_instructions.configure(text=instructions)
        self.lbl_instructions.pack_configure(pady=(0, pad_bottom))

        self.btn_action.configure(
            text=btn_text,
            state="normal",
            fg_color="#1ba345",
            command=action,
        )
        self.content.update_idletasks()

    def _get_live_frequency(self):
        if self.hardware_active:
            import RPi.GPIO as GPIO

            try:
                # Match StartFrame: Red filter active, external Red LED (Pin 16) ON
                GPIO.output(self.S2_PIN, GPIO.LOW)
                GPIO.output(self.S3_PIN, GPIO.LOW)
                GPIO.output(self.LED_PIN, GPIO.LOW)
                GPIO.output(self.RED_LED_PIN, GPIO.HIGH)
                time.sleep(0.05)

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

            if self.current_step == 1:
                freq = 15000 + random.uniform(-100, 100)
            else:
                freq = 4000 + random.uniform(-100, 100)

        print(
            f"[DEBUG - Phosphorus TCS3200] Step {self.current_step} | Recorded Frequency: {freq:.0f} Hz"
        )
        return freq

    def _record_blank(self):
        self.btn_action.configure(text="Reading Sensor...", state="disabled", fg_color="#0d5221")
        self.content.update_idletasks()
        self.after(50, self._finish_blank)

    def _finish_blank(self):
        self.freq_blank = self._get_live_frequency()
        self.current_step = 2
        self._render_step()

    def _record_standard(self):
        self.btn_action.configure(text="Reading Sensor...", state="disabled", fg_color="#0d5221")
        self.content.update_idletasks()
        self.after(50, self._finish_standard)

    def _finish_standard(self):
        self.freq_standard = self._get_live_frequency()
        self.current_step = 3
        self._render_step()

    def _save_calibration_profile(self, freq_blank, freq_standard, slope, intercept):
        now = datetime.now().isoformat(timespec="seconds")
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                """
                INSERT INTO CalibrationProfile (sensor_type, ph7_voltage, ph4_voltage, slope, intercept, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(sensor_type) DO UPDATE SET
                    ph7_voltage = excluded.ph7_voltage,
                    ph4_voltage = excluded.ph4_voltage,
                    slope = excluded.slope,
                    intercept = excluded.intercept,
                    timestamp = excluded.timestamp
                """,
                ("Phosphorus-TCS3200", freq_blank, freq_standard, slope, intercept, now),
            )
            conn.commit()