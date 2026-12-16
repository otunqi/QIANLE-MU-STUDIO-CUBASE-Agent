#!/usr/bin/env python3
"""cx - AI 混音高层控制脚本（桥接 bridge + MixAgent 组合拳）

补 cubase-ai-bridge 命令表之外的高层动作。所有写操作通过 call_bridge.py 落地，
MixAgent 用于验证与决策记录。路径按本机默认安装布局；换电脑时用环境变量
CX_BRIDGE / CX_CALLER / CX_MIXAGENT / CX_WORKDIR 覆盖。

用法:
  python cx.py startup                        开工清单：握手+读工程+MixAgent认轨+存档+记日志
  python cx.py event-volume <轨名> <+/-dB>    事件音量增减（信息栏"音量"，每步1dB）
  python cx.py log <文字>                     追加一条决策日志（自动带时间戳）
  python cx.py scan-plugins                   扫描本机 VST 插件并生成 插件库.md
  python cx.py mix-status                     MixAgent 实例总览
  python cx.py ab <label> snapshot|diff       A/B 参照（开关插件对比）
  python cx.py balance                        两轨交叉掩蔽分析
  python cx.py eq-batch <轨> <插件> <方案>    批量写插件参数（方案=JSON 文件或内联 JSON 数组）
  python cx.py close-windows [关键字...]      关闭插件编辑器窗口（不传关键字=默认匹配 Ins./Pro-Q/MixAgent）
  python cx.py plugins <轨>                   列该轨插入槽与模块
  python cx.py raw <tool> '<json>'            直接调桥工具
"""
from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path

BRIDGE = Path(os.environ.get(
    "CX_BRIDGE",
    r"C:\Users\Administrator\Doubao\cubase-ai\cubase-ai-bridge\.venv\Scripts\python.exe"))
CALLER = Path(os.environ.get(
    "CX_CALLER",
    r"C:\Users\Administrator\Doubao\cubase-ai\tools\call_bridge.py"))
MIXAGENT = Path(os.environ.get(
    "CX_MIXAGENT",
    r"C:\Users\Administrator\Desktop\Agent\MixAgent\daemon\mixagent.cmd"))
WORKDIR = Path(os.environ.get(
    "CX_WORKDIR",
    r"C:\Users\Administrator\Desktop\Agent\CUBASE-Agent"))

# 桥只在 CUBASE_AI_PROJECTS（默认 文档\Cubase Projects）下找 .cpr；本机工程在桌面
os.environ.setdefault("CUBASE_AI_PROJECTS", r"C:\Users\Administrator\Desktop")

SELECT_BEFORE_CURSOR = "Process Project Logical Editor/Select All Data on Selected Tracks before Cursor"
DEC_EVENT_VOLUME = "Audio/Decrement Event Volume"
INC_EVENT_VOLUME = "Audio/Increment Event Volume"

# 插件分类关键词（小写匹配文件名）
PLUGIN_CATS = [
    ("EQ", ["eq", "pro-q", "frequency", "motone", "meq", "need 73", "need 81",
            "need 84", "1073", "31102", "533", "pultec", "eqp", "meq-5", "hlf",
            "massive passive", "verve", "equal"]),
    ("压缩/动态", ["comp", "1176", "la-2", "la2", "la3", "distressor", "fairchild",
                  "160", "dbx", "dyna", "fet", "opto", "bus compressor", "api",
                  "2500", "sta-level", "modcomp", "vca", "opto-3a"]),
    ("饱和/染色", ["sat", "tape", "ampex", "studer", "oxide", "tube", "dist",
                  "saturator", "tubetizer", "galaxy", "reel", "a-type", "decapitator"]),
    ("混响/空间", ["verb", "reverb", "plate", "chamber", "room", "hall", "space",
                  "224", "140", "capitol", "sound city", "clearmountain", "micro shift"]),
    ("齿音/人声清理", ["deess", "ess", "sibilance", "vocalign", "deplosive", "breath"]),
    ("限制器/削波", ["limit", "clipper", "brickwall", "soft limit", "stealth"]),
    ("通道条/话放", ["channel strip", "channel", "73 console", "81 console",
                    "vt-737", "6176", "ecs", "helios", "neve", "ssl e", "ssl g"]),
    ("分析/监测", ["span", "meter", "mixagent", "probe", "analy", "correlation"]),
]


