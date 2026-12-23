"""Read-only PMU CRM agenda connector."""
import json
import os
import re
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen


CRM_URL = "https://rococo-smakager-242521.netlify.app/"
SUPABASE_URL = "https://rasgjlasfcmxmqvzuyxe.supabase.co"
SUPABASE_PUBLISHABLE_KEY = "sb_publishable_2zFW3wSCCZcQ1pDafnoSCA_rsWWHzpB"
DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")


def _safe_token():
    token = os.environ.get("PMU_ACCESS_TOKEN", "").strip()
    if not re.fullmatch(r"[A-Za-z0-9._~-]{16,4096}", token):
        return None
    return token


def read_agenda(day=None):
    if day is None:
        day = date.today().isoformat()
    if not isinstance(day, str) or not DATE_RE.fullmatch(day):
        raise ValueError("Invalid agenda date")
    try:
        parsed = date.fromisoformat(day)
    except ValueError:
        raise ValueError("Invalid agenda date")
    token = _safe_token()
    if token is None:
        return {"quality": "not_configured", "day": day, "appointments": [], "crm_url": CRM_URL}

    start = datetime.combine(parsed, datetime.min.time(), tzinfo=timezone.utc)
    end = start + timedelta(days=1)
    params = [
        ("select", "id,starts_at,ends_at,service,status"),
        ("starts_at", "gte." + start.isoformat().replace("+00:00", "Z")),
        ("starts_at", "lt." + end.isoformat().replace("+00:00", "Z")),
        ("status", "not.in.(cancelled,no_show)"),
        ("order", "starts_at.asc"),
        ("limit", "50"),
    ]
    query = urlencode(params)
    url = SUPABASE_URL + "/rest/v1/appointments?" + query
    request = Request(
        url,
        method="GET",
        headers={
            "Accept": "application/json",
            "Authorization": "Bearer " + token,
            "apikey": SUPABASE_PUBLISHABLE_KEY,
        },
    )
    try:
        with urlopen(request, timeout=8) as response:
            if response.status != 200:
                return {"quality": "unavailable", "day": day, "appointments": [], "crm_url": CRM_URL}
            body = response.read(65537)
            if len(body) > 65536:
                return {"quality": "invalid_response", "day": day, "appointments": [], "crm_url": CRM_URL}
            rows = json.loads(body)
    except Exception:
        return {"quality": "unavailable", "day": day, "appointments": [], "crm_url": CRM_URL}

    if not isinstance(rows, list) or len(rows) > 50:
        return {"quality": "invalid_response", "day": day, "appointments": [], "crm_url": CRM_URL}

    appointments = []
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        appointment_id = row.get("id")
        starts_at = row.get("starts_at")
        service = row.get("service")
        status = row.get("status")
        if (
            not isinstance(appointment_id, str)
            or not re.fullmatch(r"[0-9a-fA-F-]{36}", appointment_id)
            or not isinstance(starts_at, str)
            or not isinstance(service, str)
            or len(service) > 160
        ):
            continue
        try:
            stamp = datetime.fromisoformat(starts_at.replace("Z", "+00:00"))
        except ValueError:
            continue
        if stamp.tzinfo is None:
            continue
        key = appointment_id
        if key in seen:
            continue
        seen.add(key)
        appointments.append({
            "id": appointment_id,
            "time": stamp.strftime("%H:%M"),
            "service": re.sub(r"[\r\n\t]", " ", service).strip()[:160],
            "status": status if status in ("pending", "confirmed", "completed") else "scheduled",
        })
    appointments.sort(key=lambda item: item["time"])
    return {"quality": "valid", "day": day, "appointments": appointments, "crm_url": CRM_URL}
