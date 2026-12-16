param(
    [string[]]$TitleLike = @("- Pro-Q", "- MixAgent", ": Ins."),
    [switch]$List
)

$sig = @'
using System;
using System.Text;
using System.Collections.Generic;
using System.Runtime.InteropServices;

public class WinApi {
    public delegate bool EnumProc(IntPtr hWnd, IntPtr lParam);

    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr lParam);
    [DllImport("user32.dll")] public static extern int GetWindowText(IntPtr hWnd, StringBuilder text, int count);
    [DllImport("user32.dll")] public static extern int GetWindowTextLength(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint pid);
    [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr hWnd, uint msg, IntPtr wParam, IntPtr lParam);

    public static List<Tuple<IntPtr,string,uint>> Find(string[] keys) {
        var list = new List<Tuple<IntPtr,string,uint>>();
        EnumWindows(delegate(IntPtr h, IntPtr p) {
            int len = GetWindowTextLength(h);
            if (len <= 0) return true;
            var sb = new StringBuilder(len + 2);
            GetWindowText(h, sb, sb.Capacity);
            string t = sb.ToString();
            uint pid; GetWindowThreadProcessId(h, out pid);
            foreach (var k in keys) {
                if (!string.IsNullOrEmpty(k) && t.IndexOf(k, StringComparison.OrdinalIgnoreCase) >= 0) {
                    list.Add(Tuple.Create(h, t, pid));
                    break;
                }
            }
            return true;
        }, IntPtr.Zero);
        return list;
    }
}
'@

if (-not ("WinApi" -as [type])) { Add-Type -TypeDefinition $sig -Language CSharp }

$hits = [WinApi]::Find($TitleLike)

if ($hits.Count -eq 0) { "没有匹配的插件窗口。"; exit 0 }

$WM_CLOSE = 0x0010
foreach ($h in $hits) {
    $proc = (Get-Process -Id $h.Item3 -ErrorAction SilentlyContinue).ProcessName
    if ($List) {
        "HWND={0}  PID={1,-6} PROC={2,-10} TITLE={3}" -f $h.Item1, $h.Item3, $proc, $h.Item2
    } else {
        [void][WinApi]::PostMessage($h.Item1, $WM_CLOSE, [IntPtr]::Zero, [IntPtr]::Zero)
        "已请求关闭：{0}" -f $h.Item2
    }
}

if (-not $List) {
    Start-Sleep -Milliseconds 800
    $left = [WinApi]::Find($TitleLike)
    ""
    if ($left.Count -eq 0) { "✅ 插件窗口已全部关闭，屏幕不再被挡。" }
    else { "⚠ 仍有 {0} 个窗口：{1}" -f $left.Count, (($left | ForEach-Object { $_.Item2 }) -join ' | ') }
}