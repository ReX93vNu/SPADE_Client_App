from db_helper import init_database, close_user_session, get_user_auto_sync
from api_client import sync_all_data
from ups_helper import read_ups_status, prepare_ups_shutdown
import customtkinter as ctk
from PIL import Image
import os
import subprocess
import sys
import threading

from frames.login_frame import LoginFrame
from frames.signup_frame import SignUpFrame
from frames.main_menu import MainMenuFrame
from frames.settings import SettingsFrame
from frames.calibration import CalibrationFrame
from frames.ph_calib import PhCalibrationFrame
from frames.n_calib import NCalibrationFrame
from frames.k_calib import KCalibrationFrame
from frames.p_calib import PCalibrationFrame
from frames.fertilizer_select_frame import FertilizerSelectFrame
from frames.add_fertilizer_frame import AddFertilizerFrame
from frames.start_frame import StartFrame
from frames.history_frame import HistoryFrame

init_database()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Prevent X11/Windows DPI settings from upscaling fonts and widgets
ctk.set_widget_scaling(1.0)
ctk.set_window_scaling(1.0)

AUTO_SYNC_INTERVAL_MS = 60000  # Periodic background check every 60 seconds
BATTERY_POLL_INTERVAL_MS = 10000  # Poll 52Pi UPS Plus battery every 10 seconds


class SpadeApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("SPADE OS - Touch Interface")
        self.is_raspberry_pi = sys.platform.startswith("linux")

        if self.is_raspberry_pi:
            # Fullscreen on the Raspberry Pi 3.5" 480x320 TFT screen
            self.geometry("480x320")
            self.attributes("-fullscreen", True)
            self.after(100, lambda: self.attributes("-fullscreen", True))
        else:
            # Centered 480x320 window (exact 3:2 TFT resolution & ratio) on Windows/PC
            self.attributes("-fullscreen", False)
            self.resizable(False, False)
            self.update_idletasks()
            pos_x = max(0, (self.winfo_screenwidth() - 480) // 2)
            pos_y = max(0, (self.winfo_screenheight() - 320) // 2)
            self.geometry(f"480x320+{pos_x}+{pos_y}")

        # Keyboard shortcuts for testing (Escape exits fullscreen, F11 toggles)
        self.bind("<Escape>", self._exit_fullscreen)
        self.bind("<F11>", self._toggle_fullscreen)
        self.protocol("WM_DELETE_WINDOW", self.on_closing)

        self.current_user = None
        self.current_user_id = None
        self.access_token = None
        self.refresh_token = None
        self.selected_fertilizer_id = None
        self.selected_fertilizer_name = ""
        self.current_page = None
        self.auto_sync_enabled = False
        self._login_sync_done = False
        self.battery_percent = None
        self.battery_charging = False
        self._battery_poll_in_flight = False
        self._is_closing = False

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self._load_shared_images()

        self.frames = {}
        for F in (
            LoginFrame,
            SignUpFrame,
            MainMenuFrame,
            FertilizerSelectFrame,
            AddFertilizerFrame,
            StartFrame,
            HistoryFrame,
            SettingsFrame,
            CalibrationFrame,
            PhCalibrationFrame,
            NCalibrationFrame,
            KCalibrationFrame,
            PCalibrationFrame,
        ):
            page_name = F.__name__
            frame = F(parent=self, controller=self)
            self.frames[page_name] = frame
            frame.grid(row=0, column=0, sticky="nsew")

        initial_page = "MainMenuFrame" if self.has_logged_in_user() else "LoginFrame"
        self.show_frame(initial_page)
        self._schedule_auto_sync()
        self._schedule_battery_poll()

    def _exit_fullscreen(self, _event=None):
        self.attributes("-fullscreen", False)
        self.geometry("480x320")

    def _toggle_fullscreen(self, _event=None):
        next_state = not bool(self.attributes("-fullscreen"))
        self.attributes("-fullscreen", next_state)
        if not next_state:
            self.geometry("480x320")

    def _cleanup_gpio(self):
        """Ensures TCS3200 White (Pin 36) and Red (Pin 16) LEDs stay OFF on app exit."""
        try:
            import RPi.GPIO as GPIO

            GPIO.setwarnings(False)
            GPIO.setmode(GPIO.BOARD)
            GPIO.setup(16, GPIO.OUT, initial=GPIO.LOW)
            GPIO.setup(36, GPIO.OUT, initial=GPIO.LOW)
        except Exception:
            pass

    def on_closing(self):
        self._is_closing = True
        self._cleanup_gpio()
        self.destroy()

    def shutdown_system(self):
        """Closes the app and cleanly shuts down the Raspberry Pi (and 52Pi UPS Plus)."""
        if self._is_closing:
            return
        self._is_closing = True
        self._cleanup_gpio()

        if self.is_raspberry_pi:
            # Keep Back-to-AC disabled (0x19 = 0) and arm 30s UPS power cutoff (0x18 = 30)
            prepare_ups_shutdown(cutoff_delay_seconds=30)
            try:
                subprocess.Popen(
                    [
                        "sh",
                        "-c",
                        "sync && (sudo -n poweroff || sudo -n shutdown -h now || systemctl poweroff)",
                    ],
                    start_new_session=True,
                )
            except Exception as err:
                print(f"[Power] Failed to initiate Raspberry Pi shutdown: {err}")

        self.destroy()

    def refresh_battery_status(self):
        """Reads 52Pi UPS Plus battery percentage in a background thread and updates all sidebars."""
        if self._is_closing or self._battery_poll_in_flight:
            return
        self._battery_poll_in_flight = True

        def _worker():
            status = read_ups_status()
            if not self._is_closing:
                try:
                    self.after(0, lambda: self._apply_battery_status(status))
                except Exception:
                    self._battery_poll_in_flight = False
            else:
                self._battery_poll_in_flight = False

        threading.Thread(target=_worker, daemon=True).start()

    def _apply_battery_status(self, status):
        self._battery_poll_in_flight = False
        if self._is_closing:
            return

        if status is not None:
            self.battery_percent = status["percent"]
            self.battery_charging = status["charging"]
        else:
            self.battery_percent = None
            self.battery_charging = False

        for frame in self.frames.values():
            if hasattr(frame, "update_battery_display"):
                frame.update_battery_display(self.battery_percent, self.battery_charging)

    def _schedule_battery_poll(self):
        if self._is_closing:
            return
        self.refresh_battery_status()
        self.after(BATTERY_POLL_INTERVAL_MS, self._schedule_battery_poll)

    def has_logged_in_user(self):
        return bool(self.current_user)

    def _sync_user_preferences_on_login(self):
        """Restores the logged-in user's saved Auto Sync setting and triggers an initial sync if enabled."""
        if not self.current_user:
            return
        self.auto_sync_enabled = get_user_auto_sync(
            user_id=self.current_user_id, username=self.current_user
        )
        if self.auto_sync_enabled and not self._login_sync_done:
            self._login_sync_done = True
            self.trigger_auto_sync()

    def set_logged_in_user(self, username):
        self.current_user = username
        self._sync_user_preferences_on_login()

    def trigger_auto_sync(self):
        """Runs two-way sync in a background daemon thread if Auto Sync is enabled for this user."""
        if not self.current_user or not self.auto_sync_enabled:
            return
        threading.Thread(target=sync_all_data, args=(self,), daemon=True).start()

    def _schedule_auto_sync(self):
        if self.current_user and self.auto_sync_enabled:
            self.trigger_auto_sync()
        self.after(AUTO_SYNC_INTERVAL_MS, self._schedule_auto_sync)

    def logout_user(self):
        close_user_session(self.current_user_id)
        self.current_user = None
        self.current_user_id = None
        self.access_token = None
        self.refresh_token = None
        self.selected_fertilizer_id = None
        self.selected_fertilizer_name = ""
        self.auto_sync_enabled = False
        self._login_sync_done = False
        self.battery_percent = None
        self.battery_charging = False
        self._battery_poll_in_flight = False
        self._is_closing = False
        self.show_frame("LoginFrame")

    def _load_shared_images(self):
        def load_img(filename, size):
            path = os.path.join(BASE_DIR, "assets", filename)
            try:
                return ctk.CTkImage(light_image=Image.open(path), size=size)
            except FileNotFoundError:
                return None

        self.img_leaf = load_img("logo.png", size=(22, 22))
        self.img_battery = load_img("battery_icon.png", size=(26, 16))
        self.img_start = load_img("play_btn.png", size=(28, 28))
        self.img_history = load_img("history_btn.png", size=(28, 28))
        self.img_settings = load_img("settings_btn.png", size=(28, 28))
        self.img_power = load_img("power_btn.png", size=(28, 28))

    def show_frame(self, page_name):
        if hasattr(self, "_active_keyboard") and self._active_keyboard is not None:
            try:
                self._active_keyboard.destroy()
            except Exception:
                pass
            self._active_keyboard = None

        if page_name == "MainMenuFrame" and self.current_user:
            self._sync_user_preferences_on_login()

        self.current_page = page_name
        frame = self.frames[page_name]
        frame.tkraise()
        self.refresh_current_frame()

        # Second X11/CTk canvas pass after geometry settles on Raspberry Pi
        self.after(80, self.refresh_current_frame)

    def refresh_current_frame(self):
        if not self.current_page or self.current_page not in self.frames:
            return

        frame = self.frames[self.current_page]

        # Force X11 Unmap/Map Expose events without re-triggering StartFrame's step reset
        frame.grid_remove()
        self.update_idletasks()
        frame.grid(row=0, column=0, sticky="nsew")
        ctk.CTkFrame.tkraise(frame)
        self.update_idletasks()

        # Force CustomTkinter to redraw rounded CTkCanvas backgrounds on all child widgets
        def redraw_ctk_widgets(widget):
            if hasattr(widget, "_draw"):
                try:
                    widget._draw()
                except Exception:
                    pass
            widget.update_idletasks()
            for child in widget.winfo_children():
                redraw_ctk_widgets(child)

        redraw_ctk_widgets(frame)
        self.update()


if __name__ == "__main__":
    app = SpadeApp()
    try:
        app.mainloop()
    finally:
        try:
            import RPi.GPIO as GPIO

            GPIO.setwarnings(False)
            GPIO.setmode(GPIO.BOARD)
            GPIO.setup(16, GPIO.OUT, initial=GPIO.LOW)
            GPIO.setup(36, GPIO.OUT, initial=GPIO.LOW)
        except Exception:
            pass