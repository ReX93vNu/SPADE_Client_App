import hashlib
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
                auto_sync INTEGER NOT NULL DEFAULT 0,
                sync_status TEXT DEFAULT 'pending'
            );
        """)

        # Migrate existing User tables created before auto_sync was added
        user_cols = [row[1] for row in conn.execute("PRAGMA table_info(User)").fetchall()]
        if "auto_sync" not in user_cols:
            conn.execute("ALTER TABLE User ADD COLUMN auto_sync INTEGER NOT NULL DEFAULT 0;")

        # Persistent per-user preference store (survives logouts and user switches)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS UserPreferences (
                pref_key TEXT PRIMARY KEY,
                auto_sync INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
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
                user_id TEXT,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                manufacturer_or_source TEXT NOT NULL,
                date_registered TEXT NOT NULL,
                sync_status TEXT DEFAULT 'pending',
                FOREIGN KEY (user_id) REFERENCES User(user_id) ON DELETE CASCADE
            );
        """)

        # Migrate existing spade_system.db databases created before user_id was added to Fertilizer
        fert_cols = [row[1] for row in conn.execute("PRAGMA table_info(Fertilizer)").fetchall()]
        if "user_id" not in fert_cols:
            conn.execute("ALTER TABLE Fertilizer ADD COLUMN user_id TEXT;")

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
                FOREIGN KEY (fertilizer_id) REFERENCES Fertilizer(fertilizer_id) ON DELETE CASCADE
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


def get_user_auto_sync(user_id=None, username=None, db_path=DB_PATH):
    """Return the saved Auto Sync preference (bool) for the given user."""
    uid = str(user_id).strip() if user_id else ""
    uname = str(username).strip() if username else ""
    if not uid and not uname:
        return False

    try:
        with get_connection(db_path) as conn:
            if uid:
                row = conn.execute(
                    "SELECT auto_sync FROM User WHERE user_id = ? LIMIT 1",
                    (uid,),
                ).fetchone()
                if row is not None:
                    return bool(row[0])

            if uname:
                row = conn.execute(
                    "SELECT auto_sync FROM User WHERE username = ? LIMIT 1",
                    (uname,),
                ).fetchone()
                if row is not None:
                    return bool(row[0])

            for key in (uid, uname):
                if key:
                    pref = conn.execute(
                        "SELECT auto_sync FROM UserPreferences WHERE pref_key = ? LIMIT 1",
                        (key,),
                    ).fetchone()
                    if pref is not None:
                        return bool(pref[0])
    except sqlite3.OperationalError:
        pass

    return False


def set_user_auto_sync(enabled, user_id=None, username=None, db_path=DB_PATH):
    """Persist the user's Auto Sync preference so it remains saved across logouts."""
    uid = str(user_id).strip() if user_id else ""
    uname = str(username).strip() if username else ""
    if not uid and not uname:
        return

    val = 1 if enabled else 0
    now = datetime.now().isoformat(timespec="seconds")

    try:
        with get_connection(db_path) as conn:
            if uid:
                conn.execute(
                    "UPDATE User SET auto_sync = ? WHERE user_id = ?",
                    (val, uid),
                )
                conn.execute(
                    """
                    INSERT INTO UserPreferences (pref_key, auto_sync, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(pref_key) DO UPDATE SET
                        auto_sync = excluded.auto_sync,
                        updated_at = excluded.updated_at
                    """,
                    (uid, val, now),
                )

            if uname:
                conn.execute(
                    "UPDATE User SET auto_sync = ? WHERE username = ?",
                    (val, uname),
                )
                conn.execute(
                    """
                    INSERT INTO UserPreferences (pref_key, auto_sync, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(pref_key) DO UPDATE SET
                        auto_sync = excluded.auto_sync,
                        updated_at = excluded.updated_at
                    """,
                    (uname, val, now),
                )

            conn.commit()
    except sqlite3.OperationalError:
        pass


