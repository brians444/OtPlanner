@echo off
setlocal enabledelayedexpansion

REM ============================================================
REM  PlannerOT - Constructor del bundle de instalacion offline
REM
REM  Ejecutar en una maquina de DESARROLLO CON internet.
REM  Genera build\PlannerOT-<version>.zip, autocontenido:
REM    - Python embebido con todas las dependencias ya instaladas
REM    - Node.js portable + frontend Next.js compilado (standalone)
REM    - NSSM para registrar los servicios de Windows
REM  En el servidor (sin internet) solo hay que descomprimir y
REM  ejecutar scripts\install.bat como Administrador.
REM
REM  Cerrar "npm run dev" antes de ejecutar (npm ci reinstala node_modules).
REM ============================================================

set "PYTHON_VERSION=3.13.7"
set "PYTHON_URL=https://www.python.org/ftp/python/%PYTHON_VERSION%/python-%PYTHON_VERSION%-embed-amd64.zip"
set "NODE_VERSION=24.22.0"
set "NODE_BASE=https://nodejs.org/dist/v%NODE_VERSION%"
set "NODE_FILE=node-v%NODE_VERSION%-win-x64.zip"
set "NSSM_VERSION=2.24"
set "NSSM_URL=https://nssm.cc/release/nssm-%NSSM_VERSION%.zip"
set "GET_PIP_URL=https://bootstrap.pypa.io/get-pip.py"

set "ROOT=%~dp0.."
for %%I in ("%ROOT%") do set "ROOT=%%~fI"
set "BUILD_DIR=%ROOT%\build"
set "BUNDLE_DIR=%BUILD_DIR%\PlannerOT"
set "RUNTIME_DIR=%BUNDLE_DIR%\runtime"
set "DOWNLOADS=%BUILD_DIR%\downloads"
set "PY=%RUNTIME_DIR%\python\python.exe"
set "CURL=%SystemRoot%\System32\curl.exe"
set "TAR=%SystemRoot%\System32\tar.exe"

REM Version del bundle: fecha + commit corto (si hay git)
for /f %%d in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd-HHmm"') do set "STAMP=%%d"
set "COMMIT=nogit"
for /f %%c in ('git -C "%ROOT%" rev-parse --short HEAD 2^>nul') do set "COMMIT=%%c"
REM Con cambios sin commitear el bundle no corresponde a ese commit: se marca en el nombre.
set "DIRTY="
git -C "%ROOT%" status --porcelain 2>nul | findstr . >nul && set "DIRTY=1"
if defined DIRTY set "COMMIT=%COMMIT%-dirty"
set "BUNDLE_NAME=PlannerOT-%STAMP%-%COMMIT%"

echo ============================================================
echo  PlannerOT - Bundle Builder  (%BUNDLE_NAME%)
echo ============================================================

REM --- Prerrequisitos ---
where npm >nul 2>&1 || (echo ERROR: npm no encontrado. Instalar Node.js en esta maquina. & goto :fail)
where powershell >nul 2>&1 || (echo ERROR: powershell no encontrado. & goto :fail)
if not exist "%CURL%" (echo ERROR: curl.exe no encontrado ^(Windows 10 1803+^). & goto :fail)
if defined DIRTY (
    echo AVISO: hay cambios sin commitear. El bundle incluye el arbol de trabajo actual
    echo        y se marca como "-dirty". Para un release, commitear y volver a generarlo.
)

REM --- Limpiar build anterior (conserva descargas en cache) ---
if exist "%BUNDLE_DIR%" rmdir /s /q "%BUNDLE_DIR%"
for %%d in ("%RUNTIME_DIR%\python" "%RUNTIME_DIR%\nodejs" "%RUNTIME_DIR%\nssm" "%BUNDLE_DIR%\app\backend" "%BUNDLE_DIR%\app\frontend" "%BUNDLE_DIR%\scripts" "%BUNDLE_DIR%\docs" "%DOWNLOADS%") do (
    if not exist "%%~d" mkdir "%%~d"
)

REM ============================================================
REM  1. Python embebido
REM ============================================================
echo.
echo [1/7] Python %PYTHON_VERSION% embebido...
call :download "%PYTHON_URL%" "%DOWNLOADS%\python-%PYTHON_VERSION%-embed.zip" || goto :fail
powershell -NoProfile -Command "Expand-Archive -LiteralPath '%DOWNLOADS%\python-%PYTHON_VERSION%-embed.zip' -DestinationPath '%RUNTIME_DIR%\python' -Force" || goto :fail

REM Habilitar site-packages en pythonXY._pth
for %%f in ("%RUNTIME_DIR%\python\python*._pth") do (
    > "%%f" echo %%~nf.zip
    >> "%%f" echo .
    >> "%%f" echo Lib\site-packages
    >> "%%f" echo import site
)

