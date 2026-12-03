import requests
from db_helper import (
    upsert_synced_user,
    verify_local_user,
    record_local_session,
    claim_orphan_records,
    get_unsynced_data,
    mark_fertilizer_synced,
    mark_record_synced,
    upsert_remote_fertilizer,
    upsert_remote_test_record,
)

API_BASE_URL = "https://spade-backend-ziuf.onrender.com/api"
TIMEOUT_SEC = 25


def login_account(username, password):
    """Authenticate via LoginView (/api/auth/login/) with offline SQLite fallback."""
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


def _auth_request(method, url, controller, **kwargs):
    token = getattr(controller, "access_token", None)
    if not token:
        return None

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    res = requests.request(method, url, headers=headers, timeout=TIMEOUT_SEC, **kwargs)

    if res.status_code == 401:
        new_token = refresh_access_token(controller)
        if new_token:
            headers["Authorization"] = f"Bearer {new_token}"
            res = requests.request(method, url, headers=headers, timeout=TIMEOUT_SEC, **kwargs)

    return res


def sync_all_data(controller):
    """Two-way sync: push pending local rows up, then pull the user's cloud records down."""
    if not getattr(controller, "access_token", None):
        return False, 0, 0, "Offline / Not logged in"

    user_id = getattr(controller, "current_user_id", None)
    claim_orphan_records(user_id)
    ferts, records = get_unsynced_data(user_id=user_id)

    pushed = 0
    pulled = 0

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

        # 3. Pull Fertilizers belonging to the logged-in user (plus global presets)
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

        # 4. Pull Test_Records belonging to the logged-in user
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

        return True, pushed, pulled, f"Synced ↑{pushed} ↓{pulled}"

    except requests.RequestException:
        return False, pushed, pulled, "Sync failed (check Wi-Fi)"