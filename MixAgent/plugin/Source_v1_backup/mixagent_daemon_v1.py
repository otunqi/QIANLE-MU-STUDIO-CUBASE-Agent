#!/usr/bin/env python3
"""MixAgent 本地守护进程。

两个本地端口：
  17000  插件实例连接口（JSONL，插件 -> daemon 上报；daemon -> 插件下发指令）
  17001  CLI / 代理控制口（JSONL，查询注册表、转发指令、等待 ack）

只依赖 Python 标准库。插件侧的工程级写操作（画包络、挂 EQ/压缩）由代理
通过既有 cubase CLI 完成，本进程只做登记、指标缓存与指令中转。
"""
from __future__ import annotations

import json
import os
import socket
import socketserver
import threading
import time
import uuid
from collections import deque
from pathlib import Path
from typing import Any

PLUGIN_PORT = 17000
CONTROL_PORT = 17001
HOST = "127.0.0.1"

DATA_DIR = Path(__file__).resolve().parent
REGISTRY_FILE = DATA_DIR / "registry.json"

LOCK = threading.RLock()
REGISTRY: dict[str, dict[str, Any]] = {}
PLUGIN_SOCKETS: dict[str, socketserver.BaseRequestHandler] = {}

STALE_SECONDS = 6.0


# --------------------------------------------------------------------------- #
# 注册表持久化（只存标签映射等轻量信息，不存实时指标）
# --------------------------------------------------------------------------- #
def load_registry() -> None:
    if not REGISTRY_FILE.is_file():
        return
    try:
        data = json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))
        for inst, info in data.get("instances", {}).items():
            REGISTRY[inst] = {
                "label": info.get("label", inst[:8]),
                "channels": info.get("channels"),
                "sampleRate": info.get("sampleRate"),
                "version": info.get("version"),
                "connected": False,
                "lastSeen": 0.0,
                "metrics": None,
                "acks": deque(maxlen=20),
            }
    except (OSError, json.JSONDecodeError):
        pass


def save_registry() -> None:
    payload = {"instances": {}}
    with LOCK:
        for inst, info in REGISTRY.items():
            payload["instances"][inst] = {
                "label": info.get("label"),
                "channels": info.get("channels"),
                "sampleRate": info.get("sampleRate"),
                "version": info.get("version"),
            }
    try:
        REGISTRY_FILE.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except OSError:
        pass


def resolve(label: str) -> str | None:
    """按标签（忽略大小写）或实例前缀找到实例 id。"""
    if not label:
        return None
    key = label.strip().lower()
    with LOCK:
        for inst, info in REGISTRY.items():
            if info.get("label", "").lower() == key:
                return inst
        for inst in REGISTRY:
            if inst.lower().startswith(key):
                return inst
    return None


# --------------------------------------------------------------------------- #
# 插件连接口
# --------------------------------------------------------------------------- #
class PluginHandler(socketserver.BaseRequestHandler):
    def setup(self) -> None:
        self.instance: str | None = None
        self.buffer = ""

    def handle(self) -> None:
        pending = ""
        while True:
            try:
                data = self.request.recv(4096)
            except OSError:
                break
            if not data:
                break
            self.buffer += data.decode("utf-8", "replace")
            while "\n" in self.buffer:
                line, self.buffer = self.buffer.split("\n", 1)
                line = line.strip()
                if not line:
                    continue
                # 兼容缩进多行 JSON：遇到新对象/数组起始再收尾上一条
                if line[0] in "{[" and pending:
                    self._on_line(pending)
                    pending = ""
                pending += line
        if pending:
            self._on_line(pending)

    def finish(self) -> None:
        with LOCK:
            if self.instance and self.instance in REGISTRY:
                REGISTRY[self.instance]["connected"] = False
                PLUGIN_SOCKETS.pop(self.instance, None)

    def _on_line(self, line: str) -> None:
        if not line:
            return
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            return
        kind = obj.get("type")
        if kind == "hello":
            self._register(obj)
        elif kind == "metrics":
            self._metrics(obj)
        elif kind == "ack":
            self._ack(obj)

    def _register(self, obj: dict[str, Any]) -> None:
        inst = obj.get("instance") or str(uuid.uuid4())
        self.instance = inst
        with LOCK:
            prev = REGISTRY.get(inst, {})
            REGISTRY[inst] = {
                "label": obj.get("label") or prev.get("label") or inst[:8],
                "channels": obj.get("channels"),
                "sampleRate": obj.get("sampleRate"),
                "version": obj.get("version"),
                "connected": True,
                "lastSeen": time.time(),
                "metrics": prev.get("metrics"),
                "acks": prev.get("acks", deque(maxlen=20)),
            }
            PLUGIN_SOCKETS[inst] = self
        save_registry()

    def _metrics(self, obj: dict[str, Any]) -> None:
        inst = obj.get("instance")
        if not inst:
            return
        metric = {
            "rmsDb": obj.get("rmsDb"),
            "peakDb": obj.get("peakDb"),
            "crest": obj.get("crest"),
            "corr": obj.get("corr"),
            "deessDb": obj.get("deessDb"),
            "bands": obj.get("bands", {}),
        }
        with LOCK:
            if inst in REGISTRY:
                REGISTRY[inst]["metrics"] = metric
                REGISTRY[inst]["lastSeen"] = time.time()
                if obj.get("label"):
                    REGISTRY[inst]["label"] = obj["label"]

    def _ack(self, obj: dict[str, Any]) -> None:
        inst = obj.get("instance")
        with LOCK:
            if inst in REGISTRY:
                REGISTRY[inst]["acks"].append(
                    {"commandId": obj.get("commandId"), "ok": obj.get("ok"),
                     "detail": obj.get("detail"), "at": time.time()}
                )