REM ============================================================
REM  2. pip + dependencias del backend (instaladas en el runtime)
REM ============================================================
echo.
echo [2/7] Instalando dependencias Python en el runtime embebido...
call :download "%GET_PIP_URL%" "%DOWNLOADS%\get-pip.py" || goto :fail
"%PY%" "%DOWNLOADS%\get-pip.py" --no-warn-script-location -q || goto :fail

REM Solo dependencias de ejecucion: pytest/httpx son de tests
findstr /v /i /r /c:"^pytest" /c:"^httpx" "%ROOT%\backend\requirements.txt" > "%BUILD_DIR%\requirements-runtime.txt"
"%PY%" -m pip install -r "%BUILD_DIR%\requirements-runtime.txt" --only-binary=:all: --no-warn-script-location -q || goto :fail
"%PY%" -c "import fastapi, uvicorn, sqlalchemy, bcrypt, jwt, openpyxl, slowapi, yaml; print('  dependencias OK')" || goto :fail

REM ============================================================
REM  3. Node.js portable (con verificacion SHA256 oficial)
REM ============================================================
echo.
echo [3/7] Node.js %NODE_VERSION% portable...
call :download "%NODE_BASE%/%NODE_FILE%" "%DOWNLOADS%\%NODE_FILE%" || goto :fail
call :download "%NODE_BASE%/SHASUMS256.txt" "%DOWNLOADS%\node-SHASUMS256.txt" || goto :fail
powershell -NoProfile -Command "$exp=(Select-String -LiteralPath '%DOWNLOADS%\node-SHASUMS256.txt' -Pattern ' %NODE_FILE%$').Line.Split(' ')[0]; $got=(Get-FileHash -Algorithm SHA256 -LiteralPath '%DOWNLOADS%\%NODE_FILE%').Hash; if($exp -and $exp -ieq $got){'  SHA256 OK'; exit 0} else {Write-Host '  SHA256 NO COINCIDE' $exp $got; exit 1}" || goto :fail
if exist "%DOWNLOADS%\nodejs-temp" rmdir /s /q "%DOWNLOADS%\nodejs-temp"
powershell -NoProfile -Command "Expand-Archive -LiteralPath '%DOWNLOADS%\%NODE_FILE%' -DestinationPath '%DOWNLOADS%\nodejs-temp' -Force" || goto :fail
REM Solo node.exe: el servidor standalone no necesita npm
for /d %%d in ("%DOWNLOADS%\nodejs-temp\node-*") do (
    copy /y "%%d\node.exe" "%RUNTIME_DIR%\nodejs\node.exe" >nul
    copy /y "%%d\LICENSE" "%RUNTIME_DIR%\nodejs\LICENSE" >nul
)
if not exist "%RUNTIME_DIR%\nodejs\node.exe" (echo ERROR: no se pudo extraer node.exe & goto :fail)

REM ============================================================
REM  4. NSSM (servicios de Windows)
REM ============================================================
echo.
echo [4/7] NSSM %NSSM_VERSION%...
call :download "%NSSM_URL%" "%DOWNLOADS%\nssm-%NSSM_VERSION%.zip" || goto :fail
if exist "%DOWNLOADS%\nssm-temp" rmdir /s /q "%DOWNLOADS%\nssm-temp"
powershell -NoProfile -Command "Expand-Archive -LiteralPath '%DOWNLOADS%\nssm-%NSSM_VERSION%.zip' -DestinationPath '%DOWNLOADS%\nssm-temp' -Force" || goto :fail
copy /y "%DOWNLOADS%\nssm-temp\nssm-%NSSM_VERSION%\win64\nssm.exe" "%RUNTIME_DIR%\nssm\nssm.exe" >nul || goto :fail

REM ============================================================
REM  5. Frontend (Next.js standalone)
REM ============================================================
echo.
echo [5/7] Compilando frontend (Next.js standalone)...
REM npm ci borra node_modules: si "npm run dev" esta abierto, Windows bloquea
REM next-swc*.node, npm ci falla con EPERM y deja node_modules a medias.
set "DEV_RUNNING=0"
for /f %%P in ('powershell -NoProfile -Command "@(Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'node.exe' -and $_.CommandLine -like '*%ROOT%\frontend*' }).Count"') do set "DEV_RUNNING=%%P"
if not "%DEV_RUNNING%"=="0" (
    echo ERROR: hay %DEV_RUNNING% proceso^(s^) de Node usando el frontend ^(npm run dev / dev.bat^).
    echo        Cerrar la ventana "PlannerOT Web" y volver a ejecutar este script.
    goto :fail
)
pushd "%ROOT%\frontend"
call npm ci || (popd & echo ERROR: npm ci fallo. Si es EPERM: cerrar "npm run dev", reintentar y luego "scripts\dev.bat --install". & goto :fail)
set "NEXT_OUTPUT=standalone"
set "NEXT_TELEMETRY_DISABLED=1"
call npm run build || (popd & echo ERROR: npm run build fallo & goto :fail)
set "NEXT_OUTPUT="
popd
if not exist "%ROOT%\frontend\.next\standalone\server.js" (echo ERROR: no se genero .next\standalone\server.js & goto :fail)

