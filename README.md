# OtPlanner · PlannerOT

**Planificación de proyectos industriales OT: tablero Kanban, Gantt interactivo, checklist con
horas, equipo y ausencias, auditoría y Excel — en una app web multiusuario con tiempo real.**

Migración completa del planificador monolítico `Kanban.html` (que guardaba todo en un `.xlsx`
desde el navegador) a una arquitectura cliente/servidor: **FastAPI + SQLAlchemy + SQLite/PostgreSQL**
en el backend y **Next.js 16 + React 19 + Tailwind 3 + shadcn/ui** en el frontend, con autenticación
JWT, roles, WebSocket y API REST documentada.

![Tablero Kanban](docs/screenshots/tablero.png)

![Gantt de proyecto con dependencias](docs/screenshots/proyecto-gantt.png)

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/plan-mensual.png" alt="Plan mensual"><br><sub><b>Plan mensual</b>: tareas por persona, ausencias y horas por semana.</sub></td>
    <td width="50%"><img src="docs/screenshots/dashboard.png" alt="Dashboard"><br><sub><b>Dashboard</b>: estado, prioridad, carga por responsable y área.</sub></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/organizaciones.png" alt="Selector de organización"><br><sub><b>Multi-organización</b>: el usuario elige qué organización abrir.</sub></td>
    <td><img src="docs/screenshots/usuarios.png" alt="Usuarios e invitación"><br><sub><b>Usuarios</b>: código de invitación, roles y rechazo de miembros.</sub></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/registro.png" alt="Registro con código"><br><sub><b>Registro</b>: con el link de invitación el código ya viene cargado.</sub></td>
    <td></td>
  </tr>
</table>

<sub>Capturas generadas con el dataset ficticio de <code>scripts/generate_demo_xlsx.py</code>.</sub>

---

## Funcionalidades

- **Tablero Kanban** con drag & drop entre estados, KPIs en vivo, 10 filtros multi-select,
  lógica AND/OR de etiquetas, búsqueda global, rango de fechas y **límites WIP** por columna.
- **Gantt por proyecto**: arrastre de barras con **cascada de dependencias** finish-to-start,
  líneas de dependencia SVG, reordenamiento de filas, hitos ◆, fila de ausencias del equipo,
  zoom y ancho de columna ajustables, fines de semana y línea de hoy.
- **Gantt global** de todos los proyectos con filtros e impresión.
- **Modo Checklist** por proyecto con horas estimadas y demanda (Alta/Media/Baja); avance
  ponderado por peso en modo Gantt y por ítems hechos en modo Checklist.
- **Comentarios por actividad**, chat de proyecto, notas y enlaces.
- **Dashboard** con gráficos (estado, prioridad, carga por responsable, área), vencidos/por
  vencer y horas de checklist.
- **Etiquetas y listas desplegables** con renombrado que **propaga** a todos los usos.
- **Personal y ausencias** (Vacaciones/Trámite/Franco/Franco Generado) con matemática de francos.
- **Plan mensual**: tareas cargadas a mano por persona, independientes de los proyectos, con
  arrastre para reprogramar o reasignar, ausencias del equipo y horas por semana.
- **Historial de cambios** auditado por usuario y fecha.
- **Multi-organización**: cada organización tiene sus propios proyectos y datos. Se crea desde
  `/registro`, se invita con un código y un usuario puede pertenecer a varias (elige cuál
  abrir al entrar). Roles admin y miembro por organización, y superadmin de plataforma.
  Ver [docs/MULTIORGANIZACION.md](docs/MULTIORGANIZACION.md).
- **Multiusuario en tiempo real**: cada cambio se broadcastea por WebSocket a las sesiones
  de la misma organización.
- **Excel compatible con el Planner original**: export/import de las hojas `Proyectos`,
  `Actividades`, `Etiquetas`, `Listas`, `Comentarios_Act`, `Historial_Cambios`, `Subtareas`,
  `Hitos`, `Personal`, `Ausencias`, `Checklist_Proyecto` y `Tareas` (plan mensual). El import
  reemplaza los datos de la organización activa.
