@echo off
REM Rutas comunes del bundle instalado. Lo llaman los demas scripts con:
REM     call "%~dp0_env.bat"
for %%I in ("%~dp0..") do set "BASE=%%~fI"
set "PY=%BASE%\runtime\python\python.exe"
set "NODE=%BASE%\runtime\nodejs\node.exe"
set "NSSM=%BASE%\runtime\nssm\nssm.exe"
set "BACKEND=%BASE%\app\backend"
set "FRONTEND=%BASE%\app\frontend"
set "MANAGE=%BASE%\app\backend\manage.py"
set "LOGS=%BASE%\logs"
set "SETTINGS=%BASE%\settings.bat"
set "SVC_API=PlannerOT-API"
set "SVC_WEB=PlannerOT-Web"

REM Valores por defecto; settings.bat (generado por install.bat) los sobreescribe
set "PUBLIC_HOST=%COMPUTERNAME%"
set "API_PORT=8000"
set "WEB_PORT=3000"
if exist "%SETTINGS%" call "%SETTINGS%"
exit /b 0