def bridge(tool: str, args: dict | None = None, timeout: float = 90.0) -> dict:
    payload = json.dumps(args or {}, ensure_ascii=False)
    try:
        p = subprocess.run(
            [str(BRIDGE), str(CALLER), tool, payload],
            capture_output=True, text=True, timeout=timeout, encoding="utf-8",
            errors="replace")
    except subprocess.TimeoutExpired:
        return {"ok": False, "verified": False,
                "error": f"{tool} 超时（{timeout:.0f}s）——Cubase 可能正忙或有弹窗待处理"}
    out = p.stdout.strip()
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return {"ok": False, "error": out or p.stderr, "raw": True}


def mixagent(*argv: str) -> str:
    p = subprocess.run([str(MIXAGENT), *argv], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=60)
    return (p.stdout + p.stderr).strip()


# --------------------------------------------------------------- 决策日志 --
def log_path() -> Path:
    d = WORKDIR / "混音日志"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"混音日志-{dt.date.today():%Y%m%d}.md"


def log(text: str, title: str | None = None) -> None:
    p = log_path()
    if not p.exists():
        p.write_text(f"# 混音决策日志 {dt.date.today():%Y-%m-%d}\n\n", encoding="utf-8")
    stamp = dt.datetime.now().strftime("%H:%M:%S")
    with p.open("a", encoding="utf-8") as f:
        if title:
            f.write(f"\n## {title}（{stamp}）\n\n")
        f.write(f"- **{stamp}** {text}\n")
    print(f"OK  已记录 -> {p.name}")


# --------------------------------------------------------------- 开工清单 --
def cmd_startup() -> None:
    print("== 1. 桥握手 ==")
    r = bridge("cubase_bridge_status")
    obs = r.get("observed", {})
    print(f"  connected={obs.get('connected')}  工程={obs.get('named_tracks')} 轨  选中={obs.get('selected_track')}")
    if not obs.get("connected"):
        sys.exit("ERR 桥不在线，先检查 loopMIDI / Cubase")
    print("== 2. 读工程 ==")
    r = bridge("cubase_read_arrangement", timeout=180)
    o = r.get("observed", {})
    print(f"  工程《{o.get('project')}》 {o.get('tempo_bpm')} BPM {o.get('time_signature')}，结束于 {o.get('end')}")
    for t in o.get("tracks", []):
        clips = t.get("clips", [])
        rng = f"{clips[0]['start']} -> {clips[-1]['end']}" if clips else "空"
        print(f"  [{t['type']:9s}] {t['name']}  {rng}")
    print("== 3. MixAgent ==")
    print(mixagent("status"))
    print("== 4. 存开工存档 ==")
    name = f"开工存档-{dt.datetime.now():%Y%m%d-%H%M%S}"
    r = bridge("cubase_checkpoint", {"action": "save", "name": name}, timeout=120)
    if r.get("ok"):
        print(f"  OK  {name}")
    else:
        print(f"  WARN 存档未完成: {r.get('error', '')}（工程路径未登记时可先 cubase_open_project 开一次）")
    log(f"开工：工程《{o.get('project')}》{o.get('tempo_bpm')} BPM；存档 {name}", "开工")


