import sqlite3
import time
from datetime import datetime
import customtkinter as ctk
from frames.base_frame import BaseSpadeFrame
from db_helper import DB_PATH


class NCalibrationFrame(BaseSpadeFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)
        self.v10 = 0.0
        self.v100 = 0.0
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

            self.i2c = busio.I2C(board.SCL, board.SDA)
            self.ads = ADS.ADS1115(self.i2c)
            self.chan = AnalogIn(self.ads, channel_pin)

            self.hardware_active = True
            print("ADS1115 hardware connected successfully on A1 for Nitrate ISE.")
        except (NotImplementedError, ImportError, ValueError, OSError) as exc:
            self.hardware_active = False
            print(f"Hardware not detected ({exc}). Running in UI simulation mode.")

    def tkraise(self, *args, **kwargs):
        super().tkraise(*args, **kwargs)
        self._reset_calibration()

    def _reset_calibration(self):
        self.current_step = 1
        self.v10 = 0.0
        self.v100 = 0.0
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
        for widget in self.content.winfo_children():
            widget.destroy()

        pad_top = 18
        pad_title_bottom = 10
        pad_bottom = 18

        if self.current_step == 1:
            title = "Step 1: 10 ppm Nitrate Standard"
            instructions = (
                "Place the probe into the 10 ppm Nitrate standard (with ISA).\n"
                "Wait 60 seconds for the reading to stabilize,\n"
                "then press Continue."
            )
            btn_text = "Record 10 ppm & Continue"
            action = self._record_v10

        elif self.current_step == 2:
            title = "Step 2: 100 ppm Nitrate Standard"
            instructions = (
                "Rinse probe in DI water, then place in the 100 ppm Nitrate standard.\n"
                "Wait 60 seconds for the reading to stabilize,\n"
                "then press Continue."
            )
            btn_text = "Record 100 ppm & Finish"
            action = self._record_v100

        elif self.current_step == 3:
            pad_top = 10
            pad_title_bottom = 6
            pad_bottom = 10

            # Nernst Equation Math (Decade Slope)
            slope = self.v100 - self.v10
            intercept = self.v10 - slope

            if abs(slope) < 0.005:
                title = "Calibration Failed"
                instructions = (
                    f"Recorded 10 ppm: {self.v10:.3f}V  |  100 ppm: {self.v100:.3f}V\n\n"
                    "Voltage difference is too small (probe may be dry or in the same solution). "
                    "Please rinse and retry."
                )
                btn_text = "Retry Calibration"
                action = self._reset_calibration
            else:
                title = "Calibration Complete"
                instructions = (
                    f"Hardware configured successfully.\n\n"
                    f"Recorded 10 ppm: {self.v10:.3f}V  |  100 ppm: {self.v100:.3f}V\n"
                    f"Calculated Decade Slope: {slope:.4f}V\n"
                    f"Calculated Intercept: {intercept:.4f}V"
                )
                btn_text = "Return to Menu"
                action = lambda: self.controller.show_frame("CalibrationFrame")

                self._save_calibration_profile(self.v10, self.v100, slope, intercept)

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
                raw_adc_voltage = (2.20 / multiplier) + random.uniform(-0.01, 0.01)
            else:
                raw_adc_voltage = (2.15 / multiplier) + random.uniform(-0.01, 0.01)

        adjusted_voltage = raw_adc_voltage * multiplier
        print(
            f"[DEBUG - Nitrate] Step {self.current_step} | "
            f"Raw ADC (A1): {raw_adc_voltage:.4f}V  -->  Adjusted (True): {adjusted_voltage:.4f}V"
        )
        return adjusted_voltage

    def _record_v10(self):
        self.v10 = self._get_live_voltage()
        self.current_step = 2
        self._render_step()

    def _record_v100(self):
        self.v100 = self._get_live_voltage()
        self.current_step = 3
        self._render_step()

    def _save_calibration_profile(self, v10, v100, slope, intercept):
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
                ("Nitrate-ISE", v10, v100, slope, intercept, now),
            )
            conn.commit()