. "$PSScriptRoot\guilib.ps1"
$ksig = @'
using System;
using System.Runtime.InteropServices;
public class K {
  [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, IntPtr dwExtraInfo);
}
'@
if (-not ('K' -as [type])) { Add-Type -TypeDefinition $ksig }

$n = 1
if ($args.Count -ge 1) { $n = [int]$args[0] }
$proc = Get-CubaseWin
if (-not $proc) { Write-Output 'NO_WINDOW'; exit 1 }
[void][G]::SetForegroundWindow($proc.MainWindowHandle)
Start-Sleep -Milliseconds 300
for ($k = 0; $k -lt $n; $k++) {
  [K]::keybd_event(0x11, 0, 0, [IntPtr]::Zero)
  Start-Sleep -Milliseconds 40
  [K]::keybd_event(0x5A, 0, 0, [IntPtr]::Zero)
  Start-Sleep -Milliseconds 60
  [K]::keybd_event(0x5A, 0, 2, [IntPtr]::Zero)
  Start-Sleep -Milliseconds 40
  [K]::keybd_event(0x11, 0, 2, [IntPtr]::Zero)
  Start-Sleep -Milliseconds 400
}
Write-Output "UNDO x$n"