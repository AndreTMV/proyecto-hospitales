from dataclasses import asdict
from typing import Any

import strawberry
from strawberry.types import Info

from . import service
from .security import create_session_token, enforce_roles


def _check_roles(info: Info, *roles: str) -> None:
    request = info.context.get("request") if isinstance(info.context, dict) else None
    enforce_roles(request, roles)


def _to_user(data: dict[str, Any]) -> "UserType":
    return UserType(
        id=data["id"],
        nombre=data["nombre"],
        usuario=data["usuario"],
        rol=data["rol"],
        activo=bool(data.get("activo", True)),
        created_at=data.get("created_at", ""),
        updated_at=data.get("updated_at", ""),
    )


def _to_patient(data: dict[str, Any]) -> "PatientType":
    return PatientType(
        id=data["id"],
        nombre_completo=data["nombre_completo"],
        fecha_nacimiento=data.get("fecha_nacimiento", ""),
        genero=data.get("genero", ""),
        tipo_sangre=data.get("tipo_sangre", ""),
        telefono=data.get("telefono", ""),
        correo=data.get("correo", ""),
        direccion=data.get("direccion", ""),
        alergias=data.get("alergias", ""),
        historial_medico=data.get("historial_medico", ""),
        motivo_consulta=data.get("motivo_consulta", ""),
        notas=data.get("notas", ""),
        fecha_registro=data.get("fecha_registro", ""),
        updated_at=data.get("updated_at", ""),
    )


def _to_appointment(data: dict[str, Any]) -> "AppointmentType":
    return AppointmentType(
        id=data["id"],
        patient_id=data["patient_id"],
        user_id=data.get("user_id"),
        fecha=data["fecha"],
        hora=data["hora"],
        motivo=data["motivo"],
        estado=data["estado"],
        notas=data.get("notas", ""),
        created_at=data.get("created_at", ""),
        updated_at=data.get("updated_at", ""),
    )


def _to_consultation(data: dict[str, Any]) -> "ConsultationType":
    return ConsultationType(
        id=data["id"],
        patient_id=data["patient_id"],
        doctor_id=data["doctor_id"],
        appointment_id=data.get("appointment_id"),
        fecha=data["fecha"],
        motivo=data["motivo"],
        diagnostico=data["diagnostico"],
        tratamiento=data.get("tratamiento", ""),
        observaciones=data.get("observaciones", ""),
        created_at=data.get("created_at", ""),
        updated_at=data.get("updated_at", ""),
    )


def _to_shift(data: dict[str, Any]) -> "ShiftType":
    return ShiftType(
        id=data["id"],
        user_id=data["user_id"],
        hora_inicio=data["hora_inicio"],
        hora_cierre=data.get("hora_cierre"),
        estado=data["estado"],
        notas=data.get("notas", ""),
        cantidad_cobros=int(data.get("cantidad_cobros", 0)),
        total_efectivo=float(data.get("total_efectivo", 0.0)),
        total_tarjeta=float(data.get("total_tarjeta", 0.0)),
        total_transferencia=float(data.get("total_transferencia", 0.0)),
        total_ingresos=float(data.get("total_ingresos", 0.0)),
        duracion_minutos=float(data.get("duracion_minutos", 0.0)),
        created_at=data.get("created_at", ""),
        updated_at=data.get("updated_at", ""),
    )


def _to_payment(data: dict[str, Any]) -> "PaymentType":
    return PaymentType(
        id=data["id"],
        patient_id=data["patient_id"],
        user_id=data["user_id"],
        shift_id=data["shift_id"],
        appointment_id=data.get("appointment_id"),
        consultation_id=data.get("consultation_id"),
        monto=float(data["monto"]),
        concepto=data["concepto"],
        metodo_pago=data["metodo_pago"],
        fecha=data["fecha"],
        created_at=data.get("created_at", ""),
        updated_at=data.get("updated_at", ""),
    )


# ==================== GRAPHQL TYPES ====================
@strawberry.type
class UserType:
    id: str
    nombre: str
    usuario: str
    rol: str
    activo: bool
    created_at: str
    updated_at: str


