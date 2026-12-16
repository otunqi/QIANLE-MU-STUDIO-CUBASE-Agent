. "$PSScriptRoot\guilib.ps1"
$ksig = @'
using System;
using System.Runtime.InteropServices;
public class K3 {
  [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, IntPtr dwExtraInfo);
}
'@
if (-not ('K3' -as [type])) { Add-Type -TypeDefinition $ksig }
$p = Get-CubaseWin
if (-not $p) { Write-Output 'NO_WINDOW'; exit 1 }
[void][G]::SetForegroundWindow($p.MainWindowHandle)
Start-Sleep -Milliseconds 150
$vk = [byte][int]$args[0]
[K3]::keybd_event($vk, 0, 0, [IntPtr]::Zero)
Start-Sleep -Milliseconds 60
[K3]::keybd_event($vk, 0, 2, [IntPtr]::Zero)
Write-Output "VK $vk"