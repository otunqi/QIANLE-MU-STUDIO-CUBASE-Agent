@echo off
rem 直接调用 cubase-ai-bridge 的工具（绕过 MCP 客户端）
rem 用法: cb.cmd cubase_bridge_status
rem       cb.cmd cubase_read_arrangement {}
rem       cb.cmd --search mix
rem       cb.cmd --schema cubase_mixer
setlocal
set BRIDGE_PY=C:\Users\Administrator\Doubao\cubase-ai\cubase-ai-bridge\.venv\Scripts\python.exe
set CALLER=C:\Users\Administrator\Doubao\cubase-ai\tools\call_bridge.py
"%BRIDGE_PY%" "%CALLER%" %*