def get_logged_fertilizers(user_id=None, db_path=DB_PATH):
    """Fetch fertilizers owned by the active user plus unowned/global presets."""
    with get_connection(db_path) as conn:
        if user_id:
            return conn.execute(
                """
                SELECT fertilizer_id, name, type, manufacturer_or_source, date_registered
                FROM Fertilizer
                WHERE user_id = ? OR user_id IS NULL OR user_id = ''
                ORDER BY date_registered DESC
                """,
                (str(user_id),),
            ).fetchall()

        return conn.execute("""
            SELECT fertilizer_id, name, type, manufacturer_or_source, date_registered
            FROM Fertilizer
            WHERE user_id IS NULL OR user_id = ''
            ORDER BY date_registered DESC
        """).fetchall()


def insert_fertilizer(name, fert_type, manufacturer_or_source, user_id=None, db_path=DB_PATH):
    fert_id = str(uuid.uuid4())
    now = datetime.now().isoformat(timespec="seconds")
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO Fertilizer (
                fertilizer_id, user_id, name, type, manufacturer_or_source, date_registered, sync_status
            )
            VALUES (?, ?, ?, ?, ?, ?, 'pending')
            """,
            (
                fert_id,
                str(user_id) if user_id else None,
                name.strip(),
                fert_type.strip(),
                manufacturer_or_source.strip(),
                now,
            ),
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
                str(user_id) if user_id else None,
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


def get_all_test_records(user_id=None, db_path=DB_PATH):
    """Fetch active (non-deleted) test records for the user joined with fertilizer metadata, newest first."""
    with get_connection(db_path) as conn:
        if user_id:
            return conn.execute(
                """
                SELECT
                    t.record_id,
                    COALESCE(f.name, 'Unknown Sample') AS fertilizer_name,
                    COALESCE(f.type, 'N/A') AS fertilizer_type,
                    COALESCE(f.manufacturer_or_source, 'N/A') AS source,
                    t.timestamp,
                    t.ph_level,
                    t.nitrogen_value,
                    t.phosphorus_value,
                    t.potassium_value,
                    t.sync_status
                FROM Test_Record t
                LEFT JOIN Fertilizer f ON t.fertilizer_id = f.fertilizer_id
                WHERE (t.user_id = ? OR t.user_id IS NULL OR t.user_id = '')
                  AND COALESCE(t.sync_status, 'pending') != 'deleted'
                ORDER BY t.timestamp DESC
                """,
                (str(user_id),),
            ).fetchall()

        return conn.execute("""
            SELECT
                t.record_id,
                COALESCE(f.name, 'Unknown Sample') AS fertilizer_name,
                COALESCE(f.type, 'N/A') AS fertilizer_type,
                COALESCE(f.manufacturer_or_source, 'N/A') AS source,
                t.timestamp,
                t.ph_level,
                t.nitrogen_value,
                t.phosphorus_value,
                t.potassium_value,
                t.sync_status
            FROM Test_Record t
            LEFT JOIN Fertilizer f ON t.fertilizer_id = f.fertilizer_id
            WHERE (t.user_id IS NULL OR t.user_id = '')
              AND COALESCE(t.sync_status, 'pending') != 'deleted'
            ORDER BY t.timestamp DESC
        """).fetchall()


def get_user_test_records_for_export(user_id=None, db_path=DB_PATH):
    """Fetch all active (non-deleted) test records strictly tied to the logged-in user for CSV export."""
    with get_connection(db_path) as conn:
        if user_id:
            return conn.execute(
                """
                SELECT
                    t.record_id,
                    COALESCE(f.name, 'Unknown Sample') AS fertilizer_name,
                    COALESCE(f.type, 'N/A') AS fertilizer_type,
                    COALESCE(f.manufacturer_or_source, 'N/A') AS source,
                    t.timestamp,
                    t.ph_level,
                    t.nitrogen_value,
                    t.phosphorus_value,
                    t.potassium_value,
                    t.sync_status
                FROM Test_Record t
                LEFT JOIN Fertilizer f ON t.fertilizer_id = f.fertilizer_id
                WHERE t.user_id = ?
                  AND COALESCE(t.sync_status, 'pending') != 'deleted'
                ORDER BY t.timestamp DESC
                """,
                (str(user_id),),
            ).fetchall()

        return conn.execute("""
            SELECT
                t.record_id,
                COALESCE(f.name, 'Unknown Sample') AS fertilizer_name,
                COALESCE(f.type, 'N/A') AS fertilizer_type,
                COALESCE(f.manufacturer_or_source, 'N/A') AS source,
                t.timestamp,
                t.ph_level,
                t.nitrogen_value,
                t.phosphorus_value,
                t.potassium_value,
                t.sync_status
            FROM Test_Record t
            LEFT JOIN Fertilizer f ON t.fertilizer_id = f.fertilizer_id
            WHERE (t.user_id IS NULL OR t.user_id = '')
              AND COALESCE(t.sync_status, 'pending') != 'deleted'
            ORDER BY t.timestamp DESC
        """).fetchall()


def clear_pending_test_records(user_id=None, db_path=DB_PATH):
    """Delete all unsynced ('pending') test logs tied to the logged-in user."""
    with get_connection(db_path) as conn:
        if user_id:
            cursor = conn.execute(
                """
                DELETE FROM Test_Record
                WHERE sync_status = 'pending'
                  AND user_id = ?
                """,
                (str(user_id),),
            )
        else:
            cursor = conn.execute(
                """
                DELETE FROM Test_Record
                WHERE sync_status = 'pending'
                  AND (user_id IS NULL OR user_id = '')
                """
            )
        conn.commit()
        return cursor.rowcount


def delete_test_record(record_id, db_path=DB_PATH):
    """
    Delete a test record locally.
    - If 'pending' (never uploaded), remove immediately.
    - If 'synced' (exists in cloud), mark as 'deleted' so the next sync removes it from the backend.
    """
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT sync_status FROM Test_Record WHERE record_id = ?",
            (record_id,),
        ).fetchone()
        if not row:
            return

        if row[0] == "synced":
            conn.execute(
                "UPDATE Test_Record SET sync_status = 'deleted' WHERE record_id = ?",
                (record_id,),
            )
        else:
            conn.execute("DELETE FROM Test_Record WHERE record_id = ?", (record_id,))
        conn.commit()


def get_deleted_test_records(user_id=None, db_path=DB_PATH):
    """Return record_ids flagged as 'deleted' that still need to be deleted from the cloud."""
    with get_connection(db_path) as conn:
        if user_id:
            rows = conn.execute(
                """
                SELECT record_id
                FROM Test_Record
                WHERE sync_status = 'deleted'
                  AND (user_id = ? OR user_id IS NULL OR user_id = '')
                """,
                (str(user_id),),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT record_id
                FROM Test_Record
                WHERE sync_status = 'deleted'
                """
            ).fetchall()
    return [row[0] for row in rows]