# ----------------------------------------------------------- 事件音量 -----
def cmd_event_volume(track: str, db: float, step: float = 1.0) -> None:
    """把某轨事件的音量（信息栏"音量"）整体调整 db dB（非破坏性）。"""
    log(f"event-volume 『{track}』 {db:+g} dB 开始执行")
    r = bridge("cubase_set_transport", {"position": "120. 1. 1. 0"})
    if not (r.get("ok") or r.get("verified")):
        print(f"WARN 光标定位可能失败: {r.get('error', r)}")
    r = bridge("cubase_set_channel", {"channel": track, "select": True})
    if not (r.get("ok") or r.get("verified")):
        sys.exit(f"ERR 选中轨失败: {json.dumps(r, ensure_ascii=False)}")
    r = bridge("cubase_run_command", {"command": SELECT_BEFORE_CURSOR})
    if not r.get("ok"):
        sys.exit(f"ERR 全选事件失败: {json.dumps(r, ensure_ascii=False)}")
    cmd = DEC_EVENT_VOLUME if db > 0 else INC_EVENT_VOLUME
    n = int(round(abs(db) / step))
    for i in range(n):
        r = bridge("cubase_run_command", {"command": cmd})
        if not r.get("ok"):
            sys.exit(f"ERR 第 {i + 1}/{n} 步失败: {json.dumps(r, ensure_ascii=False)}")
    sign = "-" if db > 0 else "+"
    print(f"OK  已对『{track}』事件音量施加 {sign}{abs(db):g} dB（{n} 步 × {step:g} dB）")
    log(f"event-volume 『{track}』 完成 {sign}{abs(db):g} dB；待信息栏/MixAgent 验证")


# --------------------------------------------------------------- 插件库 ---
def scan_plugins() -> list[Path]:
    roots = [
        Path(r"C:\Program Files\Common Files\VST3"),
        Path(r"C:\Program Files\VSTPlugins"),
        Path(r"C:\Program Files\Steinberg\VSTPlugins"),
        Path(r"C:\Program Files\Common Files\VST2"),
        Path(r"C:\Program Files\Cakewalk\VstPlugins"),
    ]
    files: list[Path] = []
    for root in roots:
        if root.is_dir():
            files += list(root.glob("*.vst3")) + list(root.glob("*.dll"))
    return sorted(set(files))


def categorize(name: str) -> str:
    low = name.casefold()
    for cat, keys in PLUGIN_CATS:
        if any(k in low for k in keys):
            return cat
    return "其他/待归类"


def cmd_scan_plugins() -> None:
    files = scan_plugins()
    cats: dict[str, list[str]] = {}
    for f in files:
        cats.setdefault(categorize(f.stem), []).append(f.stem)
    out = WORKDIR / "插件库.md"
    lines = [f"# 本机插件库（{dt.datetime.now():%Y-%m-%d %H:%M} 扫描，共 {len(files)} 个）\n",
             "> 供混音选型查表用；扫描命令：python cx.py scan-plugins\n"]
    for cat in sorted(cats):
        lines.append(f"\n## {cat}（{len(cats[cat])}）\n")
        lines += [f"- {n}" for n in sorted(cats[cat])]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"OK  {len(files)} 个插件已归类写入 {out}")
    log(f"插件库扫描：{len(files)} 个插件 -> 插件库.md")


# ------------------------------------------------------- 批量写参（无 GUI） --
def cmd_eq_batch(channel: str, insert: str, plan: str) -> None:
    """一次进程内串行写多个插件参数，全程不打开编辑器窗口。"""
    text = plan
    if not plan.lstrip().startswith("["):
        text = Path(plan).read_text(encoding="utf-8")
    steps = json.loads(text)
    ok = fail = 0
    for s in steps:
        args: dict = {"channel": channel, "insert": insert, "param": s["param"]}
        if "value" in s:
            args["value"] = s["value"]
        if "display" in s:
            args["display"] = s["display"]
        r = bridge("cubase_set_plugin_param", args, timeout=60)
        after = (r.get("observed") or {}).get("after")
        if r.get("ok"):
            print(f"OK   {s['param']:<22} -> {after}")
            ok += 1
        else:
            print(f"FAIL {s['param']:<22} : {r.get('error') or r.get('observed')}")
            fail += 1
    print(f"\n=== 完成：成功 {ok} / 失败 {fail} ===")
    log(f"批量写参 {channel} / {insert}：{ok} 成功 {fail} 失败（{len(steps)} 项）")


