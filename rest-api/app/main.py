import socket
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, Query, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import service
from .config import settings
from .database import ensure_indexes, get_client
from .schemas import (
    AnalyticsPeriod,
    AppointmentCreate,
    AppointmentStatus,
    AppointmentUpdate,
    ConsultationCreate,
    ConsultationUpdate,
    InitialSetupRequest,
    LoginRequest,
    PatientCreate,
    PatientUpdate,
    PaymentCreate,
    PaymentMethod,
    PaymentUpdate,
    ShiftClose,
    ShiftOpen,
    ShiftStatus,
    ShiftUpdate,
    UserCreate,
    UserRole,
    UserUpdate,
)
from .security import create_session_token, get_optional_user, require_roles
from .service import DomainError


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        ensure_indexes()
    except Exception:
        # MongoDB puede tardar unos segundos en arrancar; los endpoints reintentan la conexion.
        pass
    yield


app = FastAPI(
    title="Sanabase - API REST",
    description=(
        "API REST en Python (FastAPI + MongoDB) para la gestion clinica y operativa "
        "del consultorio medico Sanabase."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(DomainError)
async def domain_error_handler(_: Request, exc: DomainError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.get("/", tags=["Sistema"])
def root():
    return {
        "proyecto": "Sanabase",
        "servicio": "REST API (Python / FastAPI)",
        "instancia": socket.gethostname(),
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health", tags=["Sistema"])
def health():
    get_client().admin.command("ping")
    return {
        "status": "ok",
        "service": "sanabase-rest",
        "instancia": socket.gethostname(),
        "database": settings.MONGO_DB,
    }


# ==================== AUTENTICACION ====================
@app.post("/api/auth/setup", status_code=status.HTTP_201_CREATED, tags=["Autenticacion"])
def setup_admin(payload: InitialSetupRequest):
    user = service.initial_setup(
        nombre=payload.nombre,
        usuario=payload.usuario,
        password=payload.password,
        confirm_password=payload.confirm_password,
    )
    return {"message": "Cuenta de administrador inicial creada correctamente.", "user": user}


@app.post("/api/auth/login", tags=["Autenticacion"])
def login(payload: LoginRequest, request: Request, response: Response):
    client_ip = request.client.host if request.client else "local"
    user = service.authenticate_user(payload.usuario, payload.password, client_ip=client_ip)
    token = create_session_token(user)
    response.set_cookie(
        key=settings.COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=settings.JWT_EXPIRE_HOURS * 3600,
    )
    return {"access_token": token, "token_type": "bearer", "user": user}


@app.post("/api/auth/logout", tags=["Autenticacion"])
def logout(response: Response):
    response.delete_cookie(key=settings.COOKIE_NAME)
    return {"message": "Sesion cerrada correctamente."}


@app.get("/api/auth/me", tags=["Autenticacion"])
def current_session(user: dict[str, Any] | None = Depends(get_optional_user)):
    if user is None:
        return {"authenticated": False, "user": None}
    return {"authenticated": True, "user": user}


# ==================== USUARIOS (CRUD) ====================
@app.get("/api/users", tags=["Usuarios"])
def list_users(
    rol: UserRole | None = None,
    activo: bool | None = None,
    _: dict[str, Any] | None = Depends(require_roles("admin")),
):
    return service.list_users(rol=rol, activo=activo)


@app.get("/api/users/{user_id}", tags=["Usuarios"])
def get_user(
    user_id: str,
    _: dict[str, Any] | None = Depends(require_roles("admin")),
):
    return service.get_user(user_id)


@app.post("/api/users", status_code=status.HTTP_201_CREATED, tags=["Usuarios"])
def create_user(
    payload: UserCreate,
    _: dict[str, Any] | None = Depends(require_roles("admin")),
):
    return service.create_user(payload.model_dump())


@app.put("/api/users/{user_id}", tags=["Usuarios"])
@app.patch("/api/users/{user_id}", tags=["Usuarios"])
def update_user(
    user_id: str,
    payload: UserUpdate,
    _: dict[str, Any] | None = Depends(require_roles("admin")),
):
    return service.update_user(user_id, payload.model_dump(exclude_unset=True))


@app.patch("/api/users/{user_id}/deactivate", tags=["Usuarios"])
def deactivate_user(
    user_id: str,
    _: dict[str, Any] | None = Depends(require_roles("admin")),
):
    return service.deactivate_user(user_id)


@app.delete("/api/users/{user_id}", tags=["Usuarios"])
def delete_user(
    user_id: str,
    _: dict[str, Any] | None = Depends(require_roles("admin")),
):
    service.delete_user(user_id)
    return {"deleted": True, "id": user_id}


# ==================== PACIENTES (CRUD) ====================
@app.get("/api/patients", tags=["Pacientes"])
def list_patients(
    q: str | None = Query(default=None, description="Buscar por nombre, telefono o correo"),
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico", "recepcion")),
):
    return service.list_patients(search=q)


@app.get("/api/patients/{patient_id}", tags=["Pacientes"])
def get_patient(
    patient_id: str,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico", "recepcion")),
):
    return service.get_patient(patient_id)


@app.post("/api/patients", status_code=status.HTTP_201_CREATED, tags=["Pacientes"])
def create_patient(
    payload: PatientCreate,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico", "recepcion")),
):
    return service.create_patient(payload.model_dump())


@app.put("/api/patients/{patient_id}", tags=["Pacientes"])
@app.patch("/api/patients/{patient_id}", tags=["Pacientes"])
def update_patient(
    patient_id: str,
    payload: PatientUpdate,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico", "recepcion")),
):
    return service.update_patient(patient_id, payload.model_dump(exclude_unset=True))


@app.delete("/api/patients/{patient_id}", tags=["Pacientes"])
def delete_patient(
    patient_id: str,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico")),
):
    service.delete_patient(patient_id)
    return {"deleted": True, "id": patient_id}


# ==================== CITAS (CRUD) ====================
@app.get("/api/appointments", tags=["Citas"])
def list_appointments(
    patient_id: str | None = None,
    fecha: str | None = None,
    estado: AppointmentStatus | None = None,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico", "recepcion")),
):
    return service.list_appointments(patient_id=patient_id, fecha=fecha, estado=estado)


@app.get("/api/appointments/today", tags=["Citas"])
def list_today_appointments(
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico", "recepcion")),
):
    return service.list_today_appointments()


@app.get("/api/appointments/{appointment_id}", tags=["Citas"])
def get_appointment(
    appointment_id: str,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico", "recepcion")),
):
    return service.get_appointment(appointment_id)


@app.post("/api/appointments", status_code=status.HTTP_201_CREATED, tags=["Citas"])
def create_appointment(
    payload: AppointmentCreate,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico", "recepcion")),
):
    return service.create_appointment(payload.model_dump())


@app.put("/api/appointments/{appointment_id}", tags=["Citas"])
@app.patch("/api/appointments/{appointment_id}", tags=["Citas"])
def update_appointment(
    appointment_id: str,
    payload: AppointmentUpdate,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico", "recepcion")),
):
    return service.update_appointment(appointment_id, payload.model_dump(exclude_unset=True))


@app.delete("/api/appointments/{appointment_id}", tags=["Citas"])
def delete_appointment(
    appointment_id: str,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico", "recepcion")),
):
    service.delete_appointment(appointment_id)
    return {"deleted": True, "id": appointment_id}


# ==================== CONSULTAS (CRUD) ====================
@app.get("/api/consultations", tags=["Consultas"])
def list_consultations(
    patient_id: str | None = None,
    doctor_id: str | None = None,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico")),
):
    return service.list_consultations(patient_id=patient_id, doctor_id=doctor_id)


@app.get("/api/consultations/{consultation_id}", tags=["Consultas"])
def get_consultation(
    consultation_id: str,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico")),
):
    return service.get_consultation(consultation_id)


@app.post("/api/consultations", status_code=status.HTTP_201_CREATED, tags=["Consultas"])
def create_consultation(
    payload: ConsultationCreate,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico")),
):
    return service.create_consultation(payload.model_dump())


@app.put("/api/consultations/{consultation_id}", tags=["Consultas"])
@app.patch("/api/consultations/{consultation_id}", tags=["Consultas"])
def update_consultation(
    consultation_id: str,
    payload: ConsultationUpdate,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico")),
):
    return service.update_consultation(consultation_id, payload.model_dump(exclude_unset=True))


@app.delete("/api/consultations/{consultation_id}", tags=["Consultas"])
def delete_consultation(
    consultation_id: str,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico")),
):
    service.delete_consultation(consultation_id)
    return {"deleted": True, "id": consultation_id}


# ==================== TURNOS (CRUD) ====================
@app.get("/api/shifts", tags=["Turnos"])
def list_shifts(
    user_id: str | None = None,
    estado: ShiftStatus | None = None,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico", "recepcion")),
):
    return service.list_shifts(user_id=user_id, estado=estado)


@app.get("/api/shifts/active/{user_id}", tags=["Turnos"])
def get_active_shift(
    user_id: str,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico", "recepcion")),
):
    active = service.get_active_shift(user_id)
    if active is None:
        return {"active": False, "shift": None}
    return {"active": True, "shift": active}


@app.get("/api/shifts/{shift_id}", tags=["Turnos"])
def get_shift(
    shift_id: str,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico", "recepcion")),
):
    return service.get_shift(shift_id)


@app.post("/api/shifts", status_code=status.HTTP_201_CREATED, tags=["Turnos"])
def open_shift(
    payload: ShiftOpen,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico", "recepcion")),
):
    return service.open_shift(user_id=payload.user_id, notas=payload.notas)


@app.put("/api/shifts/{shift_id}", tags=["Turnos"])
@app.patch("/api/shifts/{shift_id}", tags=["Turnos"])
def update_shift(
    shift_id: str,
    payload: ShiftUpdate,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico", "recepcion")),
):
    return service.update_shift(shift_id, notas=payload.notas)


@app.post("/api/shifts/{shift_id}/close", tags=["Turnos"])
def close_shift(
    shift_id: str,
    payload: ShiftClose | None = None,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico", "recepcion")),
):
    notas = payload.notas if payload else None
    return service.close_shift(shift_id, notas=notas)


@app.delete("/api/shifts/{shift_id}", tags=["Turnos"])
def delete_shift(
    shift_id: str,
    _: dict[str, Any] | None = Depends(require_roles("admin")),
):
    service.delete_shift(shift_id)
    return {"deleted": True, "id": shift_id}


# ==================== PAGOS (CRUD) ====================
@app.get("/api/payments", tags=["Pagos"])
def list_payments(
    patient_id: str | None = None,
    shift_id: str | None = None,
    metodo_pago: PaymentMethod | None = None,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico", "recepcion")),
):
    return service.list_payments(patient_id=patient_id, shift_id=shift_id, metodo_pago=metodo_pago)


@app.get("/api/payments/{payment_id}", tags=["Pagos"])
def get_payment(
    payment_id: str,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico", "recepcion")),
):
    return service.get_payment(payment_id)


@app.post("/api/payments", status_code=status.HTTP_201_CREATED, tags=["Pagos"])
def create_payment(
    payload: PaymentCreate,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico", "recepcion")),
):
    return service.create_payment(payload.model_dump())


@app.put("/api/payments/{payment_id}", tags=["Pagos"])
@app.patch("/api/payments/{payment_id}", tags=["Pagos"])
def update_payment(
    payment_id: str,
    payload: PaymentUpdate,
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico", "recepcion")),
):
    return service.update_payment(payment_id, payload.model_dump(exclude_unset=True))


@app.delete("/api/payments/{payment_id}", tags=["Pagos"])
def delete_payment(
    payment_id: str,
    _: dict[str, Any] | None = Depends(require_roles("admin")),
):
    service.delete_payment(payment_id)
    return {"deleted": True, "id": payment_id}


# ==================== ANALISIS Y ESTADISTICAS ====================
@app.get("/api/analytics", tags=["Analisis"])
def analytics(
    periodo: AnalyticsPeriod = Query(default="mes", description="Filtro: dia, semana, mes o todo"),
    _: dict[str, Any] | None = Depends(require_roles("admin", "medico")),
):
    return service.get_analytics(periodo=periodo)