def purge_deleted_test_record(record_id, db_path=DB_PATH):
    """Permanently remove a 'deleted' local row once the cloud confirms deletion."""
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM Test_Record WHERE record_id = ?", (record_id,))
        conn.commit()


def get_unsynced_data(user_id=None, db_path=DB_PATH):
    """Return pending fertilizers first (for FK integrity), followed by pending test records."""
    with get_connection(db_path) as conn:
        if user_id:
            uid = str(user_id)
            fertilizers = conn.execute(
                """
                SELECT fertilizer_id, name, type, manufacturer_or_source
                FROM Fertilizer
                WHERE sync_status = 'pending' AND user_id = ?
                """,
                (uid,),
            ).fetchall()

            records = conn.execute(
                """
                SELECT record_id, fertilizer_id, nitrogen_value, phosphorus_value, potassium_value, ph_level, timestamp
                FROM Test_Record
                WHERE sync_status = 'pending' AND user_id = ?
                """,
                (uid,),
            ).fetchall()
        else:
            fertilizers = conn.execute("""
                SELECT fertilizer_id, name, type, manufacturer_or_source
                FROM Fertilizer
                WHERE sync_status = 'pending'
            """).fetchall()

            records = conn.execute("""
                SELECT record_id, fertilizer_id, nitrogen_value, phosphorus_value, potassium_value, ph_level, timestamp
                FROM Test_Record
                WHERE sync_status = 'pending'
            """).fetchall()

    return fertilizers, records


