@echo off
setlocal

REM ============================================================
REM  PlannerOT - Cambiar la contrasena de un usuario
REM  Uso: set-password.bat [usuario]     (por defecto: admin)
REM  Si el usuario no existe se crea como administrador.
REM  Sirve para recuperar el acceso si se pierde la clave del admin.
REM ============================================================

call "%~dp0_env.bat"
pushd "%BACKEND%"
"%PY%" "%MANAGE%" set-password %1
set "RC=%errorlevel%"
popd
endlocal & exit /b %RC%