@strawberry.type
class AuthPayload:
    access_token: str
    token_type: str
    user: UserType


@strawberry.type
class PatientType:
    id: str
    nombre_completo: str
    fecha_nacimiento: str
    genero: str
    tipo_sangre: str
    telefono: str
    correo: str
    direccion: str
    alergias: str
    historial_medico: str
    motivo_consulta: str
    notas: str
    fecha_registro: str
    updated_at: str


@strawberry.type
class AppointmentType:
    id: str
    patient_id: str
    user_id: str | None
    fecha: str
    hora: str
    motivo: str
    estado: str
    notas: str
    created_at: str
    updated_at: str

    @strawberry.field
    def patient(self) -> PatientType | None:
        try:
            return _to_patient(service.get_patient(self.patient_id))
        except service.DomainError:
            return None


@strawberry.type
class ConsultationType:
    id: str
    patient_id: str
    doctor_id: str
    appointment_id: str | None
    fecha: str
    motivo: str
    diagnostico: str
    tratamiento: str
    observaciones: str
    created_at: str
    updated_at: str

    @strawberry.field
    def patient(self) -> PatientType | None:
        try:
            return _to_patient(service.get_patient(self.patient_id))
        except service.DomainError:
            return None


@strawberry.type
class ShiftType:
    id: str
    user_id: str
    hora_inicio: str
    hora_cierre: str | None
    estado: str
    notas: str
    cantidad_cobros: int
    total_efectivo: float
    total_tarjeta: float
    total_transferencia: float
    total_ingresos: float
    duracion_minutos: float
    created_at: str
    updated_at: str


@strawberry.type
class PaymentType:
    id: str
    patient_id: str
    user_id: str
    shift_id: str
    appointment_id: str | None
    consultation_id: str | None
    monto: float
    concepto: str
    metodo_pago: str
    fecha: str
    created_at: str
    updated_at: str

    @strawberry.field
    def patient(self) -> PatientType | None:
        try:
            return _to_patient(service.get_patient(self.patient_id))
        except service.DomainError:
            return None


@strawberry.type
class IncomeByMethodType:
    efectivo: float
    tarjeta: float
    transferencia: float


@strawberry.type
class AppointmentsByStatusType:
    agendada: int
    confirmada: int
    atendida: int
    cancelada: int
    no_asistio: int


@strawberry.type
class AnalyticsType:
    periodo: str
    ingresos_totales: float
    ingresos_por_metodo: IncomeByMethodType
    cantidad_pagos: int
    consultas_realizadas: int
    total_pacientes: int
    nuevos_pacientes: int
    cantidad_citas: int
    citas_por_estado: AppointmentsByStatusType


@strawberry.type
class DeletePayload:
    deleted: bool
    id: str


# ==================== INPUT TYPES ====================
@strawberry.input
class UserCreateInput:
    nombre: str
    usuario: str
    password: str
    rol: str = "recepcion"
    activo: bool = True


@strawberry.input
class UserUpdateInput:
    nombre: str | None = None
    usuario: str | None = None
    password: str | None = None
    rol: str | None = None
    activo: bool | None = None


@strawberry.input
class PatientCreateInput:
    nombre_completo: str
    fecha_nacimiento: str = ""
    genero: str = ""
    tipo_sangre: str = ""
    telefono: str = ""
    correo: str = ""
    direccion: str = ""
    alergias: str = ""
    historial_medico: str = ""
    motivo_consulta: str = ""
    notas: str = ""


@strawberry.input
class PatientUpdateInput:
    nombre_completo: str | None = None
    fecha_nacimiento: str | None = None
    genero: str | None = None
    tipo_sangre: str | None = None
    telefono: str | None = None
    correo: str | None = None
    direccion: str | None = None
    alergias: str | None = None
    historial_medico: str | None = None
    motivo_consulta: str | None = None
    notas: str | None = None


