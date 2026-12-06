// Inicializacion de la base de datos Sanabase en MongoDB
// Se ejecuta automaticamente la primera vez que arranca el volumen /data/db

const dbName = process.env.MONGO_INITDB_DATABASE || "sanabase";
const sanabaseDb = db.getSiblingDB(dbName);

const collections = [
  "users",
  "patients",
  "appointments",
  "consultations",
  "shifts",
  "payments",
  "login_rate_limits",
];

const existing = sanabaseDb.getCollectionNames();
collections.forEach((name) => {
  if (!existing.includes(name)) {
    sanabaseDb.createCollection(name);
  }
});

// Indices para rendimiento e integridad de datos
sanabaseDb.users.createIndex({ usuario: 1 }, { unique: true });
sanabaseDb.patients.createIndex({ nombre_completo: 1 });
sanabaseDb.patients.createIndex({ telefono: 1 });
sanabaseDb.patients.createIndex({ correo: 1 });
sanabaseDb.appointments.createIndex({ patient_id: 1, fecha: 1 });
sanabaseDb.appointments.createIndex({ fecha: 1, estado: 1 });
sanabaseDb.consultations.createIndex({ patient_id: 1, fecha: -1 });
sanabaseDb.shifts.createIndex({ user_id: 1, estado: 1 });
sanabaseDb.payments.createIndex({ patient_id: 1, fecha: -1 });
sanabaseDb.payments.createIndex({ shift_id: 1 });
sanabaseDb.login_rate_limits.createIndex({ identificador: 1 }, { unique: true });

// Datos iniciales de demostracion (idempotente)
if (sanabaseDb.users.countDocuments() === 0) {
  const now = new Date().toISOString();
  const today = now.slice(0, 10);

  const adminId = ObjectId("65f000000000000000000001");
  const recepcionId = ObjectId("65f000000000000000000002");
  const patient1Id = ObjectId("65f000000000000000000011");
  const patient2Id = ObjectId("65f000000000000000000012");
  const appointment1Id = ObjectId("65f000000000000000000021");
  const consultation1Id = ObjectId("65f000000000000000000031");
  const shift1Id = ObjectId("65f000000000000000000041");
  const payment1Id = ObjectId("65f000000000000000000051");

  // Hash scrypt de "Admin123!" y "Recepcion123!" generados con hashlib.scrypt(n=16384, r=8, p=1, dklen=32)
  // El script de seed usa hashes precalculados compatibles con security.py
  sanabaseDb.users.insertMany([
    {
      _id: adminId,
      nombre: "Dr. Francisco Medina",
      usuario: "admin",
      password_hash:
        "scrypt$73616e61626173655f61646d696e5f31$0d59e6bcd0611671d25b72ce397d1d08385053b17a0ed9091b47faa54b3213da",
      rol: "admin",
      activo: true,
      created_at: now,
      updated_at: now,
    },
    {
      _id: recepcionId,
      nombre: "Minerva Rivera",
      usuario: "recepcion",
      password_hash:
        "scrypt$73616e61626173655f72656365705f32$f74e0076bc043a0cb9f8e2e3c35126cb1a2f98412b0312951062511666c50bb7",
      rol: "recepcion",
      activo: true,
      created_at: now,
      updated_at: now,
    },
  ]);

  sanabaseDb.patients.insertMany([
    {
      _id: patient1Id,
      nombre_completo: "Maria Fernanda Lopez Hernandez",
      fecha_nacimiento: "1992-05-14",
      genero: "femenino",
      tipo_sangre: "O+",
      telefono: "3312345678",
      correo: "maria.lopez@ejemplo.com",
      direccion: "Av. Americas 1250, Guadalajara, Jal.",
      alergias: "Penicilina",
      historial_medico: "Sin antecedentes quirurgicos relevantes.",
      motivo_consulta: "Control general anual",
      notas: "Paciente recurrente.",
      fecha_registro: now,
      updated_at: now,
    },
    {
      _id: patient2Id,
      nombre_completo: "Carlos Eduardo Ramirez Soto",
      fecha_nacimiento: "1985-11-03",
      genero: "masculino",
      tipo_sangre: "A+",
      telefono: "3398765432",
      correo: "carlos.ramirez@ejemplo.com",
      direccion: "Calle Nueva Escocia 1885, Guadalajara, Jal.",
      alergias: "Ninguna conocida",
      historial_medico: "Hipertension leve controlada.",
      motivo_consulta: "Seguimiento de presion arterial",
      notas: "Traer bitacora semanal de presion.",
      fecha_registro: now,
      updated_at: now,
    },
  ]);

  sanabaseDb.appointments.insertOne({
    _id: appointment1Id,
    patient_id: patient1Id.toHexString(),
    user_id: recepcionId.toHexString(),
    fecha: today,
    hora: "10:00",
    motivo: "Control general anual",
    estado: "confirmada",
    notas: "Paciente confirmo por telefono.",
    created_at: now,
    updated_at: now,
  });

  sanabaseDb.consultations.insertOne({
    _id: consultation1Id,
    patient_id: patient1Id.toHexString(),
    doctor_id: adminId.toHexString(),
    appointment_id: appointment1Id.toHexString(),
    fecha: now,
    motivo: "Control general anual",
    diagnostico: "Estado de salud general optimo",
    tratamiento: "Continuar con habitos saludables y vitaminico diario",
    observaciones: "Signos vitales en parametros normales.",
    created_at: now,
    updated_at: now,
  });

  sanabaseDb.shifts.insertOne({
    _id: shift1Id,
    user_id: recepcionId.toHexString(),
    hora_inicio: now,
    hora_cierre: null,
    estado: "abierto",
    notas: "Turno matutino inicial",
    cantidad_cobros: 1,
    total_efectivo: 600.0,
    total_tarjeta: 0.0,
    total_transferencia: 0.0,
    total_ingresos: 600.0,
    duracion_minutos: 0.0,
    created_at: now,
    updated_at: now,
  });

  sanabaseDb.payments.insertOne({
    _id: payment1Id,
    patient_id: patient1Id.toHexString(),
    user_id: recepcionId.toHexString(),
    shift_id: shift1Id.toHexString(),
    appointment_id: appointment1Id.toHexString(),
    consultation_id: consultation1Id.toHexString(),
    monto: 600.0,
    concepto: "Consulta medica general",
    metodo_pago: "efectivo",
    fecha: now,
    created_at: now,
    updated_at: now,
  });

  print("Sanabase: base de datos inicializada con datos de ejemplo.");
}
