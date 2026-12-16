@echo off
rem MixAgent daemon CLI launcher (pure ASCII, no Chinese in this file)
setlocal
set "ROOT=%~dp0"
set "PY=C:\Users\Administrator\Doubao\cubase-ai\cubase-ai-bridge\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" "%ROOT%mixagent.py" %*
