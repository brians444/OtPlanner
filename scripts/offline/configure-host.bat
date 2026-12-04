@echo off
setlocal enabledelayedexpansion

REM ============================================================
REM  PlannerOT - Configurar host/puertos publicos
REM
REM  Uso interactivo:   configure-host.bat
REM  Uso no interactivo: configure-host.bat HOST API_PORT WEB_PORT
REM
REM  Actualiza: settings.bat, CORS de config.yaml, la URL del backend
REM  que usa el navegador (runtime-config.js) y, si existen, los servicios.
REM ============================================================

call "%~dp0_env.bat"

if not "%~3"=="" (
    set "PUBLIC_HOST=%~1"
    set "API_PORT=%~2"
    set "WEB_PORT=%~3"
) else (
    echo Nombre o IP con el que los usuarios acceden al servidor.
    set /p "PUBLIC_HOST=Host publico [!PUBLIC_HOST!]: "
    set /p "API_PORT=Puerto de la API [!API_PORT!]: "
    set /p "WEB_PORT=Puerto web [!WEB_PORT!]: "
)

echo !API_PORT!| findstr /r "^[0-9][0-9]*$" >nul || (echo ERROR: puerto de API invalido: !API_PORT! & exit /b 1)
echo !WEB_PORT!| findstr /r "^[0-9][0-9]*$" >nul || (echo ERROR: puerto web invalido: !WEB_PORT! & exit /b 1)
if "!API_PORT!"=="!WEB_PORT!" (echo ERROR: la API y la web no pueden usar el mismo puerto. & exit /b 1)

REM --- settings.bat ---
> "%SETTINGS%" (
    echo @echo off
    echo REM Generado por configure-host.bat - editar con ese script
    echo set "PUBLIC_HOST=!PUBLIC_HOST!"
    echo set "API_PORT=!API_PORT!"
    echo set "WEB_PORT=!WEB_PORT!"
)

REM --- Esquema: https si config.yaml tiene certificado configurado ---
set "SCHEME=http"
for /f %%s in ('call "%PY%" -c "import yaml;c=yaml.safe_load(open(r'%BACKEND%\config.yaml',encoding='utf-8'));s=c['server'];print('https' if s.get('ssl_certfile') and s.get('ssl_keyfile') else 'http')"') do set "SCHEME=%%s"

REM --- CORS + puerto de la API en config.yaml ---
pushd "%BACKEND%"
"%PY%" "%MANAGE%" set-cors --public-host "!PUBLIC_HOST!" --web-port !WEB_PORT! --api-port !API_PORT!
set "RC=!errorlevel!"
popd
if not "!RC!"=="0" (echo ERROR: no se pudo actualizar config.yaml & exit /b 1)

REM --- URL del backend para el navegador ---
> "%FRONTEND%\public\runtime-config.js" (
    echo // Generado por configure-host.bat. Editable sin recompilar.
    echo window.__PLANNEROT_CONFIG__ = {
    echo   API_URL: "!SCHEME!://!PUBLIC_HOST!:!API_PORT!",
    echo };
)
echo URL del backend: !SCHEME!://!PUBLIC_HOST!:!API_PORT!

REM --- Servicios: actualizar entorno del frontend y reiniciar ---
sc query "%SVC_WEB%" >nul 2>&1 && (
    "%NSSM%" set "%SVC_WEB%" AppEnvironmentExtra NODE_ENV=production PORT=!WEB_PORT! HOSTNAME=0.0.0.0 NEXT_TELEMETRY_DISABLED=1 >nul
)
if /i not "%~4"=="--no-restart" (
    sc query "%SVC_API%" >nul 2>&1 && (
        echo Reiniciando servicios...
        "%NSSM%" restart "%SVC_API%" >nul
        "%NSSM%" restart "%SVC_WEB%" >nul
    )
)

echo.
echo Acceso: http://!PUBLIC_HOST!:!WEB_PORT!
endlocal
exit /b 0
