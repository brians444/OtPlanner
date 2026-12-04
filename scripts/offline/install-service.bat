@echo off
setlocal enabledelayedexpansion

REM ============================================================
REM  PlannerOT - Registrar servicios de Windows (NSSM)
REM    PlannerOT-API : API FastAPI   (python.exe manage.py serve)
REM    PlannerOT-Web : frontend Next (node.exe server.js)
REM  Ambos arrancan con Windows, se reinician si fallan y corren
REM  como NT AUTHORITY\LocalService (cuenta sin privilegios).
REM  Ejecutar como Administrador.
REM ============================================================

call "%~dp0_env.bat"
net session >nul 2>&1 || (echo ERROR: ejecutar como Administrador. & exit /b 1)
if not exist "%BACKEND%\config.yaml" (echo ERROR: falta config.yaml; ejecutar install.bat primero. & exit /b 1)
if not exist "%LOGS%" mkdir "%LOGS%"

call :install_one "%SVC_API%" "%PY%" "manage.py serve" "%BACKEND%" "PlannerOT API" "API de PlannerOT (FastAPI)" || exit /b 1
"%NSSM%" set "%SVC_API%" AppEnvironmentExtra PYTHONUNBUFFERED=1 >nul

call :install_one "%SVC_WEB%" "%NODE%" "server.js" "%FRONTEND%" "PlannerOT Web" "Frontend de PlannerOT (Next.js)" || exit /b 1
"%NSSM%" set "%SVC_WEB%" AppEnvironmentExtra NODE_ENV=production PORT=%WEB_PORT% HOSTNAME=0.0.0.0 NEXT_TELEMETRY_DISABLED=1 >nul

echo Iniciando servicios...
"%NSSM%" start "%SVC_API%"
"%NSSM%" start "%SVC_WEB%"

echo.
echo Servicios instalados. Logs en %LOGS%
echo Acceso: http://%PUBLIC_HOST%:%WEB_PORT%
endlocal
exit /b 0

REM ------------------------------------------------------------
REM :install_one NOMBRE EJECUTABLE ARGS DIRECTORIO DISPLAY DESCRIPCION
REM ------------------------------------------------------------
:install_one
set "N=%~1"
sc query "%N%" >nul 2>&1
if errorlevel 1 (
    "%NSSM%" install "%N%" "%~2" >nul || (echo ERROR: no se pudo crear %N% & exit /b 1)
) else (
    echo Servicio %N% ya existe: se reconfigura.
    "%NSSM%" stop "%N%" >nul 2>&1
)
"%NSSM%" set "%N%" Application "%~2" >nul
"%NSSM%" set "%N%" AppParameters "%~3" >nul
"%NSSM%" set "%N%" AppDirectory "%~4" >nul
"%NSSM%" set "%N%" DisplayName "%~5" >nul
"%NSSM%" set "%N%" Description "%~6" >nul
"%NSSM%" set "%N%" Start SERVICE_AUTO_START >nul
"%NSSM%" set "%N%" AppExit Default Restart >nul
"%NSSM%" set "%N%" AppRestartDelay 5000 >nul
"%NSSM%" set "%N%" AppStdout "%LOGS%\%N%.log" >nul
"%NSSM%" set "%N%" AppStderr "%LOGS%\%N%.log" >nul
"%NSSM%" set "%N%" AppRotateFiles 1 >nul
"%NSSM%" set "%N%" AppRotateOnline 1 >nul
"%NSSM%" set "%N%" AppRotateBytes 10485760 >nul
sc config "%N%" obj= "NT AUTHORITY\LocalService" password= "" >nul || (echo ERROR: no se pudo asignar la cuenta LocalService a %N% & exit /b 1)
echo   %N% OK
exit /b 0
