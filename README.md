# Sanabase — Parte 1: Contenedores Docker de CRUD en REST, GraphQL y MongoDB

> **Trabajo de demostración práctica — Parte 1 (Sábado 5 de diciembre):** Construir el proceso de despliegue mediante imágenes para crear contenedores de un CRUD en arquitecturas **REST** y **GraphQL**, conectados a una base de datos no relacional **MongoDB** con datos iniciales y persistencia, listo para probar en **Docker Desktop** y **Postman**.

---

## Presentación de los ingenieros

- **Institución:** Centro de Enseñanza Técnica Industrial (CETI) — Plantel Colomos
- **Carrera:** Ingeniería en Desarrollo de Software (5.° Semestre)
- **Materia:** Arquitectura de Software
- **Docente:** Francisco Javier Medina García

| Ingeniero(a) | Registro |
| :--- | :---: |
| Alberto Leonel Vidarte Rodríguez | `24310412` |
| Minerva Araceli Rivera Arias | `24310411` |
| Andre Thot Mejia Valenzuela | `24310147` |
| Ruy Felipe Padilla Martinez | `24130136` |

---

## Contexto del proyecto: Sanabase

**Sanabase** es un sistema diseñado para centralizar la administración clínica y operativa de un consultorio médico pequeño o mediano. En estos consultorios suele ser común registrar expedientes, citas, consultas y cobros en cuadernos o archivos separados, provocando pérdida o duplicidad de información, conflictos de horarios y falta de control de caja.

Para resolverlo, el proyecto implementa los módulos principales del consultorio en **Python**, exponiendo exactamente las **mismas operaciones CRUD y reglas de negocio** a través de dos arquitecturas distintas (**REST** y **GraphQL**) sobre la **misma base de datos MongoDB**:

| Módulo | Colección MongoDB | Operaciones CRUD y reglas principales |
| :--- | :--- | :--- |
| **Pacientes** | `patients` | Registro, consulta, búsqueda por nombre/teléfono/correo, actualización de expediente clínico y eliminación. |
| **Citas** | `appointments` | Programación, agenda del día, actualización de estado (`agendada`, `confirmada`, `atendida`, `cancelada`, `no_asistio`), validación de paciente existente y detección de conflictos de horario. |
| **Consultas** | `consultations` | Documentación de diagnósticos, tratamientos y observaciones ligadas a paciente, médico y cita opcional. |
| **Turnos** | `shifts` | Apertura/cierre de turno laboral por usuario (impide 2 turnos abiertos simultáneos) y cálculo automático de ingresos por método de pago. |
| **Pagos** | `payments` | Cobros en `efectivo`, `tarjeta` o `transferencia`; exige `monto > 0`, paciente existente y turno activo (`abierto`). |
| **Usuarios y Auth** | `users`, `login_rate_limits` | Gestión de cuentas (`admin`, `medico`, `recepcion`), contraseñas con `scrypt` + salt aleatorio, JWT (`httpOnly` / `Bearer`) y bloqueo temporal por fuerza bruta. |
| **Análisis** | *(agregación)* | Ingresos totales y por método de pago, consultas realizadas, pacientes totales/nuevos y citas por estado (`dia`, `semana`, `mes`, `todo`). |

---

## Estructura de archivos del repositorio

```text
proyecto-hospitales/
├── README.md                                              # Documentación del proyecto e instrucciones de prueba
├── docker-compose.yml                                     # Orquestación local de los 3 contenedores en red
├── mongodb/
│   ├── Dockerfile                                         # Imagen personalizada de MongoDB 7 con volumen /data/db
│   └── init-mongo.js                                      # Script que crea índices y datos iniciales en 6 colecciones
├── rest-api/
│   ├── Dockerfile                                         # Imagen del servicio CRUD REST (Python 3.12 + FastAPI)
│   ├── requirements.txt
│   └── app/
│       ├── config.py                                      # Variables de entorno (MONGO_URI, MONGO_DB, etc.)
│       ├── database.py                                    # Conexión PyMongo, índices y serialización de ObjectId
│       ├── security.py                                    # Hashing scrypt, JWT y control de roles
│       ├── schemas.py                                     # Validación de entradas con Pydantic
│       ├── service.py                                     # Lógica de negocio y operaciones CRUD
│       └── main.py                                        # Endpoints HTTP REST (/api/...) y Swagger (/docs)
├── graphql-api/
│   ├── Dockerfile                                         # Imagen del servicio CRUD GraphQL (Python 3.12 + Strawberry)
│   ├── requirements.txt
│   └── app/
│       ├── config.py                                      # Variables de entorno
│       ├── database.py                                    # Conexión PyMongo
│       ├── security.py                                    # Hashing scrypt, JWT y control de roles
│       ├── service.py                                     # Misma lógica de negocio y CRUD sobre MongoDB
│       ├── schema.py                                      # Tipos, Inputs, Queries y Mutations GraphQL
│       └── main.py                                        # Servidor FastAPI + endpoint /graphql
└── postman/
    └── Sanabase_CRUD_REST_GraphQL.postman_collection.json # Colección lista para probar REST y GraphQL en Postman
```

