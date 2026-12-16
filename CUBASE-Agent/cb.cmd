@echo off
rem cb - short alias for cubase.cmd
setlocal
call "%~dp0cubase.cmd" %*
exit /b %ERRORLEVEL%