@strawberry.input
class AppointmentCreateInput:
    patient_id: str
    fecha: str
    hora: str
    motivo: str
    user_id: str | None = None
    estado: str = "agendada"
    notas: str = ""


@strawberry.input
class AppointmentUpdateInput:
    patient_id: str | None = None
    user_id: str | None = None
    fecha: str | None = None
    hora: str | None = None
    motivo: str | None = None
    estado: str | None = None
    notas: str | None = None


@strawberry.input
class ConsultationCreateInput:
    patient_id: str
    doctor_id: str
    motivo: str
    diagnostico: str
    appointment_id: str | None = None
    fecha: str | None = None
    tratamiento: str = ""
    observaciones: str = ""


@strawberry.input
class ConsultationUpdateInput:
    doctor_id: str | None = None
    appointment_id: str | None = None
    fecha: str | None = None
    motivo: str | None = None
    diagnostico: str | None = None
    tratamiento: str | None = None
    observaciones: str | None = None


@strawberry.input
class PaymentCreateInput:
    patient_id: str
    user_id: str
    monto: float
    concepto: str
    metodo_pago: str
    shift_id: str | None = None
    appointment_id: str | None = None
    consultation_id: str | None = None
    fecha: str | None = None


@strawberry.input
class PaymentUpdateInput:
    monto: float | None = None
    concepto: str | None = None
    metodo_pago: str | None = None
    appointment_id: str | None = None
    consultation_id: str | None = None


# ==================== QUERIES ====================
@strawberry.type
class Query:
    # --- Users ---
    @strawberry.field
    def users(self, info: Info, rol: str | None = None, activo: bool | None = None) -> list[UserType]:
        _check_roles(info, "admin")
        return [_to_user(u) for u in service.list_users(rol=rol, activo=activo)]

    @strawberry.field
    def user(self, info: Info, id: str) -> UserType:
        _check_roles(info, "admin")
        return _to_user(service.get_user(id))

    # --- Patients ---
    @strawberry.field
    def patients(self, info: Info, search: str | None = None) -> list[PatientType]:
        _check_roles(info, "admin", "medico", "recepcion")
        return [_to_patient(p) for p in service.list_patients(search=search)]

    @strawberry.field
    def patient(self, info: Info, id: str) -> PatientType:
        _check_roles(info, "admin", "medico", "recepcion")
        return _to_patient(service.get_patient(id))

    # --- Appointments ---
    @strawberry.field
    def appointments(
        self,
        info: Info,
        patient_id: str | None = None,
        fecha: str | None = None,
        estado: str | None = None,
    ) -> list[AppointmentType]:
        _check_roles(info, "admin", "medico", "recepcion")
        return [
            _to_appointment(a)
            for a in service.list_appointments(patient_id=patient_id, fecha=fecha, estado=estado)
        ]

    @strawberry.field
    def today_appointments(self, info: Info) -> list[AppointmentType]:
        _check_roles(info, "admin", "medico", "recepcion")
        return [_to_appointment(a) for a in service.list_today_appointments()]

    @strawberry.field
    def appointment(self, info: Info, id: str) -> AppointmentType:
        _check_roles(info, "admin", "medico", "recepcion")
        return _to_appointment(service.get_appointment(id))

    # --- Consultations ---
    @strawberry.field
    def consultations(
        self,
        info: Info,
        patient_id: str | None = None,
        doctor_id: str | None = None,
    ) -> list[ConsultationType]:
        _check_roles(info, "admin", "medico")
        return [
            _to_consultation(c)
            for c in service.list_consultations(patient_id=patient_id, doctor_id=doctor_id)
        ]

    @strawberry.field
    def consultation(self, info: Info, id: str) -> ConsultationType:
        _check_roles(info, "admin", "medico")
        return _to_consultation(service.get_consultation(id))

    # --- Shifts ---
    @strawberry.field
    def shifts(
        self,
        info: Info,
        user_id: str | None = None,
        estado: str | None = None,
    ) -> list[ShiftType]:
        _check_roles(info, "admin", "medico", "recepcion")
        return [_to_shift(s) for s in service.list_shifts(user_id=user_id, estado=estado)]

    @strawberry.field
    def shift(self, info: Info, id: str) -> ShiftType:
        _check_roles(info, "admin", "medico", "recepcion")
        return _to_shift(service.get_shift(id))

    @strawberry.field
    def active_shift(self, info: Info, user_id: str) -> ShiftType | None:
        _check_roles(info, "admin", "medico", "recepcion")
        active = service.get_active_shift(user_id)
        return _to_shift(active) if active else None

    # --- Payments ---
    @strawberry.field
    def payments(
        self,
        info: Info,
        patient_id: str | None = None,
        shift_id: str | None = None,
        metodo_pago: str | None = None,
    ) -> list[PaymentType]:
        _check_roles(info, "admin", "medico", "recepcion")
        return [
            _to_payment(p)
            for p in service.list_payments(
                patient_id=patient_id,
                shift_id=shift_id,
                metodo_pago=metodo_pago,
            )
        ]

    @strawberry.field
    def payment(self, info: Info, id: str) -> PaymentType:
        _check_roles(info, "admin", "medico", "recepcion")
        return _to_payment(service.get_payment(id))

    # --- Analytics ---
    @strawberry.field
    def analytics(self, info: Info, periodo: str = "mes") -> AnalyticsType:
        _check_roles(info, "admin", "medico")
        data = service.get_analytics(periodo=periodo)
        por_metodo = data["ingresos_por_metodo"]
        citas_estado = data["citas_por_estado"]
        return AnalyticsType(
            periodo=data["periodo"],
            ingresos_totales=data["ingresos_totales"],
            ingresos_por_metodo=IncomeByMethodType(
                efectivo=por_metodo["efectivo"],
                tarjeta=por_metodo["tarjeta"],
                transferencia=por_metodo["transferencia"],
            ),
            cantidad_pagos=data["cantidad_pagos"],
            consultas_realizadas=data["consultas_realizadas"],
            total_pacientes=data["total_pacientes"],
            nuevos_pacientes=data["nuevos_pacientes"],
            cantidad_citas=data["cantidad_citas"],
            citas_por_estado=AppointmentsByStatusType(
                agendada=citas_estado["agendada"],
                confirmada=citas_estado["confirmada"],
                atendida=citas_estado["atendida"],
                cancelada=citas_estado["cancelada"],
                no_asistio=citas_estado["no_asistio"],
            ),
        )


