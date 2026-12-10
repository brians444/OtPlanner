# PlannerOT — Instalación offline en servidor Windows

El bundle es autocontenido: trae Python embebido con todas las dependencias ya instaladas,
`node.exe` portable con el frontend compilado y NSSM para los servicios. El servidor **no
necesita internet, ni Python, ni Node instalados**.

## 1. Generar el bundle (máquina de desarrollo con internet)

```bat
scripts\build-bundle.bat
```

Genera `build\PlannerOT-<fecha>-<commit>.zip`. Las descargas quedan en caché en
`build\downloads\`. Node.js se verifica contra el `SHASUMS256.txt` oficial, y `VERSION.txt`
lista los SHA256 de los runtimes y las versiones exactas de los paquetes Python.

> Cerrar `npm run dev` antes de construir: el script ejecuta `npm ci`, que reinstala `node_modules`.

## 2. Instalar en el servidor

1. Copiar el ZIP al servidor y descomprimirlo.
2. Clic derecho en `PlannerOT\scripts\install.bat` → **Ejecutar como administrador**.
3. Responder:
   - carpeta de instalación (por defecto `C:\PlannerOT`);
   - **host público**: nombre o IP con el que los usuarios abren la app;
   - puertos de la API (8000) y la web (3000);
   - contraseña del usuario `admin` (mínimo 8 caracteres);
   - si se abren los puertos en el firewall y si se instalan los servicios.
4. Abrir `http://<host>:<puerto web>` desde un navegador de la red.

La instalación nueva arranca con la **base vacía** (solo catálogos por defecto). Para cargar los
datos del negocio: *Configuración → Importar Excel* con el usuario admin.

### Qué hace el instalador

| Paso | Detalle |
|---|---|
| Archivos | Copia `runtime\`, `app\`, `scripts\`, `docs\` al destino |
| Permisos | Quita la herencia de la carpeta: solo Administradores y SYSTEM tienen acceso total. El servicio (`LocalService`) solo puede leer, y escribir en `app\backend` (base), `logs\` y la caché de Next |
| Config | Genera `app\backend\config.yaml` con un secret JWT aleatorio y CORS para el host indicado |
| Base | Crea las tablas SQLite en `app\backend\plannerot.db` |
| Admin | Pide la contraseña del `admin`; la del seed es aleatoria y nunca se usa |
| Servicios | `PlannerOT-API` y `PlannerOT-Web`, arranque automático, reinicio ante fallos, cuenta `NT AUTHORITY\LocalService` |

## 3. Actualizar

Generar un bundle nuevo, descomprimirlo en el servidor y volver a ejecutar `scripts\install.bat`
apuntando a la misma carpeta. El instalador:

- detiene los servicios;
- respalda `config.yaml` y la base en `backups\<fecha>\`;
- reemplaza el código **sin tocar** `config.yaml`, `*.db`, `settings.bat`, `logs\` ni `backups\`;
- crea las tablas nuevas que traiga la versión y vuelve a arrancar los servicios.

> Las columnas nuevas en tablas existentes no se migran solas (no hay migraciones Alembic
> todavía). Si una versión las agrega, se indicará en sus notas.

> **Actualización a multi-organización:** al primer arranque, la base anterior se migra sola.
> Antes de hacerlo guarda `plannerot.db.pre-multiorg-<fecha>.bak` junto a la base. Todos los
> datos y usuarios quedan en la "Organización principal" y `admin` queda como superadmin.
> Por defecto cualquiera puede crear su organización desde `/registro`; en un servidor
> interno conviene evaluar `organizaciones.registro_abierto: false` en `config.yaml`.
> Ver [MULTIORGANIZACION.md](MULTIORGANIZACION.md).

## 4. Operación

Scripts en `<instalación>\scripts\` (ejecutar como administrador):

| Script | Uso |
|---|---|
| `start.bat` / `stop.bat` | Inicia/detiene los servicios (o las ventanas si no hay servicios) |
| `install-service.bat` / `uninstall-service.bat` | Crea/quita los servicios de Windows |
| `configure-host.bat` | Cambia host o puertos: actualiza CORS, la URL del backend y reinicia |
| `set-password.bat [usuario]` | Cambia la contraseña (o crea un admin); recupera el acceso perdido |

Logs: `<instalación>\logs\PlannerOT-API.log` y `PlannerOT-Web.log` (rotan a los 10 MB).

## 5. HTTPS (recomendado)

Sin HTTPS las contraseñas y los tokens viajan en claro por la red. Opciones:

- **Certificado propio de la API:** completar `server.ssl_certfile` y `server.ssl_keyfile` en
  `config.yaml`, ejecutar `configure-host.bat` (pasa la URL a `https://`) y reiniciar.
- **Reverse proxy** (IIS con ARR, nginx, Caddy) que termine TLS delante de ambos puertos; en ese
  caso conviene cerrar los puertos 3000/8000 al exterior del servidor.

## 6. Problemas frecuentes

| Síntoma | Causa probable |
|---|---|
| El login dice *Network Error* | Puerto de la API cerrado en el firewall, o el host público no coincide con el que usa el navegador (`configure-host.bat`) |
| Error de CORS en la consola del navegador | Se accede por un nombre/IP distinto del configurado: ejecutar `configure-host.bat` con ese nombre |
| El servicio no arranca | Revisar `logs\`; puerto ocupado (`netstat -ano \| findstr :8000`) |
| Se olvidó la contraseña del admin | `scripts\set-password.bat admin` |
