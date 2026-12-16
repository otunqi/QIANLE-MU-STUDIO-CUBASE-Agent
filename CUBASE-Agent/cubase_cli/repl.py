"""交互模式：像聊天一样敲命令，exit 退出，!命令 执行系统命令。"""
from __future__ import annotations

import os
import shlex

from . import format as fmt, main


def repl() -> int:
    print(fmt.bold("Cubase REPL") + "  —— 直接敲命令，exit 退出，!命令 执行系统命令")
    print(fmt.dim('试试：status / mixer / play / write Piano --chords "C G Am F" / tools 混音 / skill search 鼓'))
    while True:
        try:
            line = input(fmt.paint("cyan", "cubase> ") if fmt.USE_COLOR else "cubase> ")
        except (EOFError, KeyboardInterrupt):
            print()
            break
        line = line.strip()
        if not line:
            continue
        if line in ("exit", "quit", "q"):
            break
        if line in ("help", "?"):
            print("用法和命令行一样：status / mixer / play / write …；!命令 执行系统命令；exit 退出。")
            continue
        if line.startswith("!"):
            os.system(line[1:])
            continue
        try:
            argv = shlex.split(line)
        except ValueError as e:
            print(fmt.paint("red", f"引号没配对：{e}"))
            continue
        try:
            main.run(argv)
        except SystemExit as e:
            if isinstance(e.code, int) and e.code not in (0, None):
                print(fmt.paint("yellow", f"命令退出码 {e.code}"))
        except main.CLIError as e:
            print(fmt.paint("red", "✗ " + str(e)))
    return 0