def _send_to_plugin(inst: str, command: str, payload: dict[str, Any]) -> str | None:
    handler = PLUGIN_SOCKETS.get(inst)
    if handler is None:
        return None
    cmd_id = uuid.uuid4().hex[:10]
    obj = {"type": "command", "commandId": cmd_id,
           "command": command, "payload": payload}
    try:
        handler.request.sendall(
            (json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8")
        )
        return cmd_id
    except OSError:
        PLUGIN_SOCKETS.pop(inst, None)
        with LOCK:
            if inst in REGISTRY:
                REGISTRY[inst]["connected"] = False
        return None


# --------------------------------------------------------------------------- #
# CLI 控制口
# --------------------------------------------------------------------------- #
def _snapshot() -> list[dict[str, Any]]:
    out = []
    now = time.time()
    with LOCK:
        for inst, info in REGISTRY.items():
            m = info.get("metrics") or {}
            out.append({
                "instance": inst,
                "label": info.get("label"),
                "connected": bool(info.get("connected"))
                and now - info.get("lastSeen", 0) < STALE_SECONDS,
                "channels": info.get("channels"),
                "sampleRate": info.get("sampleRate"),
                "version": info.get("version"),
                "lastSeen": info.get("lastSeen"),
                "metrics": m,
                "acks": list(info.get("acks", [])),
            })
    out.sort(key=lambda x: x["label"] or "")
    return out


class ControlHandler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        buf = ""
        while True:
            try:
                data = self.request.recv(4096)
            except OSError:
                break
            if not data:
                break
            buf += data.decode("utf-8", "replace")
            while "\n" in buf:
                line, buf = buf.split("\n", 1)
                self._on_line(line.strip())

    def _reply(self, obj: dict[str, Any]) -> None:
        try:
            self.request.sendall(
                (json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8")
            )
        except OSError:
            pass

    def _on_line(self, line: str) -> None:
        if not line:
            return
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            self._reply({"ok": False, "error": "bad json"})
            return

        op = req.get("op")

        if op == "list":
            self._reply({"ok": True, "instances": _snapshot()})
            return

        if op == "resolve":
            inst = resolve(req.get("label", ""))
            self._reply({"ok": inst is not None, "instance": inst})
            return

        if op in ("send", "ping"):
            inst = resolve(req.get("label", ""))
            if inst is None:
                self._reply({"ok": False, "error": "label not found"})
                return
            command = req.get("command", "ping")
            payload = req.get("payload", {}) or {}
            cmd_id = _send_to_plugin(inst, command, payload)
            if cmd_id is None:
                self._reply({"ok": False, "error": "plugin offline"})
                return

            ack = None
            if op == "ping" or req.get("waitAck"):
                deadline = time.time() + float(req.get("timeout", 2.0))
                while time.time() < deadline:
                    with LOCK:
                        for item in REGISTRY.get(inst, {}).get("acks", []):
                            if item.get("commandId") == cmd_id:
                                ack = item
                                break
                    if ack:
                        break
                    time.sleep(0.05)
            self._reply({"ok": True, "instance": inst, "commandId": cmd_id,
                         "ack": ack})
            return

        self._reply({"ok": False, "error": f"unknown op: {op}"})


class _Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main() -> None:
    load_registry()
    plugin_server = _Server((HOST, PLUGIN_PORT), PluginHandler)
    control_server = _Server((HOST, CONTROL_PORT), ControlHandler)
    threading.Thread(target=plugin_server.serve_forever, daemon=True).start()
    threading.Thread(target=control_server.serve_forever, daemon=True).start()
    print(f"MixAgent daemon listening on {HOST}:{PLUGIN_PORT} (plugins) "
          f"and {CONTROL_PORT} (control)", flush=True)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
