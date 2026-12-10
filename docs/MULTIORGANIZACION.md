# Multi-organización

Una misma instalación de PlannerOT aloja varias **organizaciones**. Cada una tiene sus propios
proyectos, actividades, etiquetas, listas, personal, ausencias, tareas e historial; nadie ve
los datos de otra organización.

## Roles

| Rol | Alcance | Qué puede hacer |
|---|---|---|
| **Superadmin** | Toda la plataforma | Ver todas las organizaciones, entrar a cualquiera como admin, crear organizaciones (aunque el registro esté cerrado), activar o desactivar cuentas |
| **Admin** | Su organización | Gestionar miembros (rol, rechazar, quitar), ver, copiar y regenerar el código de invitación, renombrar la organización, importar Excel, borrar historial |
| **Miembro** | Su organización | Trabajar con los datos de la organización |

Un usuario puede pertenecer a **varias organizaciones** con un rol distinto en cada una. Si
pertenece a una sola, entra directo; si son varias, al iniciar sesión elige cuál abrir, y
después puede cambiar desde el botón con el nombre de la organización en la barra.

## Alta y código de invitación

- **Crear una organización:** en `/registro`, pestaña *Crear organización*. Quien la crea queda
  como admin. Un usuario que ya tiene cuenta puede crear otra desde el selector de organización.
- **Invitar:** en *Usuarios*, el admin ve el código (`XXXX-XXXX-XXXX`) y puede copiar el código o
  el link de registro (`/registro?codigo=…`, que ya trae el código cargado).
- **Sumarse:** quien no tiene cuenta se registra con el código y **entra directo** como miembro.
  Quien ya tiene cuenta usa *Unirme con un código* en el selector.
- **Regenerar** el código invalida el anterior, sin afectar a los miembros actuales.
  **Desactivar la invitación** impide nuevos ingresos hasta reactivarla.
- **Rechazar** a un miembro le quita el acceso **al instante**, incluso con la sesión abierta, y
  no puede volver a sumarse con el código. El admin puede reactivarlo.
- **Quitar** a un miembro lo saca de la organización. Si no pertenece a ninguna otra, su cuenta
  se elimina.

Reglas de protección:
- Una organización siempre conserva al menos un admin activo.
- Nadie puede cambiar su propio rol ni rechazarse a sí mismo.
- Las cuentas son globales. Un admin de organización **no** puede cambiar el nombre ni la
  contraseña de alguien que también pertenece a otra organización; solo puede hacerlo esa
  persona o el superadmin. Así un admin no puede apropiarse del acceso de otro en otra
  organización.

## Configuración (`backend/config.yaml`)

```yaml
organizaciones:
  registro_abierto: true          # false: solo el superadmin crea organizaciones
  nombre_inicial: "Organización principal"

rate_limit:
  registro: "5/minute"            # registro, crear organización y unirse con código, por IP
```

Con `registro_abierto: false`, la pestaña *Crear organización* desaparece, pero los códigos de
invitación siguen funcionando.

## Actualizar una instalación existente

La primera vez que arranca la nueva versión sobre una base anterior, de una sola organización,
la migración se hace sola:

1. Guarda una copia de la base: `plannerot.db.pre-multiorg-AAAAMMDD-HHMMSS.bak`.
2. Mueve **todos** los datos y usuarios a la organización inicial (`nombre_inicial`).
3. Cada usuario queda como miembro, y como admin si antes era administrador.
4. El usuario `seed.admin_username` (por defecto `admin`) queda como **superadmin**. Si no
   existe, el superadmin es el primer administrador.

Todo ocurre en una única transacción: si algo falla, la base queda como estaba. La migración
automática está implementada para SQLite. Si un servidor perdió el acceso de superadmin,
`manage.py set-password <usuario>` (o `set-password.bat`) crea el usuario como superadmin.

## Cómo funciona por dentro

- Las 12 tablas de datos tienen `organizacion_id`. Las unicidades pasan a ser por organización:
  dos organizaciones pueden tener la etiqueta "Urgente" o la persona "Juan Pérez".
- La organización activa viaja en el JWT (`org`) y **se revalida contra la base en cada
  request**: por eso un rechazo tiene efecto inmediato.
- `app/core/tenancy.py` agrega automáticamente `WHERE organizacion_id = …` a toda consulta, alta,
  actualización y borrado del ORM, y completa `organizacion_id` al insertar. Los endpoints no
  filtran a mano.
- **Si una consulta llega sin organización activa, falla.** No devuelve datos de todas.
  `tests/test_multiorg.py` recorre todas las rutas de la API con un token sin organización y
  verifica que ninguna responda con datos.
- **IDs globales:** `PRY-001`, `ACT-001`… son únicos en toda la plataforma. Al importar un Excel
  exportado de otra organización, los IDs que ya existen se renumeran con el mismo prefijo, y se
  actualizan sus referencias (proyecto, actividad, dependencias, persona). La respuesta del
  import informa `ids_renumerados`.
- El WebSocket separa los avisos por organización: un cambio solo refresca a las sesiones de esa
  organización.
