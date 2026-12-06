import re
from datetime import datetime, timedelta, timezone
from typing import Any

from pymongo import DESCENDING
from pymongo.errors import DuplicateKeyError

from .config import settings
from .database import get_db, parse_object_id, serialize_doc, utc_now, utc_now_iso
from .security import hash_password, verify_password

VALID_ROLES = {"admin", "medico", "recepcion"}
VALID_APPOINTMENT_STATUSES = {"agendada", "confirmada", "atendida", "cancelada", "no_asistio"}
VALID_PAYMENT_METHODS = {"efectivo", "tarjeta", "transferencia"}
VALID_PERIODS = {"dia", "semana", "mes", "todo"}


class DomainError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _parse_oid(raw_id: str, entity_name: str):
    try:
        return parse_object_id(raw_id, entity_name)
    except ValueError as exc:
        raise DomainError(str(exc), status_code=400) from exc


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def _ensure_patient_exists(patient_id: str) -> None:
    oid = _parse_oid(patient_id, "paciente")
    if get_db().patients.find_one({"_id": oid}, {"_id": 1}) is None:
        raise DomainError(f"No existe el paciente con ID '{patient_id}'.", status_code=404)


def _ensure_user_exists(user_id: str, label: str = "usuario") -> None:
    oid = _parse_oid(user_id, label)
    if get_db().users.find_one({"_id": oid}, {"_id": 1}) is None:
        raise DomainError(f"No existe el {label} con ID '{user_id}'.", status_code=404)


def _ensure_appointment_exists(appointment_id: str) -> None:
    oid = _parse_oid(appointment_id, "cita")
    if get_db().appointments.find_one({"_id": oid}, {"_id": 1}) is None:
        raise DomainError(f"No existe la cita con ID '{appointment_id}'.", status_code=404)


def _ensure_consultation_exists(consultation_id: str) -> None:
    oid = _parse_oid(consultation_id, "consulta")
    if get_db().consultations.find_one({"_id": oid}, {"_id": 1}) is None:
        raise DomainError(f"No existe la consulta con ID '{consultation_id}'.", status_code=404)


def _compute_shift_metrics(shift_doc: dict[str, Any]) -> dict[str, Any]:
    shift_id = str(shift_doc["_id"])
    payments = list(get_db().payments.find({"shift_id": shift_id}))

    totales = {"efectivo": 0.0, "tarjeta": 0.0, "transferencia": 0.0}
    for pay in payments:
        metodo = pay.get("metodo_pago", "")
        monto = float(pay.get("monto", 0.0))
        if metodo in totales:
            totales[metodo] = round(totales[metodo] + monto, 2)

    total_ingresos = round(sum(totales.values()), 2)
    inicio_dt = _parse_iso(shift_doc.get("hora_inicio"))
    fin_dt = _parse_iso(shift_doc.get("hora_cierre")) or utc_now()
    duracion_minutos = 0.0
    if inicio_dt is not None:
        duracion_minutos = round(max((fin_dt - inicio_dt).total_seconds() / 60.0, 0.0), 2)

    serialized = serialize_doc(shift_doc)
    assert serialized is not None
    serialized["cantidad_cobros"] = len(payments)
    serialized["total_efectivo"] = totales["efectivo"]
    serialized["total_tarjeta"] = totales["tarjeta"]
    serialized["total_transferencia"] = totales["transferencia"]
    serialized["total_ingresos"] = total_ingresos
    serialized["duracion_minutos"] = duracion_minutos
    return serialized


# ==================== AUTH ====================
def initial_setup(nombre: str, usuario: str, password: str, confirm_password: str) -> dict[str, Any]:
    if password != confirm_password:
        raise DomainError("Las contrasenas no coinciden.", status_code=400)
    db = get_db()
    if db.users.count_documents({}) > 0:
        raise DomainError(
            "La configuracion inicial ya fue completada. Inicie sesion con una cuenta existente.",
            status_code=409,
        )
    return create_user(
        {
            "nombre": nombre,
            "usuario": usuario,
            "password": password,
            "rol": "admin",
            "activo": True,
        }
    )