---

## Arquitectura y comparación REST vs GraphQL

```text
                     +------------------------------------+
                     |              Postman               |
                     +-----------------+------------------+
                                       |
               +-----------------------+-----------------------+
               | HTTP :8000 (REST)                             | HTTP :8001 (GraphQL)
               v                                               v
+------------------------------+                +------------------------------+
|  Contenedor: sanabase-rest   |                | Contenedor: sanabase-graphql |
|  Python + FastAPI + PyMongo  |                | Python + Strawberry + PyMongo|
+--------------+---------------+                +---------------+--------------+
               |                                                |
               +-----------------------+------------------------+
                                       | Red Docker: sanabase-net
                                       v
                    +-------------------------------------+
                    |  Contenedor: mdb (sanabase-mongo)   |
                    |  MongoDB 7 + init-mongo.js          |
                    |  Volumen: sanabase_mongo_data       |
                    +-------------------------------------+
```

Implementar exactamente el mismo CRUD en ambos contenedores permite comparar las dos arquitecturas directamente desde Postman:

| Aspecto | REST (`sanabase-rest` :8000) | GraphQL (`sanabase-graphql` :8001) |
| :--- | :--- | :--- |
| **Puntos de entrada** | Múltiples rutas por recurso (`/api/patients`, `/api/appointments`, `/api/payments`, etc.). | Un único endpoint (`POST /graphql`) para todas las lecturas y escrituras. |
| **Operaciones CRUD** | Mapeadas a verbos HTTP (`POST`, `GET`, `PUT`/`PATCH`, `DELETE`). | Separadas en `Query` (lecturas) y `Mutation` (creación, edición y borrado). |
| **Datos devueltos** | Estructura fija definida por el servidor (puede haber *over-fetching*). | El cliente elige exactamente los campos que necesita en cada consulta. |
| **Relaciones** | Requiere múltiples peticiones (ej. obtener cita y luego consultar al paciente). | Permite resolver relaciones anidadas en una sola petición (ej. `appointments { fecha motivo patient { nombreCompleto telefono } }`). |
| **Manejo de errores** | Códigos de estado HTTP semánticos (`201`, `400`, `404`, `409`, `429`). | Respuesta HTTP `200` con arreglo estructurado `errors` cuando falla una regla. |

---

## Instrucciones para probar localmente en Docker Desktop

### Requisitos previos
- **Docker Desktop** instalado y en ejecución.
- **Postman** instalado.
- Clonar el repositorio:
  ```bash
  git clone https://github.com/AndreTMV/proyecto-hospitales.git
  cd proyecto-hospitales
  ```

---

### Opción A (Recomendada): Levantar todo con Docker Compose

1. Construir las 3 imágenes y levantar los contenedores en red (`sanabase-net`) con volumen persistente (`sanabase_mongo_data`):
   ```bash
   docker compose up --build -d
   ```
2. Verificar que los 3 contenedores estén activos (`Up` / `healthy`):
   ```bash
   docker compose ps
   ```
3. Para detener los contenedores conservando los datos en MongoDB:
   ```bash
   docker compose down
   ```

---

### Opción B: Construir cada `Dockerfile` y comunicar los contenedores con `docker network create` / `connect`

1. **Crear la red de Docker y el volumen persistente:**
   ```bash
   docker network create sanabase-net
   docker volume create sanabase_mongo_data
   ```
2. **Construir las 3 imágenes a partir de cada `Dockerfile`:**
   ```bash
   docker build -t sanabase-mongo:latest ./mongodb
   docker build -t sanabase-rest:latest ./rest-api
   docker build -t sanabase-graphql:latest ./graphql-api
   ```
3. **Crear y arrancar los 3 contenedores:**
   ```bash
   # Contenedor MongoDB con datos iniciales (init-mongo.js) y volumen persistente
   docker run -d \
     --name mdb \
     -p 27017:27017 \
     -v sanabase_mongo_data:/data/db \
     -e MONGO_INITDB_DATABASE=sanabase \
     sanabase-mongo:latest

   # Contenedor API REST (puerto 8000)
   docker run -d \
     --name sanabase-rest \
     -p 8000:8000 \
     -e MONGO_URI=mongodb://mdb:27017 \
     -e MONGO_DB=sanabase \
     -e REQUIRE_AUTH=false \
     sanabase-rest:latest

   # Contenedor API GraphQL (puerto 8001)
   docker run -d \
     --name sanabase-graphql \
     -p 8001:8001 \
     -e MONGO_URI=mongodb://mdb:27017 \
     -e MONGO_DB=sanabase \
     -e REQUIRE_AUTH=false \
     sanabase-graphql:latest
   ```