robocopy "%ROOT%\frontend\.next\standalone" "%BUNDLE_DIR%\app\frontend" /E /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 goto :fail
robocopy "%ROOT%\frontend\.next\static" "%BUNDLE_DIR%\app\frontend\.next\static" /E /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 goto :fail
robocopy "%ROOT%\frontend\public" "%BUNDLE_DIR%\app\frontend\public" /E /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 goto :fail

REM ============================================================
REM  6. Backend
REM ============================================================
echo.
echo [6/7] Copiando backend...
robocopy "%ROOT%\backend\app" "%BUNDLE_DIR%\app\backend\app" /E /XD __pycache__ /XF *.pyc /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 goto :fail
for %%f in (manage.py requirements.txt config.yaml.example) do (
    copy /y "%ROOT%\backend\%%f" "%BUNDLE_DIR%\app\backend\%%f" >nul || goto :fail
)

REM ============================================================
REM  7. Scripts, docs, version y ZIP
REM ============================================================
echo.
echo [7/7] Scripts, documentacion y ZIP...
copy /y "%ROOT%\scripts\offline\*.bat" "%BUNDLE_DIR%\scripts\" >nul || goto :fail
copy /y "%ROOT%\docs\INSTALACION_OFFLINE.md" "%BUNDLE_DIR%\docs\" >nul || goto :fail
copy /y "%ROOT%\docs\MULTIORGANIZACION.md" "%BUNDLE_DIR%\docs\" >nul || goto :fail
copy /y "%ROOT%\README.md" "%BUNDLE_DIR%\docs\" >nul

> "%BUNDLE_DIR%\VERSION.txt" (
    echo PlannerOT %BUNDLE_NAME%
    echo Commit:  %COMMIT%
    if defined DIRTY echo          ^(con cambios sin commitear: no reproducible desde git^)
    echo Python:  %PYTHON_VERSION% embebido
    echo Node.js: %NODE_VERSION%
    echo NSSM:    %NSSM_VERSION%
)
REM Hashes de lo empaquetado, para auditar el bundle
powershell -NoProfile -Command "Get-FileHash -Algorithm SHA256 '%DOWNLOADS%\python-%PYTHON_VERSION%-embed.zip','%DOWNLOADS%\%NODE_FILE%','%DOWNLOADS%\nssm-%NSSM_VERSION%.zip','%RUNTIME_DIR%\nssm\nssm.exe' | ForEach-Object { '{0}  {1}' -f $_.Hash, (Split-Path $_.Path -Leaf) }" >> "%BUNDLE_DIR%\VERSION.txt"
"%PY%" -m pip freeze >> "%BUNDLE_DIR%\VERSION.txt"

set "ZIP=%BUILD_DIR%\%BUNDLE_NAME%.zip"
if exist "%ZIP%" del /q "%ZIP%"
"%TAR%" -a -c -f "%ZIP%" -C "%BUILD_DIR%" PlannerOT
if errorlevel 1 (
    echo tar fallo, reintentando con Compress-Archive...
    powershell -NoProfile -Command "Compress-Archive -Path '%BUNDLE_DIR%' -DestinationPath '%ZIP%' -Force" || goto :fail
)

echo.
echo ============================================================
echo  BUNDLE GENERADO
echo ============================================================
echo  Archivo: %ZIP%
for %%A in ("%ZIP%") do echo  Tamano:  %%~zA bytes
echo.
echo  Siguientes pasos en el servidor:
echo    1. Copiar el ZIP y descomprimirlo
echo    2. Ejecutar PlannerOT\scripts\install.bat como Administrador
echo ============================================================
endlocal
exit /b 0

REM ------------------------------------------------------------
REM  :download URL DESTINO  (usa cache si el archivo ya existe)
REM ------------------------------------------------------------
:download
if exist "%~2" (
    echo   cache: %~nx2
    exit /b 0
)
echo   descargando %~1
"%CURL%" -fsSL --retry 3 -o "%~2.part" "%~1"
if errorlevel 1 (
    echo ERROR: fallo la descarga de %~1
    if exist "%~2.part" del /q "%~2.part"
    exit /b 1
)
move /y "%~2.part" "%~2" >nul
exit /b 0

:fail
echo.
echo ============================================================
echo  ERROR: la construccion del bundle fallo.
echo ============================================================
endlocal
exit /b 1
