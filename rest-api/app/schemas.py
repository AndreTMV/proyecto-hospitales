from typing import Literal

from pydantic import BaseModel, Field

UserRole = Literal["admin", "medico", "recepcion"]
AppointmentStatus = Literal["agendada", "confirmada", "atendida", "cancelada", "no_asistio"]
PaymentMethod = Literal["efectivo", "tarjeta", "transferencia"]
ShiftStatus = Literal["abierto", "cerrado"]
AnalyticsPeriod = Literal["dia", "semana", "mes", "todo"]


# ---------- Auth ----------
class InitialSetupRequest(BaseModel):
    nombre: str = Field(..., min_length=2, max_length=120)
    usuario: str = Field(..., min_length=3, max_length=60)
    password: str = Field(..., min_length=6, max_length=128)
    confirm_password: str = Field(..., min_length=6, max_length=128)


class LoginRequest(BaseModel):
    usuario: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)


# ---------- Users ----------
class UserCreate(BaseModel):
    nombre: str = Field(..., min_length=2, max_length=120)
    usuario: str = Field(..., min_length=3, max_length=60)
    password: str = Field(..., min_length=6, max_length=128)
    rol: UserRole = "recepcion"
    activo: bool = True


class UserUpdate(BaseModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=120)
    usuario: str | None = Field(default=None, min_length=3, max_length=60)
    password: str | None = Field(default=None, min_length=6, max_length=128)
    rol: UserRole | None = None
    activo: bool | None = None


# ---------- Patients ----------
class PatientCreate(BaseModel):
    nombre_completo: str = Field(..., min_length=2, max_length=150)
    fecha_nacimiento: str = Field(default="", max_length=30)
    genero: str = Field(default="", max_length=30)
    tipo_sangre: str = Field(default="", max_length=10)
    telefono: str = Field(default="", max_length=30)
    correo: str = Field(default="", max_length=120)
    direccion: str = Field(default="", max_length=250)
    alergias: str = Field(default="", max_length=500)
    historial_medico: str = Field(default="", max_length=2000)
    motivo_consulta: str = Field(default="", max_length=500)
    notas: str = Field(default="", max_length=1000)


class PatientUpdate(BaseModel):
    nombre_completo: str | None = Field(default=None, min_length=2, max_length=150)
    fecha_nacimiento: str | None = Field(default=None, max_length=30)
    genero: str | None = Field(default=None, max_length=30)
    tipo_sangre: str | None = Field(default=None, max_length=10)
    telefono: str | None = Field(default=None, max_length=30)
    correo: str | None = Field(default=None, max_length=120)
    direccion: str | None = Field(default=None, max_length=250)
    alergias: str | None = Field(default=None, max_length=500)
    historial_medico: str | None = Field(default=None, max_length=2000)
    motivo_consulta: str | None = Field(default=None, max_length=500)
    notas: str | None = Field(default=None, max_length=1000)


# ---------- Appointments ----------
class AppointmentCreate(BaseModel):
    patient_id: str = Field(..., min_length=1)
    user_id: str | None = None
    fecha: str = Field(..., min_length=8, max_length=20, description="Formato YYYY-MM-DD")
    hora: str = Field(..., min_length=4, max_length=10, description="Formato HH:MM")
    motivo: str = Field(..., min_length=2, max_length=500)
    estado: AppointmentStatus = "agendada"
    notas: str = Field(default="", max_length=1000)


class AppointmentUpdate(BaseModel):
    patient_id: str | None = None
    user_id: str | None = None
    fecha: str | None = Field(default=None, min_length=8, max_length=20)
    hora: str | None = Field(default=None, min_length=4, max_length=10)
    motivo: str | None = Field(default=None, min_length=2, max_length=500)
    estado: AppointmentStatus | None = None
    notas: str | None = Field(default=None, max_length=1000)


# ---------- Consultations ----------
class ConsultationCreate(BaseModel):
    patient_id: str = Field(..., min_length=1)
    doctor_id: str = Field(..., min_length=1)
    appointment_id: str | None = None
    fecha: str | None = None
    motivo: str = Field(..., min_length=2, max_length=500)
    diagnostico: str = Field(..., min_length=2, max_length=2000)
    tratamiento: str = Field(default="", max_length=2000)
    observaciones: str = Field(default="", max_length=2000)


class ConsultationUpdate(BaseModel):
    doctor_id: str | None = None
    appointment_id: str | None = None
    fecha: str | None = None
    motivo: str | None = Field(default=None, min_length=2, max_length=500)
    diagnostico: str | None = Field(default=None, min_length=2, max_length=2000)
    tratamiento: str | None = Field(default=None, max_length=2000)
    observaciones: str | None = Field(default=None, max_length=2000)


# ---------- Shifts ----------
class ShiftOpen(BaseModel):
    user_id: str = Field(..., min_length=1)
    notas: str = Field(default="", max_length=500)


class ShiftUpdate(BaseModel):
    notas: str | None = Field(default=None, max_length=500)


class ShiftClose(BaseModel):
    notas: str | None = Field(default=None, max_length=500)


# ---------- Payments ----------
class PaymentCreate(BaseModel):
    patient_id: str = Field(..., min_length=1)
    user_id: str = Field(..., min_length=1)
    shift_id: str | None = None
    appointment_id: str | None = None
    consultation_id: str | None = None
    monto: float
    concepto: str = Field(..., min_length=2, max_length=300)
    metodo_pago: PaymentMethod
    fecha: str | None = None


class PaymentUpdate(BaseModel):
    monto: float | None = None
    concepto: str | None = Field(default=None, min_length=2, max_length=300)
    metodo_pago: PaymentMethod | None = None
    appointment_id: str | None = None
    consultation_id: str | None = None