def mark_fertilizer_synced(fertilizer_id, db_path=DB_PATH):
    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE Fertilizer SET sync_status = 'synced' WHERE fertilizer_id = ?",
            (fertilizer_id,),
        )
        conn.commit()


def mark_record_synced(record_id, db_path=DB_PATH):
    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE Test_Record SET sync_status = 'synced' WHERE record_id = ?",
            (record_id,),
        )
        conn.commit()


def get_user_details(username, db_path=DB_PATH):
    """Return (user_id, username, email, role, date_joined, sync_status) or None."""
    if not username:
        return None
    try:
        with get_connection(db_path) as conn:
            return conn.execute(
                """
                SELECT user_id, username, email, role, date_joined, sync_status
                FROM User
                WHERE username = ?
                LIMIT 1
                """,
                (username,),
            ).fetchone()
    except sqlite3.OperationalError:
        return None


def close_user_session(user_id, db_path=DB_PATH):
    """Record logout_time on the most recent active Session row for this user."""
    if not user_id:
        return
    now = datetime.now().isoformat(timespec="seconds")
    try:
        with get_connection(db_path) as conn:
            conn.execute(
                """
                UPDATE Session
                SET logout_time = ?, sync_status = 'pending'
                WHERE session_id = (
                    SELECT session_id FROM Session
                    WHERE user_id = ? AND logout_time IS NULL
                    ORDER BY login_time DESC
                    LIMIT 1
                )
                """,
                (now, user_id),
            )
            conn.commit()
    except sqlite3.OperationalError:
        pass


def _hash_local_pw(raw_password):
    return hashlib.sha256(raw_password.encode("utf-8")).hexdigest()


def upsert_synced_user(
    user_id, username, email="", raw_password="", role="operator", date_joined=None, db_path=DB_PATH
):
    """Cache a backend-verified user in local SQLite while preserving saved auto_sync preferences."""
    joined = date_joined or datetime.now().isoformat(timespec="seconds")
    pw_hash = _hash_local_pw(raw_password) if raw_password else ""
    saved_auto_sync = 1 if get_user_auto_sync(user_id=user_id, username=username, db_path=db_path) else 0

    with get_connection(db_path) as conn:
        existing = conn.execute("SELECT user_id FROM User WHERE username = ?", (username,)).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE User
                SET user_id = ?,
                    email = COALESCE(NULLIF(?, ''), email),
                    password = COALESCE(NULLIF(?, ''), password),
                    role = ?,
                    sync_status = 'synced'
                WHERE username = ?
                """,
                (str(user_id), email, pw_hash, role, username),
            )
        else:
            conn.execute(
                """
                INSERT INTO User (user_id, username, email, password, role, date_joined, auto_sync, sync_status)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'synced')
                """,
                (str(user_id), username, email, pw_hash, role, joined, saved_auto_sync),
            )
        conn.commit()


def verify_local_user(username, raw_password, db_path=DB_PATH):
    """Offline fallback login check against cached local User rows."""
    pw_hash = _hash_local_pw(raw_password)
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT user_id, username, password, role FROM User WHERE username = ?",
            (username,),
        ).fetchone()
    if not row:
        return None
    uid, uname, stored_pw, role = row
    if stored_pw in (pw_hash, raw_password):
        return {"user_id": uid, "username": uname, "role": role}
    return None


def record_local_session(user_id, session_id=None, sync_status="synced", db_path=DB_PATH):
    sid = str(session_id or uuid.uuid4())
    now = datetime.now().isoformat(timespec="seconds")
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO Session (session_id, user_id, device_type, login_time, logout_time, sync_status)
            VALUES (?, ?, 'pi_native', ?, NULL, ?)
            """,
            (sid, str(user_id), now, sync_status),
        )
        conn.commit()
    return sid