def authenticate_user(usuario: str, password: str, client_ip: str = "local") -> dict[str, Any]:
    db = get_db()
    username_clean = usuario.strip().lower()
    identifier = f"{username_clean}@{client_ip}"
    now = utc_now()

    rate_doc = db.login_rate_limits.find_one({"identificador": identifier})
    if rate_doc and rate_doc.get("bloqueado_hasta"):
        lock_until = _parse_iso(rate_doc["bloqueado_hasta"])
        if lock_until and lock_until > now:
            remaining = int((lock_until - now).total_seconds() // 60) + 1
            raise DomainError(
                f"Cuenta bloqueada temporalmente por intentos fallidos. Intente de nuevo en {remaining} min.",
                status_code=429,
            )

    user_doc = db.users.find_one({"usuario": username_clean})
    if not user_doc or not verify_password(password, user_doc.get("password_hash", "")):
        attempts = (rate_doc.get("intentos_fallidos", 0) if rate_doc else 0) + 1
        bloqueado_hasta = None
        if attempts >= settings.LOGIN_MAX_ATTEMPTS:
            bloqueado_hasta = (now + timedelta(minutes=settings.LOGIN_LOCKOUT_MINUTES)).isoformat().replace(
                "+00:00", "Z"
            )
        db.login_rate_limits.update_one(
            {"identificador": identifier},
            {
                "$set": {
                    "identificador": identifier,
                    "intentos_fallidos": attempts,
                    "bloqueado_hasta": bloqueado_hasta,
                    "updated_at": utc_now_iso(),
                }
            },
            upsert=True,
        )
        raise DomainError("Usuario o contrasena incorrectos.", status_code=401)

    if not user_doc.get("activo", True):
        raise DomainError("La cuenta de usuario esta desactivada.", status_code=403)

    db.login_rate_limits.delete_one({"identificador": identifier})
    serialized = serialize_doc(user_doc, exclude={"password_hash"})
    assert serialized is not None
    return serialized


# ==================== USERS ====================
def list_users(rol: str | None = None, activo: bool | None = None) -> list[dict[str, Any]]:
    query: dict[str, Any] = {}
    if rol is not None:
        if rol not in VALID_ROLES:
            raise DomainError(f"Rol invalido: '{rol}'.", status_code=400)
        query["rol"] = rol
    if activo is not None:
        query["activo"] = activo

    docs = get_db().users.find(query).sort("created_at", DESCENDING)
    return [serialize_doc(doc, exclude={"password_hash"}) for doc in docs if doc is not None]


def get_user(user_id: str) -> dict[str, Any]:
    oid = _parse_oid(user_id, "usuario")
    doc = get_db().users.find_one({"_id": oid})
    if doc is None:
        raise DomainError(f"Usuario con ID '{user_id}' no encontrado.", status_code=404)
    serialized = serialize_doc(doc, exclude={"password_hash"})
    assert serialized is not None
    return serialized


def create_user(data: dict[str, Any]) -> dict[str, Any]:
    username = data["usuario"].strip().lower()
    rol = data.get("rol", "recepcion")
    if rol not in VALID_ROLES:
        raise DomainError(f"Rol invalido '{rol}'. Roles validos: admin, medico, recepcion.", status_code=400)
    if len(data["password"]) < 6:
        raise DomainError("La contrasena debe tener al menos 6 caracteres.", status_code=400)

    now = utc_now_iso()
    doc = {
        "nombre": data["nombre"].strip(),
        "usuario": username,
        "password_hash": hash_password(data["password"]),
        "rol": rol,
        "activo": bool(data.get("activo", True)),
        "created_at": now,
        "updated_at": now,
    }
    try:
        res = get_db().users.insert_one(doc)
    except DuplicateKeyError as exc:
        raise DomainError(f"El nombre de usuario '{username}' ya esta en uso.", status_code=409) from exc

    doc["_id"] = res.inserted_id
    serialized = serialize_doc(doc, exclude={"password_hash"})
    assert serialized is not None
    return serialized


def update_user(user_id: str, data: dict[str, Any]) -> dict[str, Any]:
    oid = _parse_oid(user_id, "usuario")
    updates: dict[str, Any] = {}

    if data.get("nombre") is not None:
        updates["nombre"] = data["nombre"].strip()
    if data.get("usuario") is not None:
        updates["usuario"] = data["usuario"].strip().lower()
    if data.get("rol") is not None:
        if data["rol"] not in VALID_ROLES:
            raise DomainError(f"Rol invalido: '{data['rol']}'.", status_code=400)
        updates["rol"] = data["rol"]
    if data.get("activo") is not None:
        updates["activo"] = bool(data["activo"])
    if data.get("password") is not None:
        if len(data["password"]) < 6:
            raise DomainError("La contrasena debe tener al menos 6 caracteres.", status_code=400)
        updates["password_hash"] = hash_password(data["password"])

    if not updates:
        return get_user(user_id)

    updates["updated_at"] = utc_now_iso()
    try:
        res = get_db().users.update_one({"_id": oid}, {"$set": updates})
    except DuplicateKeyError as exc:
        raise DomainError(f"El nombre de usuario '{updates.get('usuario')}' ya esta en uso.", status_code=409) from exc

    if res.matched_count == 0:
        raise DomainError(f"Usuario con ID '{user_id}' no encontrado.", status_code=404)
    return get_user(user_id)


def deactivate_user(user_id: str) -> dict[str, Any]:
    return update_user(user_id, {"activo": False})


def delete_user(user_id: str) -> bool:
    oid = _parse_oid(user_id, "usuario")
    res = get_db().users.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise DomainError(f"Usuario con ID '{user_id}' no encontrado.", status_code=404)
    return True


# ==================== PATIENTS ====================
def list_patients(search: str | None = None) -> list[dict[str, Any]]:
    query: dict[str, Any] = {}
    if search and search.strip():
        pattern = re.escape(search.strip())
        regex = {"$regex": pattern, "$options": "i"}
        query["$or"] = [
            {"nombre_completo": regex},
            {"telefono": regex},
            {"correo": regex},
        ]
    docs = get_db().patients.find(query).sort("fecha_registro", DESCENDING)
    return [serialize_doc(doc) for doc in docs if doc is not None]


def get_patient(patient_id: str) -> dict[str, Any]:
    oid = _parse_oid(patient_id, "paciente")
    doc = get_db().patients.find_one({"_id": oid})
    if doc is None:
        raise DomainError(f"Paciente con ID '{patient_id}' no encontrado.", status_code=404)
    serialized = serialize_doc(doc)
    assert serialized is not None
    return serialized


def create_patient(data: dict[str, Any]) -> dict[str, Any]:
    now = utc_now_iso()
    doc = {
        "nombre_completo": data["nombre_completo"].strip(),
        "fecha_nacimiento": data.get("fecha_nacimiento", "").strip(),
        "genero": data.get("genero", "").strip(),
        "tipo_sangre": data.get("tipo_sangre", "").strip(),
        "telefono": data.get("telefono", "").strip(),
        "correo": data.get("correo", "").strip(),
        "direccion": data.get("direccion", "").strip(),
        "alergias": data.get("alergias", "").strip(),
        "historial_medico": data.get("historial_medico", "").strip(),
        "motivo_consulta": data.get("motivo_consulta", "").strip(),
        "notas": data.get("notas", "").strip(),
        "fecha_registro": now,
        "updated_at": now,
    }
    res = get_db().patients.insert_one(doc)
    doc["_id"] = res.inserted_id
    serialized = serialize_doc(doc)
    assert serialized is not None
    return serialized


def update_patient(patient_id: str, data: dict[str, Any]) -> dict[str, Any]:
    oid = _parse_oid(patient_id, "paciente")
    allowed_fields = {
        "nombre_completo",
        "fecha_nacimiento",
        "genero",
        "tipo_sangre",
        "telefono",
        "correo",
        "direccion",
        "alergias",
        "historial_medico",
        "motivo_consulta",
        "notas",
    }
    updates = {
        k: v.strip() if isinstance(v, str) else v
        for k, v in data.items()
        if k in allowed_fields and v is not None
    }
    if not updates:
        return get_patient(patient_id)

    updates["updated_at"] = utc_now_iso()
    res = get_db().patients.update_one({"_id": oid}, {"$set": updates})
    if res.matched_count == 0:
        raise DomainError(f"Paciente con ID '{patient_id}' no encontrado.", status_code=404)
    return get_patient(patient_id)


def delete_patient(patient_id: str) -> bool:
    oid = _parse_oid(patient_id, "paciente")
    res = get_db().patients.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise DomainError(f"Paciente con ID '{patient_id}' no encontrado.", status_code=404)
    return True


# ==================== APPOINTMENTS ====================
def list_appointments(
    patient_id: str | None = None,
    fecha: str | None = None,
    estado: str | None = None,
) -> list[dict[str, Any]]:
    query: dict[str, Any] = {}
    if patient_id:
        query["patient_id"] = patient_id
    if fecha:
        query["fecha"] = fecha
    if estado:
        if estado not in VALID_APPOINTMENT_STATUSES:
            raise DomainError(f"Estado de cita invalido: '{estado}'.", status_code=400)
        query["estado"] = estado
    docs = get_db().appointments.find(query).sort([("fecha", 1), ("hora", 1)])
    return [serialize_doc(doc) for doc in docs if doc is not None]


def list_today_appointments() -> list[dict[str, Any]]:
    today = utc_now().strftime("%Y-%m-%d")
    return list_appointments(fecha=today)


def get_appointment(appointment_id: str) -> dict[str, Any]:
    oid = _parse_oid(appointment_id, "cita")
    doc = get_db().appointments.find_one({"_id": oid})
    if doc is None:
        raise DomainError(f"Cita con ID '{appointment_id}' no encontrada.", status_code=404)
    serialized = serialize_doc(doc)
    assert serialized is not None
    return serialized


def create_appointment(data: dict[str, Any]) -> dict[str, Any]:
    _ensure_patient_exists(data["patient_id"])
    if data.get("user_id"):
        _ensure_user_exists(data["user_id"], "usuario")

    estado = data.get("estado", "agendada")
    if estado not in VALID_APPOINTMENT_STATUSES:
        raise DomainError(f"Estado de cita invalido: '{estado}'.", status_code=400)

    # Validar conflicto de horario exacto en citas activas (agendada / confirmada)
    conflict = get_db().appointments.find_one(
        {
            "fecha": data["fecha"],
            "hora": data["hora"],
            "estado": {"$in": ["agendada", "confirmada"]},
        }
    )
    if conflict:
        raise DomainError(
            f"Conflicto de horario: ya existe una cita activa el {data['fecha']} a las {data['hora']}.",
            status_code=409,
        )

    now = utc_now_iso()
    doc = {
        "patient_id": data["patient_id"],
        "user_id": data.get("user_id"),
        "fecha": data["fecha"].strip(),
        "hora": data["hora"].strip(),
        "motivo": data["motivo"].strip(),
        "estado": estado,
        "notas": data.get("notas", "").strip(),
        "created_at": now,
        "updated_at": now,
    }
    res = get_db().appointments.insert_one(doc)
    doc["_id"] = res.inserted_id
    serialized = serialize_doc(doc)
    assert serialized is not None
    return serialized


def update_appointment(appointment_id: str, data: dict[str, Any]) -> dict[str, Any]:
    oid = _parse_oid(appointment_id, "cita")
    existing = get_db().appointments.find_one({"_id": oid})
    if existing is None:
        raise DomainError(f"Cita con ID '{appointment_id}' no encontrada.", status_code=404)

    updates: dict[str, Any] = {}
    if data.get("patient_id") is not None:
        _ensure_patient_exists(data["patient_id"])
        updates["patient_id"] = data["patient_id"]
    if data.get("user_id") is not None:
        _ensure_user_exists(data["user_id"], "usuario")
        updates["user_id"] = data["user_id"]
    if data.get("fecha") is not None:
        updates["fecha"] = data["fecha"].strip()
    if data.get("hora") is not None:
        updates["hora"] = data["hora"].strip()
    if data.get("motivo") is not None:
        updates["motivo"] = data["motivo"].strip()
    if data.get("estado") is not None:
        if data["estado"] not in VALID_APPOINTMENT_STATUSES:
            raise DomainError(f"Estado de cita invalido: '{data['estado']}'.", status_code=400)
        updates["estado"] = data["estado"]
    if data.get("notas") is not None:
        updates["notas"] = data["notas"].strip()

    if not updates:
        return get_appointment(appointment_id)

    new_fecha = updates.get("fecha", existing["fecha"])
    new_hora = updates.get("hora", existing["hora"])
    new_estado = updates.get("estado", existing["estado"])
    if new_estado in ("agendada", "confirmada"):
        conflict = get_db().appointments.find_one(
            {
                "_id": {"$ne": oid},
                "fecha": new_fecha,
                "hora": new_hora,
                "estado": {"$in": ["agendada", "confirmada"]},
            }
        )
        if conflict:
            raise DomainError(
                f"Conflicto de horario: ya existe otra cita activa el {new_fecha} a las {new_hora}.",
                status_code=409,
            )

    updates["updated_at"] = utc_now_iso()
    get_db().appointments.update_one({"_id": oid}, {"$set": updates})
    return get_appointment(appointment_id)


def delete_appointment(appointment_id: str) -> bool:
    oid = _parse_oid(appointment_id, "cita")
    res = get_db().appointments.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise DomainError(f"Cita con ID '{appointment_id}' no encontrada.", status_code=404)
    return True


# ==================== CONSULTATIONS ====================
def list_consultations(patient_id: str | None = None, doctor_id: str | None = None) -> list[dict[str, Any]]:
    query: dict[str, Any] = {}
    if patient_id:
        query["patient_id"] = patient_id
    if doctor_id:
        query["doctor_id"] = doctor_id
    docs = get_db().consultations.find(query).sort("fecha", DESCENDING)
    return [serialize_doc(doc) for doc in docs if doc is not None]


def get_consultation(consultation_id: str) -> dict[str, Any]:
    oid = _parse_oid(consultation_id, "consulta")
    doc = get_db().consultations.find_one({"_id": oid})
    if doc is None:
        raise DomainError(f"Consulta con ID '{consultation_id}' no encontrada.", status_code=404)
    serialized = serialize_doc(doc)
    assert serialized is not None
    return serialized


def create_consultation(data: dict[str, Any]) -> dict[str, Any]:
    _ensure_patient_exists(data["patient_id"])
    _ensure_user_exists(data["doctor_id"], "medico")
    if data.get("appointment_id"):
        _ensure_appointment_exists(data["appointment_id"])

    now = utc_now_iso()
    doc = {
        "patient_id": data["patient_id"],
        "doctor_id": data["doctor_id"],
        "appointment_id": data.get("appointment_id"),
        "fecha": data.get("fecha") or now,
        "motivo": data["motivo"].strip(),
        "diagnostico": data["diagnostico"].strip(),
        "tratamiento": data.get("tratamiento", "").strip(),
        "observaciones": data.get("observaciones", "").strip(),
        "created_at": now,
        "updated_at": now,
    }
    res = get_db().consultations.insert_one(doc)
    doc["_id"] = res.inserted_id
    serialized = serialize_doc(doc)
    assert serialized is not None
    return serialized


def update_consultation(consultation_id: str, data: dict[str, Any]) -> dict[str, Any]:
    oid = _parse_oid(consultation_id, "consulta")
    updates: dict[str, Any] = {}

    if data.get("doctor_id") is not None:
        _ensure_user_exists(data["doctor_id"], "medico")
        updates["doctor_id"] = data["doctor_id"]
    if data.get("appointment_id") is not None:
        if data["appointment_id"]:
            _ensure_appointment_exists(data["appointment_id"])
        updates["appointment_id"] = data["appointment_id"]
    for field in ("fecha", "motivo", "diagnostico", "tratamiento", "observaciones"):
        if data.get(field) is not None:
            updates[field] = data[field].strip()

    if not updates:
        return get_consultation(consultation_id)

    updates["updated_at"] = utc_now_iso()
    res = get_db().consultations.update_one({"_id": oid}, {"$set": updates})
    if res.matched_count == 0:
        raise DomainError(f"Consulta con ID '{consultation_id}' no encontrada.", status_code=404)
    return get_consultation(consultation_id)


def delete_consultation(consultation_id: str) -> bool:
    oid = _parse_oid(consultation_id, "consulta")
    res = get_db().consultations.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise DomainError(f"Consulta con ID '{consultation_id}' no encontrada.", status_code=404)
    return True


# ==================== SHIFTS ====================
def list_shifts(user_id: str | None = None, estado: str | None = None) -> list[dict[str, Any]]:
    query: dict[str, Any] = {}
    if user_id:
        query["user_id"] = user_id
    if estado:
        if estado not in ("abierto", "cerrado"):
            raise DomainError(f"Estado de turno invalido: '{estado}'.", status_code=400)
        query["estado"] = estado
    docs = get_db().shifts.find(query).sort("hora_inicio", DESCENDING)
    return [_compute_shift_metrics(doc) for doc in docs]


def get_shift(shift_id: str) -> dict[str, Any]:
    oid = _parse_oid(shift_id, "turno")
    doc = get_db().shifts.find_one({"_id": oid})
    if doc is None:
        raise DomainError(f"Turno con ID '{shift_id}' no encontrado.", status_code=404)
    return _compute_shift_metrics(doc)


def get_active_shift(user_id: str) -> dict[str, Any] | None:
    doc = get_db().shifts.find_one({"user_id": user_id, "estado": "abierto"})
    if doc is None:
        return None
    return _compute_shift_metrics(doc)


def open_shift(user_id: str, notas: str = "") -> dict[str, Any]:
    _ensure_user_exists(user_id, "usuario")
    existing_open = get_db().shifts.find_one({"user_id": user_id, "estado": "abierto"})
    if existing_open is not None:
        raise DomainError(
            "El usuario ya tiene un turno abierto. Debe cerrarlo antes de iniciar otro.",
            status_code=409,
        )

    now = utc_now_iso()
    doc = {
        "user_id": user_id,
        "hora_inicio": now,
        "hora_cierre": None,
        "estado": "abierto",
        "notas": notas.strip(),
        "cantidad_cobros": 0,
        "total_efectivo": 0.0,
        "total_tarjeta": 0.0,
        "total_transferencia": 0.0,
        "total_ingresos": 0.0,
        "duracion_minutos": 0.0,
        "created_at": now,
        "updated_at": now,
    }
    res = get_db().shifts.insert_one(doc)
    doc["_id"] = res.inserted_id
    return _compute_shift_metrics(doc)


def update_shift(shift_id: str, notas: str | None = None) -> dict[str, Any]:
    oid = _parse_oid(shift_id, "turno")
    if notas is None:
        return get_shift(shift_id)
    res = get_db().shifts.update_one(
        {"_id": oid},
        {"$set": {"notas": notas.strip(), "updated_at": utc_now_iso()}},
    )
    if res.matched_count == 0:
        raise DomainError(f"Turno con ID '{shift_id}' no encontrado.", status_code=404)
    return get_shift(shift_id)


def close_shift(shift_id: str, notas: str | None = None) -> dict[str, Any]:
    oid = _parse_oid(shift_id, "turno")
    doc = get_db().shifts.find_one({"_id": oid})
    if doc is None:
        raise DomainError(f"Turno con ID '{shift_id}' no encontrado.", status_code=404)
    if doc.get("estado") == "cerrado":
        raise DomainError("El turno ya se encuentra cerrado.", status_code=409)

    now = utc_now_iso()
    doc["hora_cierre"] = now
    doc["estado"] = "cerrado"
    if notas is not None:
        doc["notas"] = notas.strip()

    summary = _compute_shift_metrics(doc)
    get_db().shifts.update_one(
        {"_id": oid},
        {
            "$set": {
                "hora_cierre": now,
                "estado": "cerrado",
                "notas": doc["notas"],
                "cantidad_cobros": summary["cantidad_cobros"],
                "total_efectivo": summary["total_efectivo"],
                "total_tarjeta": summary["total_tarjeta"],
                "total_transferencia": summary["total_transferencia"],
                "total_ingresos": summary["total_ingresos"],
                "duracion_minutos": summary["duracion_minutos"],
                "updated_at": now,
            }
        },
    )
    return get_shift(shift_id)


def delete_shift(shift_id: str) -> bool:
    oid = _parse_oid(shift_id, "turno")
    res = get_db().shifts.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise DomainError(f"Turno con ID '{shift_id}' no encontrado.", status_code=404)
    return True


# ==================== PAYMENTS ====================
def list_payments(
    patient_id: str | None = None,
    shift_id: str | None = None,
    metodo_pago: str | None = None,
) -> list[dict[str, Any]]:
    query: dict[str, Any] = {}
    if patient_id:
        query["patient_id"] = patient_id
    if shift_id:
        query["shift_id"] = shift_id
    if metodo_pago:
        if metodo_pago not in VALID_PAYMENT_METHODS:
            raise DomainError(f"Metodo de pago invalido: '{metodo_pago}'.", status_code=400)
        query["metodo_pago"] = metodo_pago
    docs = get_db().payments.find(query).sort("fecha", DESCENDING)
    return [serialize_doc(doc) for doc in docs if doc is not None]


def get_payment(payment_id: str) -> dict[str, Any]:
    oid = _parse_oid(payment_id, "pago")
    doc = get_db().payments.find_one({"_id": oid})
    if doc is None:
        raise DomainError(f"Pago con ID '{payment_id}' no encontrado.", status_code=404)
    serialized = serialize_doc(doc)
    assert serialized is not None
    return serialized


def create_payment(data: dict[str, Any]) -> dict[str, Any]:
    monto = float(data["monto"])
    if monto <= 0:
        raise DomainError("El monto del pago debe ser mayor a cero.", status_code=400)

    metodo = data["metodo_pago"]
    if metodo not in VALID_PAYMENT_METHODS:
        raise DomainError(
            f"Metodo de pago invalido '{metodo}'. Metodos validos: efectivo, tarjeta, transferencia.",
            status_code=400,
        )

    _ensure_patient_exists(data["patient_id"])
    _ensure_user_exists(data["user_id"], "usuario")

    if data.get("appointment_id"):
        _ensure_appointment_exists(data["appointment_id"])
    if data.get("consultation_id"):
        _ensure_consultation_exists(data["consultation_id"])

    # Regla de negocio: exigir un turno activo para registrar pagos
    shift_id = data.get("shift_id")
    if shift_id:
        shift_oid = _parse_oid(shift_id, "turno")
        shift_doc = get_db().shifts.find_one({"_id": shift_oid})
        if shift_doc is None:
            raise DomainError(f"No existe el turno con ID '{shift_id}'.", status_code=404)
        if shift_doc.get("estado") != "abierto":
            raise DomainError("No se puede registrar un pago en un turno cerrado.", status_code=400)
        resolved_shift_id = shift_id
    else:
        active_shift = get_db().shifts.find_one({"user_id": data["user_id"], "estado": "abierto"})
        if active_shift is None:
            raise DomainError(
                "El usuario debe tener un turno activo (abierto) para registrar pagos.",
                status_code=400,
            )
        resolved_shift_id = str(active_shift["_id"])

    now = utc_now_iso()
    doc = {
        "patient_id": data["patient_id"],
        "user_id": data["user_id"],
        "shift_id": resolved_shift_id,
        "appointment_id": data.get("appointment_id"),
        "consultation_id": data.get("consultation_id"),
        "monto": round(monto, 2),
        "concepto": data["concepto"].strip(),
        "metodo_pago": metodo,
        "fecha": data.get("fecha") or now,
        "created_at": now,
        "updated_at": now,
    }
    res = get_db().payments.insert_one(doc)
    doc["_id"] = res.inserted_id
    serialized = serialize_doc(doc)
    assert serialized is not None
    return serialized


def update_payment(payment_id: str, data: dict[str, Any]) -> dict[str, Any]:
    oid = _parse_oid(payment_id, "pago")
    updates: dict[str, Any] = {}

    if data.get("monto") is not None:
        monto = float(data["monto"])
        if monto <= 0:
            raise DomainError("El monto del pago debe ser mayor a cero.", status_code=400)
        updates["monto"] = round(monto, 2)
    if data.get("concepto") is not None:
        updates["concepto"] = data["concepto"].strip()
    if data.get("metodo_pago") is not None:
        if data["metodo_pago"] not in VALID_PAYMENT_METHODS:
            raise DomainError(f"Metodo de pago invalido: '{data['metodo_pago']}'.", status_code=400)
        updates["metodo_pago"] = data["metodo_pago"]
    if data.get("appointment_id") is not None:
        if data["appointment_id"]:
            _ensure_appointment_exists(data["appointment_id"])
        updates["appointment_id"] = data["appointment_id"]
    if data.get("consultation_id") is not None:
        if data["consultation_id"]:
            _ensure_consultation_exists(data["consultation_id"])
        updates["consultation_id"] = data["consultation_id"]

    if not updates:
        return get_payment(payment_id)

    updates["updated_at"] = utc_now_iso()
    res = get_db().payments.update_one({"_id": oid}, {"$set": updates})
    if res.matched_count == 0:
        raise DomainError(f"Pago con ID '{payment_id}' no encontrado.", status_code=404)
    return get_payment(payment_id)


def delete_payment(payment_id: str) -> bool:
    oid = _parse_oid(payment_id, "pago")
    res = get_db().payments.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise DomainError(f"Pago con ID '{payment_id}' no encontrado.", status_code=404)
    return True


# ==================== ANALYTICS ====================
def get_analytics(periodo: str = "mes") -> dict[str, Any]:
    if periodo not in VALID_PERIODS:
        raise DomainError(f"Periodo invalido '{periodo}'. Valores validos: dia, semana, mes, todo.", status_code=400)

    db = get_db()
    now = utc_now()
    start_dt: datetime | None = None
    if periodo == "dia":
        start_dt = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif periodo == "semana":
        start_dt = now - timedelta(days=7)
    elif periodo == "mes":
        start_dt = now - timedelta(days=30)

    start_iso = start_dt.isoformat().replace("+00:00", "Z") if start_dt else None
    start_date = start_dt.strftime("%Y-%m-%d") if start_dt else None

    payment_query = {"fecha": {"$gte": start_iso}} if start_iso else {}
    consultation_query = {"fecha": {"$gte": start_iso}} if start_iso else {}
    new_patients_query = {"fecha_registro": {"$gte": start_iso}} if start_iso else {}
    appointment_query = {"fecha": {"$gte": start_date}} if start_date else {}

    payments = list(db.payments.find(payment_query))
    por_metodo = {"efectivo": 0.0, "tarjeta": 0.0, "transferencia": 0.0}
    for pay in payments:
        m = pay.get("metodo_pago", "")
        if m in por_metodo:
            por_metodo[m] = round(por_metodo[m] + float(pay.get("monto", 0.0)), 2)

    ingresos_totales = round(sum(por_metodo.values()), 2)
    consultas_realizadas = db.consultations.count_documents(consultation_query)
    total_pacientes = db.patients.count_documents({})
    nuevos_pacientes = db.patients.count_documents(new_patients_query)
    citas_periodo = list(db.appointments.find(appointment_query))

    citas_por_estado = {st: 0 for st in VALID_APPOINTMENT_STATUSES}
    for appt in citas_periodo:
        st = appt.get("estado", "")
        if st in citas_por_estado:
            citas_por_estado[st] += 1

    return {
        "periodo": periodo,
        "ingresos_totales": ingresos_totales,
        "ingresos_por_metodo": por_metodo,
        "cantidad_pagos": len(payments),
        "consultas_realizadas": consultas_realizadas,
        "total_pacientes": total_pacientes,
        "nuevos_pacientes": nuevos_pacientes,
        "cantidad_citas": len(citas_periodo),
        "citas_por_estado": citas_por_estado,
    }
