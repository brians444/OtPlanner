@echo off
setlocal

REM ============================================================
REM  PlannerOT - Detener (servicios o ventanas de start.bat)
REM ============================================================

call "%~dp0_env.bat"

sc query "%SVC_API%" >nul 2>&1 && (
    echo Deteniendo servicios...
    net stop "%SVC_WEB%" 2>nul
    net stop "%SVC_API%" 2>nul
    goto :done
)

taskkill /t /f /fi "WINDOWTITLE eq PlannerOT API*" >nul 2>&1
taskkill /t /f /fi "WINDOWTITLE eq PlannerOT Web*" >nul 2>&1
echo Procesos detenidos.

:done
endlocal
exit /b 0
