import win32gui, win32process
import subprocess, re

out = subprocess.run(
    ["tasklist", "/FI", "IMAGENAME eq Cubase15.exe", "/FO", "CSV"],
    capture_output=True, text=True).stdout
pids = set(int(m.group(1)) for m in re.finditer(r'"Cubase15\.exe","(\d+)"', out))
print("Cubase15 PIDs:", pids)

rows = []
def cb(h, _):
    if not win32gui.IsWindowVisible(h):
        return
    _, pid = win32process.GetWindowThreadProcessId(h)
    if pid in pids:
        t = win32gui.GetWindowText(h)
        c = win32gui.GetClassName(h)
        rows.append((h, t, c))
win32gui.EnumWindows(cb, None)
for h, t, c in rows:
    print(f"  hwnd={h:<10} class={c:<22} title={t!r}")
