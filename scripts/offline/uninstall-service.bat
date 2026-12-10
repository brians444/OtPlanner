@echo off
setlocal

REM ============================================================
REM  PlannerOT - Quitar los servicios de Windows
REM  No borra datos: la base y config.yaml quedan en app\backend.
REM  Ejecutar como Administrador.
REM ============================================================

call "%~dp0_env.bat"
net session >nul 2>&1 || (echo ERROR: ejecutar como Administrador. & exit /b 1)

for %%s in ("%SVC_WEB%" "%SVC_API%") do call :remove_one %%s
echo Listo.
endlocal
exit /b 0

:remove_one
sc query "%~1" >nul 2>&1
if errorlevel 1 (
    echo %~1 no esta instalado.
    exit /b 0
)
echo Deteniendo y quitando %~1...
"%NSSM%" stop "%~1" >nul 2>&1
"%NSSM%" remove "%~1" confirm >nul
exit /b 0
