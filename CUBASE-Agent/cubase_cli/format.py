"""终端输出：颜色、表格、工具结果信封渲染。"""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

USE_COLOR = sys.stdout.isatty() and not (sys.platform == "win32" and "NO_COLOR" not in __import__("os").environ) \
    and not __import__("os").environ.get("NO_COLOR")

_COLORS = {"red": 31, "green": 32, "yellow": 33, "blue": 34, "magenta": 35, "cyan": 36, "gray": 90}


def paint(color: str, text: Any) -> str:
    if not USE_COLOR or color not in _COLORS:
        return str(text)
    return f"\033[{_COLORS[color]}m{text}\033[0m"


def bold(text: Any) -> str:
    return f"\033[1m{text}\033[0m" if USE_COLOR else str(text)


def dim(text: Any) -> str:
    return f"\033[2m{text}\033[0m" if USE_COLOR else str(text)


def disp_width(s: str) -> int:
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in str(s))


def _pad(s: str, width: int, right: bool) -> str:
    gap = width - disp_width(s)
    if gap <= 0:
        return s
    return " " * gap + s if right else s + " " * gap


def _is_num(v: str) -> bool:
    try:
        float(v.replace(",", "").strip())
        return True
    except ValueError:
        return False


def _short(v: Any, n: int = 90) -> str:
    s = str(v).replace("\n", " ")
    return s if len(s) <= n else s[: n - 1] + "…"


def table(headers: list[str], rows: list[list[Any]]) -> str:
    headers = [str(h) for h in headers]
    rows = [[_short(v) for v in row] for row in rows]
    widths = [disp_width(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            if i < len(widths):
                widths[i] = max(widths[i], disp_width(cell))
    numeric = []
    for i in range(len(headers)):
        vals = [row[i] for row in rows if i < len(row)]
        numeric.append(bool(vals) and all(_is_num(v) for v in vals))
    lines = ["  ".join(_pad(h, widths[i], numeric[i]) for i, h in enumerate(headers))]
    lines.append("  ".join("-" * w for w in widths))
    for row in rows:
        cells = [row[i] if i < len(row) else "" for i in range(len(headers))]
        lines.append("  ".join(_pad(c, widths[i], numeric[i]) for i, c in enumerate(cells)))
    return "\n".join(lines)


_TEXT_KEYS = ("text", "markdown", "report", "summary", "details", "note", "advice", "verdict", "reason")


def render_observed(obs: Any, depth: int = 0) -> None:
    """把工具结果里的 observed 结构打印成人能看的样子。"""
    if isinstance(obs, str):
        print(obs.strip())
        return
    if isinstance(obs, dict):
        shown = False
        for k in _TEXT_KEYS:
            v = obs.get(k)
            if isinstance(v, str) and v.strip():
                print(v.strip())
                shown = True
        rest = {k: v for k, v in obs.items() if k not in _TEXT_KEYS}
        if not rest:
            return
        if shown:
            print()
        _render_dict(rest, depth)
        return
    if isinstance(obs, list):
        if obs and all(isinstance(x, dict) for x in obs):
            keys: list[str] = []
            for x in obs:
                for k in x.keys():
                    if k not in keys and len(keys) < 8:
                        keys.append(k)
            print(table(keys, [[_short(x.get(k, "")) for k in keys] for x in obs[:40]]))
            if len(obs) > 40:
                print(dim(f"… 共 {len(obs)} 条，只显示前 40 条"))
        else:
            print(json.dumps(obs, ensure_ascii=False, indent=2))
        return
    print(str(obs))


def _render_dict(d: dict, depth: int) -> None:
    scalars = {k: v for k, v in d.items() if isinstance(v, (int, float, str, bool)) or v is None}
    others = {k: v for k, v in d.items() if k not in scalars}
    if scalars:
        print(table(["项目", "值"], [[k, _short(v, 240)] for k, v in scalars.items()]))
    for k, v in others.items():
        print(bold(str(k) + ":"))
        render_observed(v, depth + 1)


def render_envelope(env: dict[str, Any], raw: bool = False) -> int:
    """渲染工具返回信封，返回进程退出码。"""
    if raw:
        print(json.dumps(env, ensure_ascii=False, indent=2))
        return 0 if env.get("ok") else 1
    err = env.get("error")
    if err:
        print(paint("red", "✗ " + str(err)))
        return 1
    head = []
    head.append(paint("green", "✓ 完成") if env.get("ok") else paint("yellow", "⚠ 注意"))
    if env.get("verified"):
        head.append(paint("green", "已从 Cubase 读回核对"))
    print(" ".join(head))
    obs = env.get("observed")
    if obs is not None and obs != {}:
        render_observed(obs)
    return 0
