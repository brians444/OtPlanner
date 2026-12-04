@echo off
setlocal enabledelayedexpansion

REM ============================================================
REM  PlannerOT - Instalacion / actualizacion OFFLINE
REM
REM  Uso (como Administrador, desde el bundle descomprimido):
REM      scripts\install.bat [CARPETA_DESTINO]      (por defecto C:\PlannerOT)
REM
REM  Instalacion nueva:
REM    copia runtime + app, genera config.yaml con secret JWT aleatorio,
REM    crea la base vacia, pide la contrasena del admin, restringe permisos
REM    de la carpeta y opcionalmente abre el firewall y crea los servicios.
REM  Actualizacion (si el destino ya tiene config.yaml):
REM    detiene servicios, respalda la base y config.yaml en backups\,
REM    reemplaza el codigo conservando datos/config y vuelve a arrancar.
REM ============================================================

echo ============================================================
echo  PlannerOT - Instalacion offline
echo ============================================================

net session >nul 2>&1 || (echo ERROR: ejecutar como Administrador ^(clic derecho ^> Ejecutar como administrador^). & goto :fail)

for %%I in ("%~dp0..") do set "SRC=%%~fI"
if not exist "%SRC%\runtime\python\python.exe" (echo ERROR: no se encuentra el runtime en %SRC%. Ejecutar desde el bundle descomprimido. & goto :fail)
if exist "%SRC%\VERSION.txt" (for /f "usebackq delims=" %%v in ("%SRC%\VERSION.txt") do (echo  %%v & goto :ver_done))
:ver_done

REM --- Carpeta destino ---
set "TARGET=C:\PlannerOT"
if not "%~1"=="" (set "TARGET=%~1") else (set /p "TARGET=Carpeta de instalacion [!TARGET!]: ")
for %%I in ("!TARGET!") do set "TARGET=%%~fI"
set "BACKEND=!TARGET!\app\backend"
set "PY=!TARGET!\runtime\python\python.exe"

set "UPGRADE=0"
if exist "!BACKEND!\config.yaml" set "UPGRADE=1"

REM --- Valores actuales (si es actualizacion) o por defecto ---
set "PUBLIC_HOST=%COMPUTERNAME%"
set "API_PORT=8000"
set "WEB_PORT=3000"
if exist "!TARGET!\settings.bat" call "!TARGET!\settings.bat"

echo.
if "!UPGRADE!"=="1" (echo Modo: ACTUALIZACION de !TARGET!) else (echo Modo: INSTALACION NUEVA en !TARGET!)
echo Nombre o IP con el que los usuarios van a acceder ^(ej. servidor-ot o 10.0.0.15^).
set /p "PUBLIC_HOST=Host publico [!PUBLIC_HOST!]: "
set /p "API_PORT=Puerto de la API [!API_PORT!]: "
set /p "WEB_PORT=Puerto web [!WEB_PORT!]: "
echo.
echo Resumen: destino=!TARGET!  web=http://!PUBLIC_HOST!:!WEB_PORT!  api=http://!PUBLIC_HOST!:!API_PORT!
set "OK=S"
set /p "OK=Continuar? [S/n]: "
if /i "!OK!"=="n" (echo Cancelado. & goto :end)

REM --- Detener servicios existentes ---
set "HAD_SERVICES=0"
sc query PlannerOT-API >nul 2>&1 && (
    set "HAD_SERVICES=1"
    echo.
    echo Deteniendo servicios...
    net stop PlannerOT-Web >nul 2>&1
    net stop PlannerOT-API >nul 2>&1
)

REM --- Respaldo de datos (actualizacion) ---
if "!UPGRADE!"=="1" (
    for /f %%d in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd-HHmmss"') do set "STAMP=%%d"
    set "BK=!TARGET!\backups\!STAMP!"
    mkdir "!BK!" >nul 2>&1
    copy /y "!BACKEND!\config.yaml" "!BK!\" >nul
    if exist "!BACKEND!\*.db" copy /y "!BACKEND!\*.db" "!BK!\" >nul
    echo Respaldo de base y config en !BK!
)

REM --- Copia de archivos (conserva config.yaml, *.db, settings.bat, logs, backups) ---
echo.
echo [1/6] Copiando archivos...
if /i "!SRC!"=="!TARGET!" (
    echo   El bundle ya esta en el destino: no se copia.
) else (
    call :mirror "runtime" || goto :fail
    call :mirror "app\frontend" || goto :fail
    call :mirror "app\backend\app" || goto :fail
    call :mirror "scripts" || goto :fail
    call :mirror "docs" || goto :fail
    robocopy "!SRC!\app\backend" "!BACKEND!" manage.py requirements.txt config.yaml.example /NFL /NDL /NJH /NJS /NP >nul
    if errorlevel 8 goto :fail
    copy /y "!SRC!\VERSION.txt" "!TARGET!\" >nul 2>&1
)
if not exist "!TARGET!\logs" mkdir "!TARGET!\logs"

