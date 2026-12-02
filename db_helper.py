import os
import sqlite3
import uuid
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "spade_system.db")


def get_connection(db_path=DB_PATH):
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_database(db_path=DB_PATH):
    """Build all ERD tables and local sensor calibration tables on app startup."""
    with get_connection(db_path) as conn:
        # 1. User (ERD)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS User (
                user_id TEXT PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                email TEXT,
                password TEXT,
                role TEXT DEFAULT 'operator',
                date_joined TEXT NOT NULL,
                sync_status TEXT DEFAULT 'pending'
            );
        """)

        # 2. Session (ERD)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS Session (
                session_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                device_type TEXT NOT NULL DEFAULT 'pi_native',
                login_time TEXT NOT NULL,
                logout_time TEXT,
                sync_status TEXT DEFAULT 'pending',
                FOREIGN KEY (user_id) REFERENCES User(user_id) ON DELETE CASCADE
            );
        """)

        # 3. Fertilizer (ERD)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS Fertilizer (
                fertilizer_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                manufacturer_or_source TEXT NOT NULL,
                date_registered TEXT NOT NULL,
                sync_status TEXT DEFAULT 'pending'
            );
        """)

        # 4. Sensor (ERD)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS Sensor (
                sensor_id TEXT PRIMARY KEY,
                sensor_type TEXT UNIQUE NOT NULL,
                status TEXT DEFAULT 'active',
                last_calibrated TEXT,
                sync_status TEXT DEFAULT 'pending'
            );
        """)

        # 5. Test_Record (ERD)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS Test_Record (
                record_id TEXT PRIMARY KEY,
                user_id TEXT,
                fertilizer_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                nitrogen_value REAL NOT NULL,
                phosphorus_value REAL NOT NULL,
                potassium_value REAL NOT NULL,
                ph_level REAL NOT NULL,
                sync_status TEXT DEFAULT 'pending',
                FOREIGN KEY (user_id) REFERENCES User(user_id) ON DELETE SET NULL,
                FOREIGN KEY (fertilizer_id) REFERENCES Fertilizer(fertilizer_id) ON DELETE RESTRICT
            );
        """)

        # 6. Calibration_Log (ERD)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS Calibration_Log (
                calibration_id TEXT PRIMARY KEY,
                sensor_id TEXT NOT NULL,
                user_id TEXT,
                slope REAL NOT NULL,
                intercept REAL NOT NULL,
                calibrated_at TEXT NOT NULL,
                sync_status TEXT DEFAULT 'pending',
                FOREIGN KEY (sensor_id) REFERENCES Sensor(sensor_id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES User(user_id) ON DELETE SET NULL
            );
        """)

        # 7. Active local calibration cache used by *_calib.py and start_frame.py
        conn.execute("""
            CREATE TABLE IF NOT EXISTS CalibrationProfile (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sensor_type TEXT UNIQUE NOT NULL,
                ph7_voltage REAL,
                ph4_voltage REAL,
                slope REAL NOT NULL,
                intercept REAL NOT NULL,
                timestamp TEXT NOT NULL
            );
        """)

        # Seed default hardware sensor rows if Sensor table is empty
        default_sensors = [
            ("sensor-ph-01", "pH"),
            ("sensor-n-01", "Nitrogen"),
            ("sensor-p-01", "Phosphorus"),
            ("sensor-k-01", "Potassium"),
        ]
        for sensor_id, sensor_type in default_sensors:
            conn.execute(
                """
                INSERT OR IGNORE INTO Sensor (sensor_id, sensor_type, status, sync_status)
                VALUES (?, ?, 'active', 'pending')
                """,
                (sensor_id, sensor_type),
            )

        conn.commit()


def get_logged_fertilizers(db_path=DB_PATH):
    with get_connection(db_path) as conn:
        return conn.execute("""
            SELECT fertilizer_id, name, type, manufacturer_or_source, date_registered
            FROM Fertilizer
            ORDER BY date_registered DESC
        """).fetchall()


def insert_fertilizer(name, fert_type, manufacturer_or_source, db_path=DB_PATH):
    fert_id = str(uuid.uuid4())
    now = datetime.now().isoformat(timespec="seconds")
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO Fertilizer (
                fertilizer_id, name, type, manufacturer_or_source, date_registered, sync_status
            )
            VALUES (?, ?, ?, ?, ?, 'pending')
            """,
            (fert_id, name.strip(), fert_type.strip(), manufacturer_or_source.strip(), now),
        )
        conn.commit()
    return fert_id


def save_test_record(
    fertilizer_id,
    nitrogen_value,
    phosphorus_value,
    potassium_value,
    ph_level,
    user_id=None,
    db_path=DB_PATH,
):
    record_id = str(uuid.uuid4())
    now = datetime.now().isoformat(timespec="seconds")
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO Test_Record (
                record_id, user_id, fertilizer_id, timestamp,
                nitrogen_value, phosphorus_value, potassium_value, ph_level, sync_status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending')
            """,
            (
                record_id,
                user_id,
                fertilizer_id,
                now,
                float(nitrogen_value),
                float(phosphorus_value),
                float(potassium_value),
                float(ph_level),
            ),
        )
        conn.commit()
    return record_id