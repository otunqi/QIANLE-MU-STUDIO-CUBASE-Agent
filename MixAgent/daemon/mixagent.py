#!/usr/bin/env python3
"""MixAgent CLI - inspect plugin instances and push commands.

Usage:
  mixagent start                     start the daemon in the background
  mixagent daemon                    run the daemon in the foreground
  mixagent status                    list instances with key metrics
  mixagent report <label>            full metric dump (JSON)
  mixagent pitch <label>             pitch / formant / voice quality
  mixagent issues <label>            quality checks (clip / phase / mono / DC)
  mixagent balance                   cross-track masking analysis
  mixagent delay <a> <b>             measure time offset between two tracks
  mixagent ab <label> snapshot|diff  A/B compare against a captured reference
  mixagent send <label> set_gain <v> command: agent gain (0.00 - 1.50)
  mixagent send <label> set_label <n> command: rename the instance label
  mixagent send <label> reset_integrated   reset LUFS-I / LRA accumulation
  mixagent ping <label>              round-trip test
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

REF_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "MixAgent"


def _control(req: dict, timeout: float = 5.0) -> dict:
    with socket.create_connection((CONTROL_HOST, CONTROL_PORT), timeout=timeout) as s:
        s.sendall((json.dumps(req, ensure_ascii=False) + "\n").encode("utf-8"))
        buf = b""
        while b"\n" not in buf:
            chunk = s.recv(65536)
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
        print("OK  daemon already running")
        return
    script = DAEMON_DIR / "mixagent_daemon.py"
    flags = 0
    if os.name == "nt":
        flags = 0x00000008 | 0x00000200
    subprocess.Popen([sys.executable, str(script)],
                     creationflags=flags, close_fds=True)
    for _ in range(30):
        if daemon_up():
            print("OK  daemon started")
            return
        time.sleep(0.1)
    print("ERR daemon start timed out", file=sys.stderr)
    sys.exit(1)


def _require_daemon() -> None:
    if not daemon_up():
        print("ERR daemon not running - run: mixagent start", file=sys.stderr)
        sys.exit(1)


def _f(v, nd=1, default="-"):
    try:
        return f"{float(v):.{nd}f}"
    except (TypeError, ValueError):
        return default


def _hz(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "-"
    if v <= 0:
        return "-"
    return f"{v/1000:.2f}k" if v >= 1000 else f"{v:.0f}"


def _spark(bands, width=31):
    if not bands:
        return ""
    try:
        top = max(float(v) for v in bands)
    except (TypeError, ValueError):
        return ""
    if top <= -100.0:
        return " " * width
    chars = " .:-=+*#%@"
    bot = top - 48.0
    out = []
    step = max(1, len(bands) // width)
    for i in range(0, len(bands), step):
        try:
            v = float(bands[i])
        except (TypeError, ValueError):
            v = bot
        t = (v - bot) / 48.0
        idx = int(round(max(0.0, min(1.0, t)) * (len(chars) - 1)))
        out.append(chars[idx])
    return "".join(out)


def _table(headers, rows):
    widths = [len(h) for h in headers]
    for r in rows:
        for i, c in enumerate(r):
            widths[i] = max(widths[i], len(str(c)))
    print("  ".join(h.ljust(widths[i]) for i, h in enumerate(headers)))
    print("  ".join("-" * w for w in widths))
    for r in rows:
        print("  ".join(str(c).ljust(widths[i]) for i, c in enumerate(r)))


def _find(label: str) -> dict | None:
    res = _control({"op": "list"})
    key = label.lower()
    for x in res.get("instances", []):
        if (x.get("label") or "").lower() == key:
            return x
    for x in res.get("instances", []):
        if x["instance"].lower().startswith(key):
            return x
    return None


# --------------------------------------------------------------------------- #
def cmd_status(_args=None) -> None:
    _require_daemon()
    insts = _control({"op": "list"}).get("instances", [])
    if not insts:
        print("(no plugin instances connected - add MixAgent on a Cubase track)")
        return

    rows = []
    for x in insts:
        m = x.get("metrics") or {}
        rows.append([
            x.get("label") or "-",
            "ON " if x.get("connected") else "off",
            _f(m.get("rmsDb")), _f(m.get("lufsS")), _f(m.get("truePeakDb")),
            _f(m.get("crest"), 2), _hz(m.get("centroid")), _f(m.get("tilt")),
            _f(m.get("width"), 2),
            _spark(m.get("bands") or []),
        ])

    _table(["label", "st", "RMS", "LUFS-S", "TP", "Crest",
            "Cent", "Tilt", "Width", "spectrum 20Hz->20kHz"], rows)


def cmd_report(args) -> None:
    _require_daemon()
    x = _find(args.label)
    if x is None:
        print(f"ERR label not found: {args.label}", file=sys.stderr)
        sys.exit(1)
    print(json.dumps(x, ensure_ascii=False, indent=2))


def cmd_pitch(args) -> None:
    _require_daemon()
    x = _find(args.label)
    if x is None:
        print(f"ERR label not found: {args.label}", file=sys.stderr)
        sys.exit(1)
    m = x.get("metrics") or {}
    note = m.get("noteNumber")
    note_s = "-"
    if note and float(note) > 0:
        names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
        n = int(round(float(note)))
        note_s = f"{names[((n % 12) + 12) % 12]}{n // 12 - 1}"

    rows = [
        ["NOTE", note_s, ""],
        ["F0", _hz(m.get("f0")), "Hz"],
        ["CENTS", _f(m.get("centsDev"), 0), "ct off nearest semitone"],
        ["VIBRATO", _f(m.get("vibratoRate"), 1), "Hz  depth " + _f(m.get("vibratoDepth"), 0) + " ct"],
        ["FORMANT 1", _hz(m.get("formant1")), "Hz"],
        ["FORMANT 2", _hz(m.get("formant2")), "Hz"],
        ["FORMANT 3", _hz(m.get("formant3")), "Hz"],
        ["BREATHINESS", _f(float(m.get("breathiness") or 0) * 100, 0), "%"],
        ["HNR", _f(m.get("hnr")), "dB"],
        ["CENTROID", _hz(m.get("centroid")), "Hz"],
        ["TILT", _f(m.get("tilt")), "dB/oct"],
        ["REVERB", _f(m.get("drr"), 2), "0=dry 1=wet"],
    ]
    print(f"[{x.get('label')}]")
    _table(["item", "value", "note"], rows)


def cmd_issues(args) -> None:
    _require_daemon()
    x = _find(args.label)
    if x is None:
        print(f"ERR label not found: {args.label}", file=sys.stderr)
        sys.exit(1)
    m = x.get("metrics") or {}

    def flag(cond):
        return "FAIL" if cond else " ok "

    checks = [
        [flag((m.get("clips") or 0) > 0), "clipping",
         f"{m.get('clips')} samples / {m.get('clipRuns')} runs"],
        [flag(bool(m.get("plosive"))), "plosive burst", "-"],
        [flag(bool(m.get("sibilant"))), "sibilance peak", "-"],
        [flag(bool(m.get("inverted"))), "phase inverted", f"corr {_f(m.get('corr'), 2)}"],
        [flag((m.get("monoLoss") or 0) < -3.0), "mono compatibility",
         f"{_f(m.get('monoLoss'), 2)} dB fold-down"],
        [flag(abs(float(m.get("dcOffset") or 0)) > 0.002), "DC offset", _f(m.get("dcOffset"), 5)],
        [flag((m.get("noiseFloorDb") or -120) > -55), "noise floor", _f(m.get("noiseFloorDb")) + " dB"],
        ["---", "crest factor", _f(m.get("crest"), 2) + (" (over-compressed)" if (m.get("crest") or 0) < 1.8 else "")],
        ["---", "LRA", _f(m.get("lra")) + " LU"],
        ["---", "PLR", _f(m.get("plr")) + " dB"],
    ]
    print(f"[{x.get('label')}]")
    _table(["", "check", "detail"], checks)


def cmd_balance(_args=None) -> None:
    _require_daemon()
    res = _control({"op": "balance"})
    if not res.get("ok"):
        print(res.get("error", "balance failed"))
        for t in res.get("tracks", []):
            print(f"  - {t['label']}: RMS {_f(t['rms'])} LUFS-S {_f(t['lufsS'])}")
        return

    print("== tracks ==")
    rows = []
    for t in res["tracks"]:
        rows.append([t["label"], _f(t["rms"]), _f(t["lufsS"]), _f(t["crest"], 2),
                     _hz(t["centroid"]), _f(t["tilt"]), _f(t["width"], 2),
                     f"{t['lowPct']*100:.0f}/{t['midPct']*100:.0f}/{t['highPct']*100:.0f}",
                     _spark(t["bands"])])
    _table(["label", "RMS", "LUFS-S", "Crest", "Cent", "Tilt", "Width",
            "L/M/H%", "spectrum"], rows)

    print()
    print("== pair analysis ==")
    for p in res["pairs"]:
        print(f"\n{p['a']}  vs  {p['b']}")
        print(f"  shape similarity {p['similarity']:.3f}   "
              f"level gap {p['levelGapDb']} dB   crest gap {p['crestGap']}   "
              f"brightness gap {p['brightnessGap']} dB/oct")
        if p["overlapBands"]:
            bands = ", ".join(f"{b['band']}Hz" for b in p["overlapBands"])
            print(f"  overlapping bands: {bands}")
        for n in p["notes"]:
            print(f"  -> {n}")


def _xcorr(a, b, sr):
    n = min(len(a), len(b))
    if n < 50:
        return 0.0, 0.0
    a = a[:n]
    b = b[:n]
    ma = sum(a) / n
    mb = sum(b) / n
    a = [v - ma for v in a]
    b = [v - mb for v in b]

    max_lag = min(int(sr * 0.5), n // 3)
    best = -2.0
    best_lag = 0
    for lag in range(-max_lag, max_lag + 1):
        if lag >= 0:
            x = a[:n - lag]
            y = b[lag:]
        else:
            x = a[-lag:]
            y = b[:n + lag]
        num = 0.0
        for i in range(len(x)):
            num += x[i] * y[i]
        den = (sum(v * v for v in x) ** 0.5) * (sum(v * v for v in y) ** 0.5)
        r = num / den if den > 1e-9 else 0.0
        if r > best:
            best = r
            best_lag = lag
    return best_lag / sr * 1000.0, best


def cmd_delay(args) -> None:
    _require_daemon()
    out = {}
    for label in (args.a, args.b):
        res = _control({"op": "envelope", "label": label, "timeout": 4.0})
        if not res.get("ok"):
            print(f"ERR {label}: {res.get('error')}", file=sys.stderr)
            sys.exit(1)
        out[label] = res

    sr = float(out[args.a].get("sampleRate") or 500.0)
    va = out[args.a]["values"]
    vb = out[args.b]["values"]

    ms, r = _xcorr(va, vb, sr)
    print(f"{args.a} vs {args.b}")
    print(f"  offset      {ms:+.1f} ms   (positive = {args.b} arrives later)")
    print(f"  correlation {r:.3f}   samples {len(va)}/{len(vb)} @ {sr:.0f} Hz")
    print("  note: both envelopes are captured live, accuracy is ~1 frame (2 ms)")


def _ref_path(label: str) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in label)
    return REF_DIR / f"ref_{safe}.json"


def cmd_ab(args) -> None:
    _require_daemon()
    x = _find(args.label)
    if x is None:
        print(f"ERR label not found: {args.label}", file=sys.stderr)
        sys.exit(1)

    path = _ref_path(args.label)

    if args.action == "snapshot":
        REF_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"label": args.label,
                                    "at": time.time(),
                                    "metrics": x.get("metrics") or {}},
                                   ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"OK  reference captured -> {path}")
        return

    if not path.is_file():
        print("ERR no reference yet - run: mixagent ab <label> snapshot", file=sys.stderr)
        sys.exit(1)

    before = json.loads(path.read_text(encoding="utf-8"))["metrics"]
    now = x.get("metrics") or {}

    def d(key, nd=2):
        a = before.get(key)
        b = now.get(key)
        try:
            return f"{float(b) - float(a):+.{nd}f}"
        except (TypeError, ValueError):
            return "-"

    keys = [
        ("rmsDb", "RMS dB"), ("peakDb", "Peak dB"), ("truePeakDb", "True peak dB"),
        ("lufsS", "LUFS-S"), ("lufsI", "LUFS-I"), ("crest", "Crest"),
        ("lra", "LRA"), ("centroid", "Centroid Hz"), ("tilt", "Tilt dB/oct"),
        ("width", "Width"), ("corr", "Corr"), ("monoLoss", "Mono loss dB"),
        ("deessDb", "Sibilance dB"), ("lowPct", "Low share"), ("highPct", "High share"),
    ]
    rows = [[name, _f(before.get(k)), _f(now.get(k)), d(k)] for k, name in keys]

    print(f"[{args.label}]  A/B delta")
    _table(["metric", "before", "now", "delta"], rows)

    ba = before.get("bands") or []
    nb = now.get("bands") or []
    if len(ba) == len(nb) and ba:
        print()
        print("  band delta (only >= 0.5 dB):")
        for i, (x1, x2) in enumerate(zip(ba, nb)):
            try:
                delta = float(x2) - float(x1)
            except (TypeError, ValueError):
                continue
            if abs(delta) >= 0.5:
                print(f"    band {i:2d}: {delta:+.1f} dB")


def cmd_send(args) -> None:
    payload: dict = {}
    if args.command == "set_gain":
        payload["value"] = float(args.value)
    elif args.command == "set_label":
        payload["value"] = args.value
    elif args.command in ("ping", "reset_integrated"):
        pass
    else:
        print(f"ERR unknown command: {args.command}", file=sys.stderr)
        sys.exit(1)

    res = _control({"op": "send", "label": args.label, "command": args.command,
                    "payload": payload, "waitAck": True, "timeout": 3.0})
    if not res.get("ok"):
        print(f"ERR {res.get('error', 'send failed')}", file=sys.stderr)
        sys.exit(1)
    ack = res.get("ack")
    if ack:
        print(f"OK  {ack.get('detail')}  (ack={'ok' if ack.get('ok') else 'fail'})")
    else:
        print(f"OK  sent commandId={res.get('commandId')} (no ack)")


def cmd_ping(args) -> None:
    res = _control({"op": "ping", "label": args.label, "timeout": 3.0})
    if not res.get("ok"):
        print(f"ERR {res.get('error', 'failed')}", file=sys.stderr)
        sys.exit(1)
    ack = res.get("ack")
    print(f"OK  round-trip  instance={res.get('instance')[:8]}  "
          f"ack={'ok' if ack and ack.get('ok') else 'none'}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="mixagent", description="MixAgent local bridge CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("start")
    sub.add_parser("daemon")
    sub.add_parser("status")

    p = sub.add_parser("report"); p.add_argument("label")
    p = sub.add_parser("pitch"); p.add_argument("label")
    p = sub.add_parser("issues"); p.add_argument("label")

    sub.add_parser("balance")

    p = sub.add_parser("delay"); p.add_argument("a"); p.add_argument("b")

    p = sub.add_parser("ab"); p.add_argument("label")
    p.add_argument("action", choices=["snapshot", "diff"])

    p = sub.add_parser("send"); p.add_argument("label")
    p.add_argument("command", choices=["set_gain", "set_label", "ping", "reset_integrated"])
    p.add_argument("value", nargs="?")

    p = sub.add_parser("ping"); p.add_argument("label")

    args = parser.parse_args()

    if args.cmd == "start":
        start_daemon()
    elif args.cmd == "daemon":
        sys.path.insert(0, str(DAEMON_DIR))
        from mixagent_daemon import main as daemon_main
        daemon_main()
    elif args.cmd == "status":
        cmd_status()
    elif args.cmd == "report":
        cmd_report(args)
    elif args.cmd == "pitch":
        cmd_pitch(args)
    elif args.cmd == "issues":
        cmd_issues(args)
    elif args.cmd == "balance":
        cmd_balance()
    elif args.cmd == "delay":
        cmd_delay(args)
    elif args.cmd == "ab":
        cmd_ab(args)
    elif args.cmd == "send":
        cmd_send(args)
    elif args.cmd == "ping":
        cmd_ping(args)


if __name__ == "__main__":
    main()