def claim_orphan_records(user_id, db_path=DB_PATH):
    """Assign any offline fertilizers and test records taken before login to the logged-in user_id."""
    if not user_id:
        return
    uid = str(user_id)
    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE Fertilizer SET user_id = ? WHERE user_id IS NULL OR user_id = ''",
            (uid,),
        )
        conn.execute(
            "UPDATE Test_Record SET user_id = ? WHERE user_id IS NULL OR user_id = ''",
            (uid,),
        )
        conn.commit()


def upsert_remote_fertilizer(fert_dict, default_user_id=None, db_path=DB_PATH):
    fid = str(fert_dict.get("fertilizer_id") or fert_dict.get("id") or "")
    if not fid:
        return
    raw_user = fert_dict.get("user") if "user" in fert_dict else fert_dict.get("user_id", default_user_id)
    uid = str(raw_user) if raw_user else None
    date_reg = fert_dict.get("date_registered") or datetime.now().isoformat(timespec="seconds")
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO Fertilizer (
                fertilizer_id, user_id, name, type, manufacturer_or_source, date_registered, sync_status
            )
            VALUES (?, ?, ?, ?, ?, ?, 'synced')
            ON CONFLICT(fertilizer_id) DO UPDATE SET
                user_id = COALESCE(excluded.user_id, Fertilizer.user_id),
                name = excluded.name,
                type = excluded.type,
                manufacturer_or_source = excluded.manufacturer_or_source,
                sync_status = 'synced'
            """,
            (
                fid,
                uid,
                fert_dict.get("name", "Unnamed Sample"),
                fert_dict.get("type", "Organic"),
                fert_dict.get("manufacturer_or_source", "Cloud"),
                date_reg,
            ),
        )
        conn.commit()


def upsert_remote_test_record(rec_dict, default_user_id=None, db_path=DB_PATH):
    rid = str(rec_dict.get("record_id") or rec_dict.get("id") or "")
    fid = str(rec_dict.get("fertilizer") or rec_dict.get("fertilizer_id") or "")
    uid = str(rec_dict.get("user") or rec_dict.get("user_id") or default_user_id or "")
    if not rid:
        return
    now_str = datetime.now().isoformat(timespec="seconds")
    with get_connection(db_path) as conn:
        if fid:
            conn.execute(
                """
                INSERT OR IGNORE INTO Fertilizer (
                    fertilizer_id, user_id, name, type, manufacturer_or_source, date_registered, sync_status
                )
                VALUES (?, ?, 'Cloud Sample', 'Organic', 'Cloud', ?, 'synced')
                """,
                (fid, uid or None, now_str),
            )
        conn.execute(
            """
            INSERT OR IGNORE INTO Test_Record (
                record_id, user_id, fertilizer_id,
                nitrogen_value, phosphorus_value, potassium_value, ph_level,
                timestamp, sync_status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'synced')
            """,
            (
                rid,
                uid or None,
                fid or None,
                float(rec_dict.get("nitrogen_value", 0.0)),
                float(rec_dict.get("phosphorus_value", 0.0)),
                float(rec_dict.get("potassium_value", 0.0)),
                float(rec_dict.get("ph_level", 7.0)),
                rec_dict.get("timestamp") or now_str,
            ),
        )
        conn.commit()