REM --- Permisos: solo Administradores/SYSTEM; el servicio (LocalService) lee ---
REM     y escribe solo donde hace falta. Evita que usuarios locales lean el
REM     secret JWT de config.yaml o copien la base. SIDs: independientes del idioma.
echo [2/6] Restringiendo permisos de la carpeta...
icacls "!TARGET!" /inheritance:r /grant:r "*S-1-5-32-544:(OI)(CI)F" "*S-1-5-18:(OI)(CI)F" "*S-1-5-19:(OI)(CI)RX" /Q >nul || goto :fail
icacls "!BACKEND!" /grant "*S-1-5-19:(OI)(CI)M" /Q >nul
icacls "!TARGET!\logs" /grant "*S-1-5-19:(OI)(CI)M" /Q >nul
if not exist "!TARGET!\app\frontend\.next\cache" mkdir "!TARGET!\app\frontend\.next\cache"
icacls "!TARGET!\app\frontend\.next\cache" /grant "*S-1-5-19:(OI)(CI)M" /Q >nul

REM --- config.yaml ---
echo [3/6] Configuracion...
set "FRESH=0"
if not exist "!BACKEND!\config.yaml" (
    set "FRESH=1"
    pushd "!BACKEND!"
    "!PY!" manage.py init-config --public-host "!PUBLIC_HOST!" --api-port !API_PORT! --web-port !WEB_PORT!
    set "RC=!errorlevel!"
    popd
    if not "!RC!"=="0" goto :fail
)
call "!TARGET!\scripts\configure-host.bat" "!PUBLIC_HOST!" "!API_PORT!" "!WEB_PORT!" --no-restart || goto :fail

REM --- Base de datos (crea tablas nuevas; no toca datos existentes) ---
echo [4/6] Base de datos...
pushd "!BACKEND!"
"!PY!" manage.py init-db
set "RC=!errorlevel!"
popd
if not "!RC!"=="0" goto :fail

if "!FRESH!"=="1" (
    echo.
    echo Defini la contrasena del usuario administrador ^(minimo 8 caracteres^).
    call "!TARGET!\scripts\set-password.bat" || goto :fail
)

REM --- Firewall ---
echo.
echo [5/6] Firewall
set "FW=S"
set /p "FW=Abrir los puertos !WEB_PORT! y !API_PORT! en el firewall de Windows? [S/n]: "
if /i not "!FW!"=="n" (
    netsh advfirewall firewall delete rule name="PlannerOT Web" >nul 2>&1
    netsh advfirewall firewall delete rule name="PlannerOT API" >nul 2>&1
    netsh advfirewall firewall add rule name="PlannerOT Web" dir=in action=allow protocol=TCP localport=!WEB_PORT! >nul
    netsh advfirewall firewall add rule name="PlannerOT API" dir=in action=allow protocol=TCP localport=!API_PORT! >nul
    echo   Reglas "PlannerOT Web" y "PlannerOT API" creadas.
)

REM --- Servicios ---
echo.
echo [6/6] Servicios de Windows
set "SVC=S"
if "!HAD_SERVICES!"=="0" set /p "SVC=Instalar como servicios (arranque automatico con Windows)? [S/n]: "
if /i not "!SVC!"=="n" (
    call "!TARGET!\scripts\install-service.bat" || goto :fail
) else (
    echo   Sin servicios. Para iniciar manualmente: !TARGET!\scripts\start.bat
)

echo.
echo ============================================================
echo  PlannerOT instalado en !TARGET!
echo  Acceso:  http://!PUBLIC_HOST!:!WEB_PORT!
echo  Usuario: admin ^(o el que ya existiera^)
echo  Scripts: !TARGET!\scripts  ^(start, stop, set-password, configure-host...^)
echo  Logs:    !TARGET!\logs
echo ============================================================
goto :end

REM ------------------------------------------------------------
REM :mirror SUBCARPETA  - replica SRC\x en TARGET\x (borra sobrantes)
REM ------------------------------------------------------------
:mirror
robocopy "!SRC!\%~1" "!TARGET!\%~1" /MIR /XD __pycache__ /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 (echo ERROR copiando %~1 & exit /b 1)
exit /b 0

:fail
echo.
echo ============================================================
echo  ERROR: la instalacion no se completo. Revisar los mensajes.
if "!UPGRADE!"=="1" if defined BK echo  Respaldo de datos previo: !BK!
echo ============================================================
endlocal
pause
exit /b 1

:end
endlocal
pause
exit /b 0
