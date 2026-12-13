import sqlite3
import time
from datetime import datetime
import customtkinter as ctk
from frames.base_frame import BaseSpadeFrame
from db_helper import DB_PATH


class PhCalibrationFrame(BaseSpadeFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)
        self.v7 = 0.0
        self.v4 = 0.0
        self.current_step = 1

        self._init_hardware()
        self._build_main_area()

    def _init_hardware(self):
        """Initializes the ADS1115 using I2C if running on the Raspberry Pi."""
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

            # Initializes I2C using SDA (Pin 3) and SCL (Pin 5)
            self.i2c = busio.I2C(board.SCL, board.SDA)
            self.ads = ADS.ADS1115(self.i2c)

            # Connects to the voltage divider junction on A1
            self.chan = AnalogIn(self.ads, channel_pin)

            self.hardware_active = True
            print("ADS1115 hardware connected successfully on A1 for pH.")
        except (NotImplementedError, ImportError, ValueError, OSError) as exc:
            self.hardware_active = False
            print(f"Hardware not detected ({exc}). Running in UI simulation mode.")

    def tkraise(self, *args, **kwargs):
        """Overrides tkraise to reset the calibration flow every time the screen is opened."""
        super().tkraise(*args, **kwargs)
        self._reset_calibration()

    def _reset_calibration(self):
        self.current_step = 1
        self.v7 = 0.0
        self.v4 = 0.0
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

    def _render_step(self):
        """Clears the content frame and renders the UI for the current step."""
        for widget in self.content.winfo_children():
            widget.destroy()

        pad_top = 18
        pad_title_bottom = 10
        pad_bottom = 18

        if self.current_step == 1:
            title = "Step 1: pH 7.0 Calibration"
            instructions = (
                "Place the probe into the pH 7.0 buffer solution.\n"
                "Wait 60 seconds for the reading to stabilize,\n"
                "then press Continue."
            )
            btn_text = "Record pH 7 & Continue"
            action = self._record_ph7

        elif self.current_step == 2:
            title = "Step 2: pH 4.0 Calibration"
            instructions = (
                "Rinse probe in DI water, then place in the pH 4.0 buffer solution.\n"
                "Wait 60 seconds for the reading to stabilize,\n"
                "then press Continue."
            )
            btn_text = "Record pH 4 & Finish"
            action = self._record_ph4

        elif self.current_step == 3:
            pad_top = 10
            pad_title_bottom = 6
            pad_bottom = 10

            slope = (self.v4 - self.v7) / (4.0 - 7.0)
            intercept = self.v7 - (slope * 7.0)

            if abs(slope) < 0.01:
                title = "Calibration Failed"
                instructions = (
                    f"Recorded pH 7: {self.v7:.3f}V  |  pH 4: {self.v4:.3f}V\n\n"
                    "Voltage difference is too small (probe may be dry or in the same buffer). "
                    "Please rinse and retry."
                )
                btn_text = "Retry Calibration"
                action = self._reset_calibration
            else:
                title = "Calibration Complete"
                instructions = (
                    f"Hardware configured successfully.\n\n"
                    f"Recorded pH 7: {self.v7:.3f}V  |  pH 4: {self.v4:.3f}V\n"
                    f"Calculated Slope: {slope:.4f}\n"
                    f"Calculated Intercept: {intercept:.4f}"
                )
                btn_text = "Return to Menu"
                action = lambda: self.controller.show_frame("CalibrationFrame")

                self._save_calibration_profile(self.v7, self.v4, slope, intercept)

        ctk.CTkLabel(
            self.content,
            text=title,
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="#000000",
        ).pack(pady=(pad_top, pad_title_bottom))

        ctk.CTkLabel(
            self.content,
            text=instructions,
            font=ctk.CTkFont(size=12),
            text_color="#333333",
            wraplength=370,
            justify="center",
        ).pack(pady=(0, pad_bottom))

        ctk.CTkButton(
            self.content,
            text=btn_text,
            width=230,
            height=38,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#1ba345",
            hover_color="#148236",
            corner_radius=8,
            command=action,
        ).pack()

        self.content.update_idletasks()

    def _get_live_voltage(self):
        """Reads averaged voltage from A1 and reverses the 5.1k/2k voltage divider."""
        multiplier = 3.55

        if self.hardware_active:
            samples = []
            for _ in range(15):
                samples.append(self.chan.voltage)
                time.sleep(0.02)
            raw_adc_voltage = sum(samples) / len(samples)
        else:
            import random
            if self.current_step == 1:
                raw_adc_voltage = (2.692 / multiplier) + random.uniform(-0.01, 0.01)
            else:
                raw_adc_voltage = (2.869 / multiplier) + random.uniform(-0.01, 0.01)

        adjusted_voltage = raw_adc_voltage * multiplier

        print(
            f"[DEBUG - pH] Step {self.current_step} | "
            f"Raw ADC (A1): {raw_adc_voltage:.4f}V  -->  Adjusted (True): {adjusted_voltage:.4f}V"
        )

        return adjusted_voltage

    def _record_ph7(self):
        self.v7 = self._get_live_voltage()
        self.current_step = 2
        self._render_step()

    def _record_ph4(self):
        self.v4 = self._get_live_voltage()
        self.current_step = 3
        self._render_step()

    def _save_calibration_profile(self, v7, v4, slope, intercept):
        """Commits the calibration math to the SQLite database."""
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
                ("pH-4502C", v7, v4, slope, intercept, now),
            )
            conn.commit()