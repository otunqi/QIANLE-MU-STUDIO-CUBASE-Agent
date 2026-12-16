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

$names = @('导出主轨道', '导出主声道', 'Export Master Track', '主轨道')
foreach ($n in $names) {
  $h = [K]::FindWindow($null, $n)
  if ($h -ne [IntPtr]::Zero) {
    [void][K]::SetForegroundWindow($h)
    Start-Sleep -Milliseconds 200
    [void][K]::PostMessage($h, 0x0100, [IntPtr]0x1B, [IntPtr]::Zero)
    [void][K]::PostMessage($h, 0x0101, [IntPtr]0x1B, [IntPtr]::Zero)
    Start-Sleep -Milliseconds 250
    [void][K]::PostMessage($h, 0x0010, [IntPtr]::Zero, [IntPtr]::Zero)
    Write-Output ("CLOSED: " + $n)
  }
}
Write-Output 'DONE'