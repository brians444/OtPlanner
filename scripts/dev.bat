@echo off
setlocal enabledelayedexpansion

REM ============================================================
REM  PlannerOT - Entorno de desarrollo local
REM
REM  Uso:   scripts\dev.bat            levanta backend + frontend
REM         scripts\dev.bat --install  fuerza reinstalar dependencias
REM
REM  - Backend : http://127.0.0.1:8000  (uvicorn --reload, docs en /docs)
REM  - Frontend: http://localhost:3000  (next dev)
REM  Cada uno corre en su propia ventana; cerrarla detiene el proceso.
REM ============================================================

set "ROOT=%~dp0.."
for %%I in ("%ROOT%") do set "ROOT=%%~fI"
set "BACKEND=%ROOT%\backend"
set "FRONTEND=%ROOT%\frontend"
set "VENV_PY=%BACKEND%\.venv\Scripts\python.exe"
set "API_PORT=8000"
set "WEB_PORT=3000"
set "FORCE_INSTALL=0"
if /i "%~1"=="--install" set "FORCE_INSTALL=1"

echo ============================================================
echo  PlannerOT - modo desarrollo
echo ============================================================

REM --- Prerrequisitos ---
where python >nul 2>&1 || (echo ERROR: no se encontro python en el PATH. & goto :fail)
where npm >nul 2>&1 || (echo ERROR: no se encontro npm en el PATH. Instalar Node.js. & goto :fail)

REM --- Backend: venv + dependencias ---
if not exist "%VENV_PY%" (
    echo [backend] Creando entorno virtual...
    python -m venv "%BACKEND%\.venv" || goto :fail
    set "FORCE_INSTALL=1"
)
if "%FORCE_INSTALL%"=="1" (
    echo [backend] Instalando dependencias Python...
    "%VENV_PY%" -m pip install --upgrade pip -q
    "%VENV_PY%" -m pip install -r "%BACKEND%\requirements.txt" -q || goto :fail
)

REM --- Backend: config.yaml con secret JWT aleatorio ---
if not exist "%BACKEND%\config.yaml" (
    echo [backend] Creando config.yaml desde config.yaml.example con secret aleatorio...
    "%VENV_PY%" -c "import secrets,pathlib;p=pathlib.Path(r'%BACKEND%');t=(p/'config.yaml.example').read_text(encoding='utf-8');(p/'config.yaml').write_text(t.replace('CHANGE_ME_RANDOM_SECRET',secrets.token_hex(32)),encoding='utf-8')" || goto :fail
    echo [backend] Usuario inicial: admin / admin123  ^(cambiarlo en Usuarios^)
)

REM --- Frontend: dependencias ---
REM Se mira el binario y no solo la carpeta: un "npm ci" interrumpido (p.ej. por
REM build-bundle.bat con el dev server abierto) deja node_modules a medias.
if not exist "%FRONTEND%\node_modules\.bin\next.cmd" set "FORCE_INSTALL=1"
if "%FORCE_INSTALL%"=="1" (
    echo [frontend] Instalando dependencias npm...
    pushd "%FRONTEND%"
    call npm install || (popd & goto :fail)
    popd
)

REM --- Puertos libres ---
netstat -ano | findstr /r /c:":%API_PORT% .*LISTENING" >nul && echo AVISO: el puerto %API_PORT% ya esta en uso ^(backend ya levantado?^).
netstat -ano | findstr /r /c:":%WEB_PORT% .*LISTENING" >nul && echo AVISO: el puerto %WEB_PORT% ya esta en uso ^(frontend ya levantado?^).

REM --- Arranque ---
echo.
echo Levantando backend en http://127.0.0.1:%API_PORT% ...
start "PlannerOT API" /d "%BACKEND%" cmd /k ""%VENV_PY%" -m uvicorn app.main:app --reload --host 127.0.0.1 --port %API_PORT%"

echo Levantando frontend en http://localhost:%WEB_PORT% ...
start "PlannerOT Web" /d "%FRONTEND%" cmd /k "npm run dev -- --port %WEB_PORT%"

echo.
echo Esperando a que el frontend responda para abrir el navegador...
powershell -NoProfile -Command "$u='http://localhost:%WEB_PORT%/login'; for($i=0;$i -lt 60;$i++){ try { Invoke-WebRequest $u -UseBasicParsing -TimeoutSec 2 | Out-Null; Start-Process $u; exit 0 } catch { Start-Sleep 2 } }; Write-Host 'El frontend tarda en responder; abrilo manualmente:' $u"

echo.
echo ============================================================
echo  Listo. Para detener: cerrar las ventanas "PlannerOT API" y "PlannerOT Web".
echo ============================================================
endlocal
exit /b 0

:fail
echo.
echo Fallo la preparacion del entorno de desarrollo.
endlocal
exit /b 1
