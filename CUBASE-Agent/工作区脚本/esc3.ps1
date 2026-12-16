Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$sig = @'
using System;
using System.Runtime.InteropServices;
public class K {
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr FindWindow(string cls, string title);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint msg, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
}
'@
if (-not ('K' -as [type])) { Add-Type -TypeDefinition $sig }

# title chars built from code points to keep this file ASCII-only
$title = -join @([char]0x5BFC, [char]0x51FA, [char]0x4E3B, [char]0x8F68, [char]0x9053)
$h = [K]::FindWindow('#32770', $title)
if ($h -eq [IntPtr]::Zero) { $h = [K]::FindWindow($null, $title) }
if ($h -eq [IntPtr]::Zero) {
  Write-Output 'NOT_FOUND'
  exit 0
}
[void][K]::SetForegroundWindow($h)
Start-Sleep -Milliseconds 250
[void][K]::PostMessage($h, 0x0100, [IntPtr]0x1B, [IntPtr]::Zero)
[void][K]::PostMessage($h, 0x0101, [IntPtr]0x1B, [IntPtr]::Zero)
Start-Sleep -Milliseconds 300
[void][K]::PostMessage($h, 0x0010, [IntPtr]::Zero, [IntPtr]::Zero)
Write-Output 'CLOSED'