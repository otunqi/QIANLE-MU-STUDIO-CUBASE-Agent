#!/usr/bin/env python3
"""MixAgent CLI：查询插件实例状态、向指定轨道的插件下发指令。

用法：
  mixagent start                      后台启动守护进程
  mixagent daemon                     前台运行守护进程（调试用）
  mixagent status                     列出所有已连接的插件实例与指标
  mixagent metrics <label>            查看某轨完整指标（JSON）
  mixagent send <label> set_gain <v>  指令：Agent 增益（0.00 ~ 1.50）
  mixagent send <label> set_label <名> 指令：改轨道标签
  mixagent ping <label>               心跳测试，等待插件 ack
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

DAEMON_DIR = Path(__file__).resolve().parent
CONTROL_HOST = "127.0.0.1"
CONTROL_PORT = 17001


def _control(req: dict, timeout: float = 3.0) -> dict:
    with socket.create_connection((CONTROL_HOST, CONTROL_PORT), timeout=timeout) as s:
        s.sendall((json.dumps(req, ensure_ascii=False) + "\n").encode("utf-8"))
        buf = b""
        while b"\n" not in buf:
            chunk = s.recv(4096)
            if not chunk:
                break
            buf += chunk
        return json.loads(buf.decode("utf-8").strip())


def daemon_up() -> bool:
    try:
        with socket.create_connection((CONTROL_HOST, CONTROL_PORT), 1.0):
            return True
    except OSError:
        return False


def start_daemon() -> None:
    if daemon_up():
        print("✓ daemon 已在运行")
        return
    script = DAEMON_DIR / "mixagent_daemon.py"
    flags = 0
    if os.name == "nt":
        flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | NEW_PROCESS_GROUP
    subprocess.Popen([sys.executable, str(script)],
                     creationflags=flags, close_fds=True)
    for _ in range(20):
        if daemon_up():
            print("✓ daemon 已启动")
            return
        time.sleep(0.1)
    print("✗ daemon 启动超时", file=sys.stderr)
    sys.exit(1)


def cmd_status(_args: argparse.Namespace) -> None:
    if not daemon_up():
        print("✗ daemon 没在运行，先跑：mixagent start", file=sys.stderr)
        sys.exit(1)
    res = _control({"op": "list"})
    insts = res.get("instances", [])
    if not insts:
        print("（还没有插件实例连接，先在 Cubase 轨道上挂 MixAgent）")
        return

    rows = []
    for x in insts:
        m = x.get("metrics") or {}
        bands = m.get("bands") or {}
        band_str = " ".join(f"{k}:{v:.0f}" for k, v in bands.items())
        rows.append([
            x["label"],
            "在线" if x["connected"] else "离线",
            f"{m.get('rmsDb', -120):.1f}" if m.get("rmsDb") is not None else "-",
            f"{m.get('peakDb', -120):.1f}" if m.get("peakDb") is not None else "-",
            f"{m.get('crest', 0):.1f}" if m.get("crest") is not None else "-",
            f"{m.get('corr', 0):.2f}" if m.get("corr") is not None else "-",
            f"{m.get('deessDb', -120):.1f}" if m.get("deessDb") is not None else "-",
            band_str,
        ])

    headers = ["标签", "状态", "RMS", "Peak", "Crest", "Corr", "Deess", "频段(dB)"]
    widths = [max(len(h), max((len(r[i]) for r in rows), default=0))
              for i, h in enumerate(headers)]
    line = "  ".join(h.ljust(widths[i]) for i, h in enumerate(headers))
    print(line)
    print("  ".join("-" * w for w in widths))
    for r in rows:
        print("  ".join(c.ljust(widths[i]) for i, c in enumerate(r)))


def cmd_metrics(args: argparse.Namespace) -> None:
    res = _control({"op": "list"})
    target = None
    for x in res.get("instances", []):
        if x["label"].lower() == args.label.lower():
            target = x
            break
    if target is None:
        print(f"✗ 找不到标签：{args.label}", file=sys.stderr)
        sys.exit(1)
    print(json.dumps(target, ensure_ascii=False, indent=2))


def cmd_send(args: argparse.Namespace) -> None:
    payload: dict = {}
    if args.command == "set_gain":
        payload["value"] = float(args.value)
    elif args.command == "set_label":
        payload["value"] = args.value
    elif args.command == "ping":
        pass
    else:
        print(f"✗ 未知指令：{args.command}", file=sys.stderr)
        sys.exit(1)

    res = _control({"op": "send", "label": args.label, "command": args.command,
                    "payload": payload, "waitAck": True, "timeout": 2.0})
    if not res.get("ok"):
        print(f"✗ {res.get('error', '下发失败')}", file=sys.stderr)
        sys.exit(1)
    ack = res.get("ack")
    if ack:
        print(f"✓ {ack.get('detail')}  (ack={'ok' if ack.get('ok') else 'fail'})")
    else:
        print(f"✓ 已下发 commandId={res.get('commandId')}（未等到 ack）")


def cmd_ping(args: argparse.Namespace) -> None:
    res = _control({"op": "ping", "label": args.label, "timeout": 2.0})
    if not res.get("ok"):
        print(f"✗ {res.get('error', '失败')}", file=sys.stderr)
        sys.exit(1)
    ack = res.get("ack")
    print(f"✓ 往返正常  instance={res.get('instance')[:8]}  "
          f"ack={'ok' if ack and ack.get('ok') else '无响应'}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="mixagent", description="MixAgent 本地桥接 CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("start", help="后台启动守护进程")
    sub.add_parser("daemon", help="前台运行守护进程")
    sub.add_parser("status", help="列出插件实例与指标")

    p_m = sub.add_parser("metrics", help="查看某轨指标")
    p_m.add_argument("label")

    p_s = sub.add_parser("send", help="向插件下发指令")
    p_s.add_argument("label")
    p_s.add_argument("command", choices=["set_gain", "set_label", "ping"])
    p_s.add_argument("value", nargs="?")

    p_p = sub.add_parser("ping", help="心跳测试")
    p_p.add_argument("label")

    args = parser.parse_args()

    if args.cmd == "start":
        start_daemon()
    elif args.cmd == "daemon":
        from mixagent_daemon import main as daemon_main
        daemon_main()
    elif args.cmd == "status":
        cmd_status(args)
    elif args.cmd == "metrics":
        cmd_metrics(args)
    elif args.cmd == "send":
        cmd_send(args)
    elif args.cmd == "ping":
        cmd_ping(args)


if __name__ == "__main__":
    main()
