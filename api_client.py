import threading
import requests
from db_helper import (
    upsert_synced_user,
    verify_local_user,
    record_local_session,
    claim_orphan_records,
    get_unsynced_data,
    get_deleted_test_records,
    purge_deleted_test_record,
    mark_fertilizer_synced,
    mark_record_synced,
    upsert_remote_fertilizer,
    upsert_remote_test_record,
)

API_BASE_URL = "https://spade-backend-ziuf.onrender.com/api"
TIMEOUT_SEC = 45

# In-memory session credential cache (never written in plaintext to disk)
_RUNTIME_CREDENTIALS = {}
_SYNC_LOCK = threading.Lock()


def login_account(username, password):
    """Authenticate via LoginView (/api/auth/login/) with offline SQLite fallback."""
    if username and password:
        _RUNTIME_CREDENTIALS[username] = password

    try:
        res = requests.post(
            f"{API_BASE_URL}/auth/login/",
            json={
                "username": username,
                "password": password,
                "device_type": "pi_native",
            },
            timeout=TIMEOUT_SEC,
        )
        if res.status_code == 200:
            data = res.json()
            user_id = str(data.get("user_id", ""))
            uname = data.get("username", username)
            role = data.get("role", "operator")
            session_id = data.get("session_id")

            if uname and password:
                _RUNTIME_CREDENTIALS[uname] = password

            upsert_synced_user(user_id, uname, raw_password=password, role=role)
            record_local_session(user_id, session_id=session_id, sync_status="synced")
            claim_orphan_records(user_id)

            return True, {
                "access_token": data.get("access"),
                "refresh_token": data.get("refresh"),
                "user_id": user_id,
                "username": uname,
                "role": role,
                "offline": False,
            }

        try:
            detail = res.json().get("detail", "Invalid username or password.")
        except Exception:
            detail = f"Login failed (HTTP {res.status_code})."
        return False, str(detail)

    except requests.RequestException:
        cached = verify_local_user(username, password)
        if cached:
            record_local_session(cached["user_id"], sync_status="pending")
            claim_orphan_records(cached["user_id"])
            return True, {
                "access_token": None,
                "refresh_token": None,
                "user_id": cached["user_id"],
                "username": cached["username"],
                "role": cached["role"],
                "offline": True,
            }
        return False, "No internet connection and no cached account found."


def register_account(username, password, email=""):
    """Create a new account via RegisterView (/api/auth/register/) and log in."""
    payload = {
        "username": username,
        "password": password,
    }
    if email:
        payload["email"] = email

    try:
        res = requests.post(
            f"{API_BASE_URL}/auth/register/",
            json=payload,
            timeout=TIMEOUT_SEC,
        )
        if res.status_code in (200, 201):
            user_data = res.json()
            uid = str(user_data.get("user_id") or user_data.get("id") or "")
            upsert_synced_user(uid, username, email=email, raw_password=password)
            return login_account(username, password)

        try:
            err_json = res.json()
            first_err = next(iter(err_json.values()))
            if isinstance(first_err, list):
                first_err = first_err[0]
            return False, str(first_err)
        except Exception:
            return False, f"Registration failed (HTTP {res.status_code})."

    except requests.RequestException:
        return False, "Cannot reach server. Connect to Wi-Fi to register."


def refresh_access_token(controller):
    """Refresh an expired JWT access token via /api/auth/refresh/."""
    refresh = getattr(controller, "refresh_token", None)
    if not refresh:
        return None
    try:
        res = requests.post(
            f"{API_BASE_URL}/auth/refresh/",
            json={"refresh": refresh},
            timeout=TIMEOUT_SEC,
        )
        if res.status_code == 200:
            new_access = res.json().get("access")
            controller.access_token = new_access
            return new_access
    except requests.RequestException:
        pass
    return None


def _ensure_authenticated(controller):
    """
    Guarantees controller.access_token is populated before syncing.
    Silently re-authenticates if the user logged in offline or their refresh token expired.
    """
    if getattr(controller, "access_token", None):
        return True, "OK"

    if refresh_access_token(controller):
        return True, "OK"

    username = getattr(controller, "current_user", None)
    password = _RUNTIME_CREDENTIALS.get(username) if username else None
    if not username or not password:
        return False, "Re-login req."

    ok, result = login_account(username, password)
    if ok and not result.get("offline") and result.get("access_token"):
        controller.access_token = result["access_token"]
        controller.refresh_token = result.get("refresh_token")
        controller.current_user_id = result.get("user_id") or getattr(
            controller, "current_user_id", None
        )
        return True, "OK"

    if ok and result.get("offline"):
        return False, "Offline"

    return False, "Auth failed"


