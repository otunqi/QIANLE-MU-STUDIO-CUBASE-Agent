. "$PSScriptRoot\guilib.ps1"
$ksig = @'
using System;
using System.Runtime.InteropServices;
public class K2 {
  [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, IntPtr dwExtraInfo);
}
'@
if (-not ('K2' -as [type])) { Add-Type -TypeDefinition $ksig }

$map = @{ 'space' = 0x20; 'esc' = 0x1B; 'enter' = 0x0D; 'tab' = 0x09; 'f2' = 0x71; 'home' = 0x24; 'end' = 0x23; 'star' = 0x6A; '8' = 0x38; '1' = 0x31 }
$p = Get-CubaseWin
if (-not $p) { Write-Output 'NO_WINDOW'; exit 1 }
[void][G]::SetForegroundWindow($p.MainWindowHandle)
Start-Sleep -Milliseconds 200
$name = $args[0]
if (-not $map.ContainsKey($name)) { Write-Output "UNKNOWN_KEY $name"; exit 1 }
$vk = [byte]$map[$name]
[K2]::keybd_event($vk, 0, 0, [IntPtr]::Zero)
Start-Sleep -Milliseconds 60
[K2]::keybd_event($vk, 0, 2, [IntPtr]::Zero)
Write-Output "KEY $name"
