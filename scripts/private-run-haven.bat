@echo off
setlocal
cd /d "%~dp0"

set "HAVEN_NATIVE_CLIENT=%~dp0native\Haven.Desktop.exe"
set "HAVEN_SKIP_NATIVE_BUILD=1"
if not exist "%~dp0runtime\pythonw.exe" (
    echo HAVEN private runtime is incomplete: runtime\pythonw.exe is missing.
    exit /b 2
)
if not exist "%HAVEN_NATIVE_CLIENT%" (
    echo HAVEN private runtime is incomplete: native\Haven.Desktop.exe is missing.
    exit /b 2
)

start "" /B "%~dp0runtime\pythonw.exe" -m haven.desktop --native-path "%HAVEN_NATIVE_CLIENT%" %*
exit /b 0