- **Modo oscuro**, navegación barra superior o sidebar, 4 estilos de tabla, impresión,
  y diseño responsive (menú lateral por debajo de 1280 px; el tablero scrollea horizontal en móvil).

## Stack

| Capa | Tecnologías |
|---|---|
| Backend | Python 3.13 · FastAPI · SQLAlchemy 2.0 · Pydantic v2 · SQLite/PostgreSQL · JWT (PyJWT) · bcrypt · slowapi · openpyxl |
| Frontend | Next.js 16 (App Router) · React 19 · TypeScript · Tailwind 3 · shadcn/ui (Radix) · TanStack Query 5 · axios · recharts · lucide-react |
| Tiempo real | WebSocket `/ws` con invalidación de cache del cliente |
| Config | `backend/config.yaml` (YAML tipado) · `frontend/public/runtime-config.js` (API URL sin rebuild) |

## Puesta en marcha

### Arranque rápido (Windows)

```bat
scripts\dev.bat            :: crea .venv, config.yaml e instala dependencias si faltan
scripts\dev.bat --install  :: fuerza reinstalar dependencias
```

Abre dos ventanas (API con `--reload` en `:8000`, Next en `:3000`) y el navegador en el login.

### Instalación en servidor sin internet

`scripts\build-bundle.bat` genera un ZIP autocontenido (Python embebido, Node portable, NSSM);
en el servidor se ejecuta `scripts\install.bat`. Ver **[docs/INSTALACION_OFFLINE.md](docs/INSTALACION_OFFLINE.md)**.

### Paso a paso manual

### 1. Backend

```bash
cd backend
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt     # Windows (Linux: .venv/bin/pip)
copy config.yaml.example config.yaml              # editar secret JWT y CORS
.venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Al arrancar con la base vacía se hace **seed idempotente** desde `base_docs/demo.xlsx`
(dataset ficticio generado por `scripts/generate_demo_xlsx.py`) y se crea
el usuario administrador. API y docs interactivas: `http://localhost:8000/docs`.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev          # http://localhost:3000
# producción:
npm run build && npm start
```

La URL del backend se edita en `frontend/public/runtime-config.js` sin necesidad de rebuild.

### 3. Ingresar

Usuario inicial del seed en desarrollo: **`admin` / `admin123`** (`seed.admin_password` de
`config.yaml`), superadmin de la plataforma; cambiarla con
`.venv/Scripts/python manage.py set-password admin`. El instalador offline pide la contraseña
y no usa ese valor. Otros usuarios se registran en `/registro`: con el código
de invitación de una organización o creando la suya.

## Tests

```bash
cd backend && .venv/Scripts/python -m pytest tests/ -q     # tests de API, reglas, seed y seguridad
```

## Estructura

```
backend/    API FastAPI: core (config/db/security/ws), models, schemas, crud (reglas), api, utils (seed/excel)
frontend/   Next.js App Router: lib (api/services/types), hooks, components (board/project/personal/ui), app/(app)
base_docs/  Kanban.html original, demo.xlsx (seed ficticio), arch.md y style.md (documentos base)
scripts/    dev.bat (desarrollo), build-bundle.bat + offline/ (instalación offline), generate_demo_xlsx.py
docs/       Instalación offline, multi-organización y capturas (screenshots/)
Project.md  Documentación completa: arquitectura, modelo de datos, reglas de negocio, API, paridad
```

## Documentación

Toda la arquitectura, el modelo de datos, las reglas de negocio (rollup, cascada, propagación,
francos), el contrato de API, el sistema visual y la matriz de paridad con el monolito original
están en **[Project.md](Project.md)**.

## Notas

- `backend/config.yaml` y la base SQLite **no se versionan** (contienen secrets/datos);
  usar `config.yaml.example` como plantilla.
- **Privacidad:** el repo contiene únicamente datos ficticios (`demo.xlsx` y capturas generadas
  con él). El Excel real del negocio (`bd.xlsx`) está ignorado por git y nunca se publica.
- Para PostgreSQL: cambiar `database.type` en `config.yaml` (mismo ORM, sin cambios de código).
- El import de Excel (solo admin) **reemplaza** los datos actuales; el export es no destructivo.