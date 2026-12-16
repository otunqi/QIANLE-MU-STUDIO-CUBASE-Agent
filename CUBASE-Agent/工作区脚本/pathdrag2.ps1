. "$PSScriptRoot\guilib.ps1"
$ksig = @'
using System;
using System.Runtime.InteropServices;
public class C {
  [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, IntPtr extra);
}
'@
if (-not ('C' -as [type])) { Add-Type -TypeDefinition $ksig }

# 用法: pathdrag2.ps1 path.json [outPng] [ctrl:1|0]
$pathFile = $args[0]
$out = if ($args.Count -gt 1) { $args[1] } else { '' }
$useCtrl = if ($args.Count -gt 2) { $args[2] } else { '1' }

$pts = Get-Content -Raw -LiteralPath $pathFile | ConvertFrom-Json
$r = Get-CubaseRect
if (-not $r) { Write-Output 'NO_CUBASE_WINDOW'; exit 1 }
$ox = $r.Left; $oy = $r.Top

if ($useCtrl -eq '1') {
  [C]::keybd_event(0x11, 0, 0, [IntPtr]::Zero)   # Ctrl down
  Start-Sleep -Milliseconds 120
}

$first = $pts[0]
[void][G]::SetCursorPos($ox + [int]$first.x, $oy + [int]$first.y)
Start-Sleep -Milliseconds 180
[void][G]::mouse_event(0x0002, 0, 0, 0, [IntPtr]::Zero)
Start-Sleep -Milliseconds 220

for ($i = 1; $i -lt $pts.Count; $i++) {
  $x0 = [double]$pts[$i-1].x; $y0 = [double]$pts[$i-1].y
  $x1 = [double]$pts[$i].x;   $y1 = [double]$pts[$i].y
  $dist = [math]::Sqrt(($x1-$x0)*($x1-$x0) + ($y1-$y0)*($y1-$y0))
  $n = [int][math]::Max(2, [math]::Ceiling($dist / 5.0))
  for ($k = 1; $k -le $n; $k++) {
    $cx = [int]($x0 + ($x1-$x0) * $k / $n)
    $cy = [int]($y0 + ($y1-$y0) * $k / $n)
    [void][G]::SetCursorPos($ox + $cx, $oy + $cy)
    Start-Sleep -Milliseconds 12
  }
}

Start-Sleep -Milliseconds 250
[void][G]::mouse_event(0x0004, 0, 0, 0, [IntPtr]::Zero)
Start-Sleep -Milliseconds 150
if ($useCtrl -eq '1') {
  [C]::keybd_event(0x11, 0, 2, [IntPtr]::Zero)   # Ctrl up
}
Start-Sleep -Milliseconds 250
Write-Output ('DONE ctrl=' + $useCtrl + ' pts=' + $pts.Count)