# ------------------------------------------------- 关闭插件编辑器窗口（Win） --
def cmd_close_windows(keys: list[str]) -> None:
    """对标题含关键字的插件编辑器窗口发 WM_CLOSE，避免挡住屏幕。"""
    if not keys:
        keys = [" - Pro-Q", " - MixAgent", ": Ins.", " - Pro-C", " - Pro-L"]
    if sys.platform != "win32":
        print("仅 Windows 可用。")
        return
    import ctypes
    from ctypes import wintypes

    u32 = ctypes.windll.user32
    found: list[tuple[int, str]] = []
    EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def _cb(hwnd, _):
        n = u32.GetWindowTextLengthW(hwnd)
        if n:
            buf = ctypes.create_unicode_buffer(n + 2)
            u32.GetWindowTextW(hwnd, buf, n + 2)
            title = buf.value
            if any(k.lower() in title.lower() for k in keys):
                found.append((int(hwnd), title))
        return True

    u32.EnumWindows(EnumProc(_cb), 0)
    if not found:
        print("没有匹配的插件窗口。")
        return
    WM_CLOSE = 0x0010
    for hwnd, title in found:
        u32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
        print(f"已请求关闭：{title}")
    import time
    time.sleep(0.8)
    left = []
    for hwnd, title in found:
        if u32.IsWindow(hwnd):
            left.append(title)
    print("✅ 插件窗口已全部关闭，屏幕不再被挡。" if not left
          else f"⚠ 仍有 {len(left)} 个窗口：{' | '.join(left)}")


# ------------------------------------------------------------ 插件链速查 --
def cmd_plugins(channel: str, slots: int = 8) -> None:
    """逐个槽位探测真实插件（strip_modules 只认 Cubase 自带模块，第三方 VST 恒为 null）。"""
    r = bridge("cubase_get_channel_strip", {"channel": channel})
    o = r.get("observed") or {}
    if not r.get("ok"):
        print(f"ERR {r.get('error')}")
        return
    print(f"通道：{o.get('channel', {}).get('name')}  输出：{o.get('output')}")
    builtin = {m["slot"]: m["module"] for m in o.get("strip_modules", []) if m.get("module")}
    print(f"自带通道模块：{builtin or '无'}")
    print("插入槽实测：")
    for slot in range(1, slots + 1):
        p = bridge("cubase_get_plugin_params",
                   {"channel": channel, "insert": slot, "limit": 1}, timeout=45)
        ob = p.get("observed") or {}
        if p.get("ok") and ob.get("plugin"):
            pl = ob["plugin"]
            print(f"  槽 {slot}: {pl.get('vendor')} / {pl.get('name')}"
                  f"  （{ob.get('total_parameters')} 个参数）")
    print("（提示：不带 limit 会拉全部参数，Pro-Q 类插件上千条，务必用 query 或 limit 过滤）")


# ------------------------------------------------------------------ 主入口 -
def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    op = sys.argv[1]
    if op == "startup":
        cmd_startup()
    elif op == "event-volume":
        track, db = sys.argv[2], float(sys.argv[3])
        step = float(sys.argv[sys.argv.index("--step") + 1]) if "--step" in sys.argv else 1.0
        cmd_event_volume(track, db, step)
    elif op == "log":
        log(" ".join(sys.argv[2:]))
    elif op == "scan-plugins":
        cmd_scan_plugins()
    elif op == "mix-status":
        print(mixagent("status"))
    elif op == "ab":
        print(mixagent("ab", sys.argv[2], sys.argv[3]))
    elif op == "balance":
        print(mixagent("balance"))
    elif op == "eq-batch":
        if len(sys.argv) < 5:
            sys.exit("用法: cx.py eq-batch <轨名> <插件名> <plan.json|内联JSON数组>")
        cmd_eq_batch(sys.argv[2], sys.argv[3], sys.argv[4])
    elif op == "close-windows":
        cmd_close_windows(sys.argv[2:])
    elif op == "plugins":
        cmd_plugins(sys.argv[2])
    elif op == "raw":
        print(json.dumps(bridge(sys.argv[2], json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}),
                         ensure_ascii=False, indent=2))
    else:
        print(f"未知操作: {op}")
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
