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
        elif kind == "envelope":
            self._envelope(obj)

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
            "truePeakDb": obj.get("truePeakDb"),
            "crest": obj.get("crest"),
            "plr": obj.get("plr"),
            "lufsM": obj.get("lufsM"),
            "lufsS": obj.get("lufsS"),
            "lufsI": obj.get("lufsI"),
            "lra": obj.get("lra"),
            "transients": obj.get("transients"),
            "clips": obj.get("clips"),
            "clipRuns": obj.get("clipRuns"),
            "dcOffset": obj.get("dcOffset"),
            "noiseFloorDb": obj.get("noiseFloorDb"),
            "attackMs": obj.get("attackMs"),
            "decayMs": obj.get("decayMs"),
            "corr": obj.get("corr"),
            "width": obj.get("width"),
            "monoLoss": obj.get("monoLoss"),
            "centroid": obj.get("centroid"),
            "tilt": obj.get("tilt"),
            "flatness": obj.get("flatness"),
            "deessDb": obj.get("deessDb"),
            "lowPct": obj.get("lowPct"),
            "midPct": obj.get("midPct"),
            "highPct": obj.get("highPct"),
            "f0": obj.get("f0"),
            "noteNumber": obj.get("noteNumber"),
            "centsDev": obj.get("centsDev"),
            "vibratoRate": obj.get("vibratoRate"),
            "vibratoDepth": obj.get("vibratoDepth"),
            "formant1": obj.get("formant1"),
            "formant2": obj.get("formant2"),
            "formant3": obj.get("formant3"),
            "breathiness": obj.get("breathiness"),
            "hnr": obj.get("hnr"),
            "drr": obj.get("drr"),
            "plosive": obj.get("plosive"),
            "sibilant": obj.get("sibilant"),
            "inverted": obj.get("inverted"),
            "clipped": obj.get("clipped"),
            "bands": obj.get("bands", []),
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

    def _envelope(self, obj: dict[str, Any]) -> None:
        inst = obj.get("instance")
        if not inst:
            return
        vals = obj.get("values")
        if isinstance(vals, list) and vals:
            with LOCK:
                if inst in REGISTRY:
                    REGISTRY[inst]["envelope"] = {
                        "sampleRate": obj.get("sampleRate", 500.0),
                        "values": [float(v) for v in vals],
                        "at": time.time(),
                    }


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


# --------------------------------------------------------------------------- #
# 多轨平衡分析：比较各实例的频谱形状、电平、动态与声场
# --------------------------------------------------------------------------- #
BAND_LABELS = ["20", "25", "31", "40", "50", "63", "80", "100", "125", "160",
               "200", "250", "315", "400", "500", "630", "800", "1k", "1.3k",
               "1.6k", "2k", "2.5k", "3.2k", "4k", "5k", "6.3k", "8k", "10k",
               "13k", "16k", "20k"]


def _bands_of(metric: dict[str, Any]) -> list[float]:
    bands = metric.get("bands")
    if isinstance(bands, list) and bands:
        return [float(v) if v is not None else -120.0 for v in bands]
    if isinstance(bands, dict):
        return [float(bands.get(k, -120.0) or -120.0)
                for k in ["sub", "low", "lowmid", "mid", "highmid", "high"]]
    return []


def _num(metric: dict[str, Any], key: str, default: float = None):
    v = metric.get(key)
    try:
        return float(v) if v is not None else default
    except (TypeError, ValueError):
        return default


