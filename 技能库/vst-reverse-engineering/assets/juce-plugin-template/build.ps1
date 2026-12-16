# Build helper for this template.
# Usage:  .\build.ps1            (configure + build Release)
#         .\build.ps1 -Fresh     (wipe build dir first)
param([switch]$Fresh)

$ErrorActionPreference = 'Stop'
$cmake = 'C:\Users\Administrator\Tools\cmake-4.4.4-windows-x86_64\bin\cmake.exe'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

if ($Fresh -and (Test-Path build)) { Remove-Item -Recurse -Force build }

& $cmake -B build -G "Visual Studio 17 2022" -A x64
if ($LASTEXITCODE -ne 0) { throw "configure failed" }

& $cmake --build build --config Release
if ($LASTEXITCODE -ne 0) { throw "build failed" }

Get-ChildItem "$root\build\*_artefacts\Release" -Recurse -Include *.vst3,*.exe |
    Select-Object -ExpandProperty FullName
