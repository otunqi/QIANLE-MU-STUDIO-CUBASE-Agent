Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$sig = @'
using System;
using System.Runtime.InteropServices;
public class G {
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left; public int Top; public int Right; public int Bottom; }
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, int dx, int dy, int d, IntPtr e);
}
'@
if (-not ('G' -as [type])) { Add-Type -TypeDefinition $sig }

function Get-CubaseWin {
  Get-Process | Where-Object { $_.MainWindowHandle -ne 0 -and $_.MainWindowTitle -like '*Cubase*' } | Select-Object -First 1
}

function Get-CubaseRect {
  $proc = Get-CubaseWin
  if (-not $proc) { return $null }
  $h = $proc.MainWindowHandle
  [void][G]::ShowWindow($h, 9)
  [void][G]::SetForegroundWindow($h)
  Start-Sleep -Milliseconds 250
  $r = New-Object G+RECT
  [void][G]::GetWindowRect($h, [ref]$r)
  return $r
}