def _balance() -> dict[str, Any]:
    tracks = []
    for x in _snapshot():
        if not x["connected"]:
            continue
        m = x.get("metrics") or {}
        bands = _bands_of(m)
        if len(bands) < 8:
            continue
        tracks.append({
            "label": x["label"],
            "instance": x["instance"][:8],
            "bands": bands,
            "rms": _num(m, "rmsDb", -120.0),
            "lufsS": _num(m, "lufsS", -120.0),
            "crest": _num(m, "crest", 0.0),
            "centroid": _num(m, "centroid", 0.0),
            "tilt": _num(m, "tilt", 0.0),
            "width": _num(m, "width", 0.0),
            "corr": _num(m, "corr", 0.0),
            "lowPct": _num(m, "lowPct", 0.0),
            "midPct": _num(m, "midPct", 0.0),
            "highPct": _num(m, "highPct", 0.0),
            "transients": _num(m, "transients", 0.0),
        })

    if len(tracks) < 2:
        return {"ok": False, "error": "need at least 2 live instances with audio",
                "tracks": tracks}

    pairs = []
    for i in range(len(tracks)):
        for j in range(i + 1, len(tracks)):
            a, b = tracks[i], tracks[j]
            if len(a["bands"]) != len(b["bands"]):
                continue

            # 形状相似度：把 dB 转线性、去均值后做余弦
            pa = [10.0 ** (v / 10.0) for v in a["bands"]]
            pb = [10.0 ** (v / 10.0) for v in b["bands"]]
            sa, sb = sum(pa), sum(pb)
            if sa <= 0 or sb <= 0:
                continue
            na = [v / sa for v in pa]
            nb = [v / sb for v in pb]
            dot = sum(x * y for x, y in zip(na, nb))
            ma = sum(x * x for x in na) ** 0.5
            mb = sum(y * y for y in nb) ** 0.5
            cos = dot / (ma * mb) if ma > 0 and mb > 0 else 0.0

            # 双方同时强的频段（各自 -10 dB 以内）
            top_a = max(a["bands"]) - 10.0
            top_b = max(b["bands"]) - 10.0
            overlap = [{
                "band": BAND_LABELS[k] if k < len(BAND_LABELS) else str(k),
                "a": round(a["bands"][k], 1),
                "b": round(b["bands"][k], 1),
            } for k in range(len(a["bands"]))
                if a["bands"][k] > top_a and b["bands"][k] > top_b]

            level_gap = abs(a["lufsS"] - b["lufsS"])
            low_conflict = a["lowPct"] > 0.28 and b["lowPct"] > 0.28
            centre_conflict = a["width"] < 0.12 and b["width"] < 0.12
            bright_gap = abs(a["tilt"] - b["tilt"])
            crest_gap = abs(a["crest"] - b["crest"])

            notes = []
            if cos > 0.90 and level_gap < 3.0:
                notes.append("频谱形状几乎一样且电平接近 -> 强掩蔽，建议一层用 EQ 让频段或拉开电平")
            elif cos > 0.82:
                notes.append("频谱较像，注意 2-5k 争夺")
            if low_conflict:
                notes.append("两轨低频占比都偏高 -> 低频打架，考虑高通或让一条退让")
            if centre_conflict:
                notes.append("两轨都在正中单声道 -> 声场重叠，可用声像或宽度分开")
            if bright_gap > 6.0:
                notes.append(f"亮度差 {bright_gap:.1f} dB/oct，音色分离不错")
            if crest_gap > 2.5:
                notes.append(f"动态差 {crest_gap:.1f}，一轨明显比另一轨压得狠")
            if not notes:
                notes.append("没有明显冲突，可以继续")

            pairs.append({
                "a": a["label"], "b": b["label"],
                "similarity": round(cos, 3),
                "levelGapDb": round(level_gap, 1),
                "crestGap": round(crest_gap, 2),
                "brightnessGap": round(bright_gap, 1),
                "lowConflict": low_conflict,
                "centreConflict": centre_conflict,
                "overlapBands": overlap[:8],
                "notes": notes,
            })

    pairs.sort(key=lambda p: -p["similarity"])
    return {"ok": True, "tracks": [{k: v for k, v in t.items() if k != "bands"} |
                                   {"bands": [round(b, 1) for b in t["bands"]]}
                                   for t in tracks],
            "pairs": pairs}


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

        if op == "balance":
            self._reply(_balance())
            return

        if op == "envelope":
            inst = resolve(req.get("label", ""))
            if inst is None:
                self._reply({"ok": False, "error": "label not found"})
                return
            cmd_id = _send_to_plugin(inst, "dump_envelope", {})
            if cmd_id is None:
                self._reply({"ok": False, "error": "plugin offline"})
                return
            deadline = time.time() + float(req.get("timeout", 3.0))
            env = None
            while time.time() < deadline:
                with LOCK:
                    info = REGISTRY.get(inst, {})
                    cand = info.get("envelope")
                    if cand and cand.get("at", 0) > time.time() - 3.0:
                        env = cand
                        break
                time.sleep(0.05)
            if env is None:
                self._reply({"ok": False, "error": "no envelope received"})
                return
            self._reply({"ok": True, "instance": inst, "label": req.get("label"),
                         "sampleRate": env.get("sampleRate", 500.0),
                         "values": env.get("values", [])})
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
