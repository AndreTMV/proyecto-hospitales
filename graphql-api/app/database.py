from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import MongoClient
from pymongo.database import Database

from .config import settings

_client: MongoClient | None = None


def get_client() -> MongoClient:
    global _client
    if _client is None:
        _client = MongoClient(settings.MONGO_URI, serverSelectionTimeoutMS=5000)
    return _client


def get_db() -> Database:
    return get_client()[settings.MONGO_DB]


def ensure_indexes() -> None:
    db = get_db()
    db.users.create_index("usuario", unique=True)
    db.patients.create_index("nombre_completo")
    db.patients.create_index("telefono")
    db.patients.create_index("correo")
    db.appointments.create_index([("patient_id", 1), ("fecha", 1)])
    db.appointments.create_index([("fecha", 1), ("estado", 1)])
    db.consultations.create_index([("patient_id", 1), ("fecha", -1)])
    db.shifts.create_index([("user_id", 1), ("estado", 1)])
    db.payments.create_index([("patient_id", 1), ("fecha", -1)])
    db.payments.create_index("shift_id")
    db.login_rate_limits.create_index("identificador", unique=True)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_now_iso() -> str:
    return utc_now().isoformat().replace("+00:00", "Z")


def parse_object_id(raw_id: str, entity_name: str = "registro") -> ObjectId:
    try:
        return ObjectId(raw_id)
    except (InvalidId, TypeError) as exc:
        raise ValueError(f"ID de {entity_name} invalido: '{raw_id}'") from exc


def serialize_doc(doc: dict[str, Any] | None, *, exclude: set[str] | None = None) -> dict[str, Any] | None:
    if doc is None:
        return None
    skip = exclude or set()
    result: dict[str, Any] = {}
    for key, value in doc.items():
        if key in skip:
            continue
        if key == "_id":
            result["id"] = str(value)
        elif isinstance(value, ObjectId):
            result[key] = str(value)
        elif isinstance(value, datetime):
            result[key] = value.isoformat().replace("+00:00", "Z")
        else:
            result[key] = value
    return result
