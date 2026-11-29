"""Simple form validation: easy to explain during a DBMS viva."""
from datetime import date


def worker_payload(form):
    """Return (data, errors). Unique constraints also run at the database level."""
    errors = []
    data = {
        "factory_id": form.get("factory_id", "").strip(),
        "worker_code": form.get("worker_code", "").strip().upper(),
        "full_name": form.get("full_name", "").strip(),
        "phone": form.get("phone", "").strip(),
        "email": form.get("email", "").strip(),
        "joining_date": form.get("joining_date", "").strip(),
        "department_id": form.get("department_id", "").strip(),
        "designation_id": form.get("designation_id", "").strip(),
        "employment_status": form.get("employment_status", "ACTIVE").strip(),
    }

    if not data["worker_code"] or len(data["worker_code"]) > 25:
        errors.append("Worker ID is required (maximum 25 characters).")
    if not data["full_name"] or len(data["full_name"]) > 150:
        errors.append("Worker name is required (maximum 150 characters).")
    if len(data["phone"]) > 20:
        errors.append("Phone must be at most 20 characters.")
    if len(data["email"]) > 150 or (data["email"] and "@" not in data["email"]):
        errors.append("Enter a valid email address or leave blank.")
    try:
        data["joining_date"] = date.fromisoformat(data["joining_date"])
    except ValueError:
        errors.append("Joining date must be valid (YYYY-MM-DD).")
    for key in ("factory_id", "department_id", "designation_id"):
        try:
            data[key] = int(data[key])
            if data[key] <= 0:
                raise ValueError()
        except ValueError:
            errors.append(f"Select a valid {key.replace('_id', '').replace('_', ' ')}.")
    if data["employment_status"] not in ("ACTIVE", "ON_LEAVE", "RESIGNED", "INACTIVE"):
        errors.append("Invalid employment status.")
    return data, errors


def department_payload(form):
    errors = []
    name = form.get("department_name", "").strip()
    if not name or len(name) > 100:
        errors.append("Department name is required (maximum 100 characters).")
    try:
        factory_id = int(form.get("factory_id", ""))
        if factory_id <= 0:
            raise ValueError()
    except ValueError:
        factory_id = None
        errors.append("Select a valid factory.")
    return {"department_name": name, "factory_id": factory_id}, errors
