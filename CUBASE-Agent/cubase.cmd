@echo off
rem ============================================================
rem  cubase - full Cubase control CLI (talks to cubase-ai-bridge)
rem  Usage: cubase play / cubase mixer / cubase write Piano --chords "C G Am F"
rem         cubase skill search / cubase repl / cubase tools
rem ============================================================
setlocal
set "BRIDGE_PY=C:\Users\Administrator\Doubao\cubase-ai\cubase-ai-bridge\.venv\Scripts\python.exe"
if exist "%CUBASE_BRIDGE%" set "BRIDGE_PY=%CUBASE_BRIDGE%\.venv\Scripts\python.exe"
if not exist "%BRIDGE_PY%" (
  echo [cubase] bridge Python not found: %BRIDGE_PY%
  echo          Set CUBASE_BRIDGE to your cubase-ai-bridge folder and retry.
  exit /b 1
)
"%BRIDGE_PY%" "%~dp0cubase_cli\main.py" %*
exit /b %ERRORLEVEL%