def _auth_request(method, url, controller, **kwargs):
    token = getattr(controller, "access_token", None)
    if not token:
        ok, _ = _ensure_authenticated(controller)
        if not ok:
            return None
        token = getattr(controller, "access_token", None)

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    res = requests.request(method, url, headers=headers, timeout=TIMEOUT_SEC, **kwargs)

    if res.status_code == 401:
        new_token = refresh_access_token(controller)
        if not new_token:
            controller.access_token = None
            controller.refresh_token = None
            ok, _ = _ensure_authenticated(controller)
            new_token = getattr(controller, "access_token", None) if ok else None

        if new_token:
            headers["Authorization"] = f"Bearer {new_token}"
            res = requests.request(method, url, headers=headers, timeout=TIMEOUT_SEC, **kwargs)

    return res


def sync_all_data(controller):
    """Thread-safe two-way sync: pushes pending rows & deletions, then pulls cloud rows."""
    if not _SYNC_LOCK.acquire(blocking=False):
        return True, 0, 0, "Syncing..."

    try:
        authed, auth_status = _ensure_authenticated(controller)
        if not authed:
            return False, 0, 0, auth_status

        user_id = getattr(controller, "current_user_id", None)
        claim_orphan_records(user_id)
        ferts, records = get_unsynced_data(user_id=user_id)
        deleted_ids = get_deleted_test_records(user_id=user_id)

        pushed = 0
        pulled = 0
        deleted = 0

        try:
            # 1. Push pending Fertilizers first (foreign key dependency)
            for fid, name, ftype, source in ferts:
                res = _auth_request(
                    "POST",
                    f"{API_BASE_URL}/fertilizers/",
                    controller,
                    json={
                        "fertilizer_id": fid,
                        "name": name,
                        "type": ftype,
                        "manufacturer_or_source": source,
                    },
                )
                if res is not None and (
                    res.status_code in (200, 201)
                    or (res.status_code == 400 and "already exists" in res.text.lower())
                ):
                    mark_fertilizer_synced(fid)

            # 2. Push pending Test_Records
            for rid, fid, n_val, p_val, k_val, ph_val, ts in records:
                payload = {
                    "record_id": rid,
                    "fertilizer": fid,
                    "nitrogen_value": n_val,
                    "phosphorus_value": p_val,
                    "potassium_value": k_val,
                    "ph_level": ph_val,
                }
                if ts:
                    payload["timestamp"] = ts
                if user_id:
                    payload["user"] = user_id

                res = _auth_request("POST", f"{API_BASE_URL}/test-records/", controller, json=payload)
                if res is not None and (
                    res.status_code in (200, 201)
                    or (res.status_code == 400 and "already exists" in res.text.lower())
                ):
                    mark_record_synced(rid)
                    pushed += 1

            # 3. Push queued Test_Record deletions BEFORE pulling from cloud
            for rid in deleted_ids:
                res = _auth_request(
                    "DELETE",
                    f"{API_BASE_URL}/test-records/{rid}/",
                    controller,
                )
                if res is not None and res.status_code in (200, 204, 404):
                    purge_deleted_test_record(rid)
                    deleted += 1

            # 4. Pull Fertilizers belonging to the logged-in user (plus global presets)
            res_f = _auth_request("GET", f"{API_BASE_URL}/fertilizers/", controller)
            if res_f is not None and res_f.status_code == 200:
                items = res_f.json()
                if isinstance(items, dict) and "results" in items:
                    items = items["results"]
                for item in items:
                    fert_user = item.get("user") if "user" in item else item.get("user_id")
                    if user_id and fert_user and str(fert_user) != str(user_id):
                        continue
                    upsert_remote_fertilizer(item, default_user_id=user_id)

            # 5. Pull Test_Records belonging to the logged-in user
            res_r = _auth_request("GET", f"{API_BASE_URL}/test-records/", controller)
            if res_r is not None and res_r.status_code == 200:
                items = res_r.json()
                if isinstance(items, dict) and "results" in items:
                    items = items["results"]
                for item in items:
                    rec_user = str(item.get("user") or item.get("user_id") or "")
                    if user_id and rec_user and rec_user != str(user_id):
                        continue
                    upsert_remote_test_record(item, default_user_id=user_id)
                    pulled += 1

            summary = f"Synced ↑{pushed} ↓{pulled}"
            if deleted > 0:
                summary += f" -{deleted}"
            return True, pushed, pulled, summary

        except requests.RequestException:
            return False, pushed, pulled, "Offline"
    finally:
        _SYNC_LOCK.release()