# ==================== MUTATIONS ====================
@strawberry.type
class Mutation:
    # --- Auth ---
    @strawberry.mutation
    def setup_initial_admin(
        self, nombre: str, usuario: str, password: str, confirm_password: str
    ) -> UserType:
        return _to_user(service.initial_setup(nombre, usuario, password, confirm_password))

    @strawberry.mutation
    def login(self, info: Info, usuario: str, password: str) -> AuthPayload:
        request = info.context.get("request") if isinstance(info.context, dict) else None
        client_ip = request.client.host if request and request.client else "local"
        user = service.authenticate_user(usuario, password, client_ip=client_ip)
        token = create_session_token(user)
        return AuthPayload(access_token=token, token_type="bearer", user=_to_user(user))

    # --- Users ---
    @strawberry.mutation
    def create_user(self, info: Info, input: UserCreateInput) -> UserType:
        _check_roles(info, "admin")
        return _to_user(service.create_user(asdict(input)))

    @strawberry.mutation
    def update_user(self, info: Info, id: str, input: UserUpdateInput) -> UserType:
        _check_roles(info, "admin")
        return _to_user(service.update_user(id, asdict(input)))

    @strawberry.mutation
    def deactivate_user(self, info: Info, id: str) -> UserType:
        _check_roles(info, "admin")
        return _to_user(service.deactivate_user(id))

    @strawberry.mutation
    def delete_user(self, info: Info, id: str) -> DeletePayload:
        _check_roles(info, "admin")
        service.delete_user(id)
        return DeletePayload(deleted=True, id=id)

    # --- Patients ---
    @strawberry.mutation
    def create_patient(self, info: Info, input: PatientCreateInput) -> PatientType:
        _check_roles(info, "admin", "medico", "recepcion")
        return _to_patient(service.create_patient(asdict(input)))

    @strawberry.mutation
    def update_patient(self, info: Info, id: str, input: PatientUpdateInput) -> PatientType:
        _check_roles(info, "admin", "medico", "recepcion")
        return _to_patient(service.update_patient(id, asdict(input)))

    @strawberry.mutation
    def delete_patient(self, info: Info, id: str) -> DeletePayload:
        _check_roles(info, "admin", "medico")
        service.delete_patient(id)
        return DeletePayload(deleted=True, id=id)

    # --- Appointments ---
    @strawberry.mutation
    def create_appointment(self, info: Info, input: AppointmentCreateInput) -> AppointmentType:
        _check_roles(info, "admin", "medico", "recepcion")
        return _to_appointment(service.create_appointment(asdict(input)))

    @strawberry.mutation
    def update_appointment(
        self, info: Info, id: str, input: AppointmentUpdateInput
    ) -> AppointmentType:
        _check_roles(info, "admin", "medico", "recepcion")
        return _to_appointment(service.update_appointment(id, asdict(input)))

    @strawberry.mutation
    def delete_appointment(self, info: Info, id: str) -> DeletePayload:
        _check_roles(info, "admin", "medico", "recepcion")
        service.delete_appointment(id)
        return DeletePayload(deleted=True, id=id)

    # --- Consultations ---
    @strawberry.mutation
    def create_consultation(self, info: Info, input: ConsultationCreateInput) -> ConsultationType:
        _check_roles(info, "admin", "medico")
        return _to_consultation(service.create_consultation(asdict(input)))

    @strawberry.mutation
    def update_consultation(
        self, info: Info, id: str, input: ConsultationUpdateInput
    ) -> ConsultationType:
        _check_roles(info, "admin", "medico")
        return _to_consultation(service.update_consultation(id, asdict(input)))

    @strawberry.mutation
    def delete_consultation(self, info: Info, id: str) -> DeletePayload:
        _check_roles(info, "admin", "medico")
        service.delete_consultation(id)
        return DeletePayload(deleted=True, id=id)

    # --- Shifts ---
    @strawberry.mutation
    def open_shift(self, info: Info, user_id: str, notas: str = "") -> ShiftType:
        _check_roles(info, "admin", "medico", "recepcion")
        return _to_shift(service.open_shift(user_id=user_id, notas=notas))

    @strawberry.mutation
    def update_shift(self, info: Info, id: str, notas: str) -> ShiftType:
        _check_roles(info, "admin", "medico", "recepcion")
        return _to_shift(service.update_shift(id, notas=notas))

    @strawberry.mutation
    def close_shift(self, info: Info, id: str, notas: str | None = None) -> ShiftType:
        _check_roles(info, "admin", "medico", "recepcion")
        return _to_shift(service.close_shift(id, notas=notas))

    @strawberry.mutation
    def delete_shift(self, info: Info, id: str) -> DeletePayload:
        _check_roles(info, "admin")
        service.delete_shift(id)
        return DeletePayload(deleted=True, id=id)

    # --- Payments ---
    @strawberry.mutation
    def create_payment(self, info: Info, input: PaymentCreateInput) -> PaymentType:
        _check_roles(info, "admin", "medico", "recepcion")
        return _to_payment(service.create_payment(asdict(input)))

    @strawberry.mutation
    def update_payment(self, info: Info, id: str, input: PaymentUpdateInput) -> PaymentType:
        _check_roles(info, "admin", "medico", "recepcion")
        return _to_payment(service.update_payment(id, asdict(input)))

    @strawberry.mutation
    def delete_payment(self, info: Info, id: str) -> DeletePayload:
        _check_roles(info, "admin")
        service.delete_payment(id)
        return DeletePayload(deleted=True, id=id)


schema = strawberry.Schema(query=Query, mutation=Mutation)