4. **Conectar los 3 contenedores a la red `sanabase-net` para que se comuniquen por nombre de contenedor (`mdb`):**
   ```bash
   docker network connect sanabase-net mdb
   docker network connect sanabase-net sanabase-rest
   docker network connect sanabase-net sanabase-graphql
   ```
5. **Comprobar que los contenedores están conectados en la red:**
   ```bash
   docker network inspect sanabase-net
   docker ps
   ```

---

## Pruebas en Postman (REST y GraphQL)

### Importar la colección incluida
1. Abre **Postman** -> botón **Import**.
2. Selecciona el archivo:
   ```text
   postman/Sanabase_CRUD_REST_GraphQL.postman_collection.json
   ```
3. Verifica las variables de colección:
   - `rest_url`: `http://localhost:8000`
   - `graphql_url`: `http://localhost:8001/graphql`
4. Ejecuta las carpetas **`01 - REST API`** y **`02 - GraphQL API`**. Las peticiones de creación guardan automáticamente el `id` devuelto en las variables de la colección para encadenar consulta, actualización y eliminación.

> **Prueba cruzada REST <-> GraphQL:** Si creas un paciente en **REST** (`POST /api/patients`) y luego ejecutas la query `patients` en **GraphQL** (`POST /graphql`), el paciente aparecerá de inmediato porque ambos servicios comparten el mismo contenedor de MongoDB.

### Datos iniciales sembrados automáticamente por el contenedor MongoDB (`init-mongo.js`)
| Colección | ID predefinido | Contenido de ejemplo |
| :--- | :--- | :--- |
| `users` | `65f000000000000000000001` | `admin` / `Admin123!` (rol `admin`) |
| `users` | `65f000000000000000000002` | `recepcion` / `Recepcion123!` (rol `recepcion`) |
| `patients` | `65f000000000000000000011` | María Fernanda López Hernández (`O+`, alergia a Penicilina) |
| `patients` | `65f000000000000000000012` | Carlos Eduardo Ramírez Soto (`A+`, hipertensión controlada) |
| `appointments` | `65f000000000000000000021` | Cita confirmada para el día actual |
| `consultations` | `65f000000000000000000031` | Consulta general documentada |
| `shifts` | `65f000000000000000000041` | Turno matutino `abierto` para recepción |
| `payments` | `65f000000000000000000051` | Pago inicial de $600.00 MXN en `efectivo` |

### Endpoints REST (`http://localhost:8000`, Swagger en `/docs`)
- **Sistema:** `GET /`, `GET /health`
- **Autenticación:** `POST /api/auth/setup`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`
- **Pacientes:** `POST /api/patients`, `GET /api/patients?q=`, `GET /api/patients/{id}`, `PUT|PATCH /api/patients/{id}`, `DELETE /api/patients/{id}`
- **Citas:** `POST /api/appointments`, `GET /api/appointments`, `GET /api/appointments/today`, `GET /api/appointments/{id}`, `PUT|PATCH /api/appointments/{id}`, `DELETE /api/appointments/{id}`
- **Consultas:** `POST /api/consultations`, `GET /api/consultations`, `GET /api/consultations/{id}`, `PUT|PATCH /api/consultations/{id}`, `DELETE /api/consultations/{id}`
- **Turnos:** `POST /api/shifts`, `GET /api/shifts`, `GET /api/shifts/active/{user_id}`, `GET /api/shifts/{id}`, `PUT|PATCH /api/shifts/{id}`, `POST /api/shifts/{id}/close`, `DELETE /api/shifts/{id}`
- **Pagos:** `POST /api/payments`, `GET /api/payments`, `GET /api/payments/{id}`, `PUT|PATCH /api/payments/{id}`, `DELETE /api/payments/{id}`
- **Usuarios:** `POST /api/users`, `GET /api/users`, `GET /api/users/{id}`, `PUT|PATCH /api/users/{id}`, `PATCH /api/users/{id}/deactivate`, `DELETE /api/users/{id}`
- **Análisis:** `GET /api/analytics?periodo=dia|semana|mes|todo`

### Ejemplo rápido en Postman para GraphQL (`POST http://localhost:8001/graphql`, Body -> GraphQL)
```graphql
# Crear paciente
mutation {
  createPatient(input: {
    nombreCompleto: "Sofía Hernández Cruz"
    fechaNacimiento: "1998-04-12"
    genero: "femenino"
    tipoSangre: "A+"
    telefono: "3310203040"
    correo: "sofia@ejemplo.com"
    alergias: "Ninguna"
    motivoConsulta: "Revisión médica general"
  }) {
    id
    nombreCompleto
    telefono
    fechaRegistro
  }
}
```
```graphql
# Listar citas junto con datos anidados del paciente
query {
  appointments {
    id
    fecha
    hora
    motivo
    estado
    patient {
      id
      nombreCompleto
      telefono
    }
  }
}
```
