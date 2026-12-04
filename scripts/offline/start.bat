@echo off
setlocal

REM ============================================================
REM  PlannerOT - Iniciar
REM  Si los servicios estan instalados los inicia; si no, levanta
REM  API y web en dos ventanas (cerrarlas o usar stop.bat para detener).
REM ============================================================

call "%~dp0_env.bat"

sc query "%SVC_API%" >nul 2>&1 && (
    echo Iniciando servicios...
    net start "%SVC_API%" 2>nul
    net start "%SVC_WEB%" 2>nul
    goto :done
)

if not exist "%BACKEND%\config.yaml" (echo ERROR: falta config.yaml; ejecutar install.bat primero. & exit /b 1)
echo Iniciando en primer plano (sin servicios)...
start "PlannerOT API" /d "%BACKEND%" "%PY%" manage.py serve
REM La ventana nueva hereda estas variables
set "NODE_ENV=production"
set "PORT=%WEB_PORT%"
set "HOSTNAME=0.0.0.0"
set "NEXT_TELEMETRY_DISABLED=1"
start "PlannerOT Web" /d "%FRONTEND%" "%NODE%" server.js

:done
echo.
echo Acceso: http://%PUBLIC_HOST%:%WEB_PORT%
endlocal
exit /b 0
