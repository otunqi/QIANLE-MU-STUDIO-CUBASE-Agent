"""直连 cubase-ai-bridge：加载 108 个 cubase_* 工具并在本进程内调用。"""
from __future__ import annotations

import asyncio
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

DEFAULT_BRIDGE = Path(r"C:\Users\Administrator\Doubao\cubase-ai\cubase-ai-bridge")

CLI_HOME = Path(__file__).resolve().parent.parent
CONFIG_FILE = CLI_HOME / ".cubase_config.json"

_STATE: dict[str, Any] | None = None


def bridge_root() -> Path:
    env = os.environ.get("CUBASE_BRIDGE")
    if env:
        return Path(env)
    try:
        cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        if cfg.get("bridge"):
            return Path(cfg["bridge"])
    except (OSError, json.JSONDecodeError, TypeError):
        pass
    return DEFAULT_BRIDGE


def venv_python() -> Path:
    return bridge_root() / ".venv" / "Scripts" / "python.exe"


def load() -> dict[str, Any]:
    global _STATE
    if _STATE is not None:
        return _STATE
    root = bridge_root()
    pkg = root / "cubase_ai_bridge"
    if not pkg.is_dir():
        sys.exit(f"✗ 找不到 cubase-ai-bridge：{root}\n"
                 "  用环境变量 CUBASE_BRIDGE 指定，或运行 cubase config set bridge <路径>。")
    sys.path.insert(0, str(root))
    try:
        from cubase_ai_bridge.tools import BRIDGE_TOOL_NAMES, BRIDGE_TOOLS, handle_bridge_tool
    except Exception as e:  # noqa: BLE001
        sys.exit(f"✗ 加载 cubase-ai-bridge 失败：{e}\n"
                 "  它依赖自己的 .venv（mido/numpy/scipy）。请用 cubase.cmd 启动，别用系统 python 直跑 main.py。")
    by_name = {t.name: t for t in BRIDGE_TOOLS}
    _STATE = {"by_name": by_name, "names": sorted(BRIDGE_TOOL_NAMES), "handle": handle_bridge_tool}
    return _STATE


def names() -> list[str]:
    return load()["names"]


def schema(name: str):
    return load()["by_name"].get(name)


def zone(name: str) -> str:
    t = schema(name)
    if not t:
        return "unknown"
    m = re.search(r"zone\s*=\s*(\w+)", t.description or "", re.I)
    return m.group(1).lower() if m else "unknown"


def call(name: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
    st = load()
    if name not in st["by_name"]:
        sys.exit(f"✗ 没有这个工具：{name}\n"
                 f"  cubase tools 列出全部 {len(st['names'])} 个工具，cubase tools <关键词> 过滤。")
    try:
        out = asyncio.run(st["handle"](name, dict(args or {})))
    except KeyboardInterrupt:
        sys.exit("\n已中断")
    for item in out:
        text = getattr(item, "text", None)
        if text is not None:
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                return {"ok": True, "observed": {"text": text}}
    return {"ok": False, "error": "工具没有返回任何内容"}


def doctor() -> None:
    """环境自检：bridge、venv、loopMIDI 端口、Cubase 进程。"""
    from . import format as fmt

    rows: list[list[Any]] = []
    root = bridge_root()
    pkg = root / "cubase_ai_bridge"
    rows.append(["bridge 目录", str(root), "✓" if pkg.is_dir() else "✗ 不存在"])
    vpy = venv_python()
    rows.append(["bridge venv", str(vpy), "✓" if vpy.is_file() else "✗ 缺失（需要 .venv 装好 mido/numpy/scipy）"])

    ports_to = ports_from = None
    if vpy.is_file():
        try:
            code = ("import mido;"
                    "print('\\n'.join(mido.get_output_names()));"
                    "print('---');"
                    "print('\\n'.join(mido.get_input_names()))")
            out = subprocess.run([str(vpy), "-c", code], capture_output=True, text=True, timeout=60)
            outs, ins = out.stdout.split("---")
            ports_to = "AIBRIDGE_TO_CUBASE" in outs
            ports_from = "AIBRIDGE_FROM_CUBASE" in ins
        except Exception:  # noqa: BLE001
            ports_to = ports_from = None
    rows.append(["MIDI 出端口 AIBRIDGE_TO_CUBASE", "", "✓" if ports_to else ("?" if ports_to is None else "✗ 没找到")])
    rows.append(["MIDI 入端口 AIBRIDGE_FROM_CUBASE", "", "✓" if ports_from else ("?" if ports_from is None else "✗ 没找到")])

    cubase = None
    try:
        out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=60)
        procs = [l for l in out.stdout.splitlines() if "cubase" in l.lower()]
        cubase = bool(procs)
    except Exception:  # noqa: BLE001
        cubase = None
    rows.append(["Cubase 进程", "", "✓ 正在运行" if cubase else ("?" if cubase is None else "✗ 没在运行")])

    print(fmt.table(["检查项", "路径", "状态"], rows))
    print()
    print("接线顺序：loopMIDI 建 AIBRIDGE_TO_CUBASE / AIBRIDGE_FROM_CUBASE 两个端口 → "
          "Cubase 装 AIBridge 脚本（bridge README）→ 开 Cubase 启用脚本 → cubase status")
