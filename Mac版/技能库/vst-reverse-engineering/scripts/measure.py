#!/usr/bin/env python3
"""黑盒测量 VST 插件：频响/延迟、THD、静态传输曲线、参数扫描。

用法:
    python measure.py ir      "plugin.vst3" -o out/ir
    python measure.py thd     "plugin.vst3" -o out/thd
    python measure.py levels  "plugin.vst3" -o out/levels
    python measure.py params  "plugin.vst3"
    python measure.py sweep-param "plugin.vst3" --param Gain --lo -24 --hi 12 -o out/gain

每个子命令都会打印 JSON 摘要；带 -o 时同时保存 JSON 与 PNG 曲线。
"""
import argparse
import json
import os
import re

import numpy as np
from pedalboard import load_plugin


# ---------------------------------------------------------------- 基础工具

def resolve_target(path):
    """把 .vst3 包目录归一到内部 PE 模块（pedalboard 直接扫包目录会失败）。"""
    if os.path.isdir(path):
        for arch in ("x86_64-win", "x86-win", "arm64-win"):
            d = os.path.join(path, "Contents", arch)
            if os.path.isdir(d):
                for f in sorted(os.listdir(d)):
                    if f.lower().endswith((".vst3", ".dll")):
                        return os.path.join(d, f)
        for root, _, files in os.walk(path):
            for f in sorted(files):
                if f.lower().endswith((".vst3", ".dll")):
                    return os.path.join(root, f)
    return path


def open_plugin(path, sr):
    return load_plugin(resolve_target(path))


_CH_CACHE = {}


def plugin_channels(plugin, sr):
    key = id(plugin)
    if key in _CH_CACHE:
        return _CH_CACHE[key]
    for ch in (2, 1):
        try:
            plugin.process(np.zeros((ch, 256), dtype=np.float32), sample_rate=sr)
            _CH_CACHE[key] = ch
            return ch
        except ValueError:
            continue
    _CH_CACHE[key] = 1
    return 1


def render(plugin, x, sr):
    x = np.atleast_2d(np.asarray(x, dtype=np.float32))
    ch = plugin_channels(plugin, sr)
    if x.shape[0] != ch:
        x = np.repeat(x, ch, axis=0)[:ch] if x.shape[0] == 1 else x[:ch]
    return np.asarray(plugin.process(x, sample_rate=sr), dtype=np.float32)


def settle(plugin, sr, secs=0.4):
    render(plugin, np.zeros((1, int(sr * secs)), dtype=np.float32), sr)


def db(x):
    return 20.0 * np.log10(np.maximum(np.asarray(x, dtype=float), 1e-12))


def db_tf(mag):
    return 20.0 * np.log10(np.maximum(mag, 1e-12))


def smooth_log(freqs, mag_db, oct_frac=12.0):
    """按 1/N 倍频程平滑。向量化：先插值到对数网格再滑动平均，避免 O(n^2)。"""
    f = np.asarray(freqs, dtype=float)
    m = np.asarray(mag_db, dtype=float)
    lo, hi = max(f[0], 20.0), min(f[-1], 20000.0)
    grid = np.geomspace(lo, hi, 600)
    vals = np.interp(grid, f, m)
    w = max(1, int(round(len(grid) / (oct_frac * np.log2(hi / lo)))))
    return grid, np.convolve(vals, np.ones(w) / w, mode="same")


def save_plot(path, xs, ys, xlabel, ylabel, title, logx=False):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(10, 4.5), dpi=120)
    ax.plot(xs, ys, lw=1.2)
    if logx:
        ax.set_xscale("log")
    ax.grid(True, which="both", alpha=0.3)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


# ---------------------------------------------------------------- 子命令

def cmd_ir(args):
    sr, dur = args.sr, args.dur
    f1, f2 = args.f1, min(args.f2, sr / 2 * 0.98)

    n = int(sr * dur)
    t = np.arange(n) / sr
    k = dur / np.log(f2 / f1)
    w = 2 * np.pi * f1 * k
    sweep = np.sin(w * (np.exp(t / k) - 1.0)).astype(np.float32)

    pre = np.zeros(int(sr * 0.5), dtype=np.float32)
    post = np.zeros(int(sr * 0.5), dtype=np.float32)
    x = np.concatenate([pre, sweep, post])

    plugin = open_plugin(args.plugin, sr)
    settle(plugin, sr)
    y = render(plugin, x, sr)[0]

    N = 1 << int(np.ceil(np.log2(len(x) + n)))
    X = np.fft.rfft(x, N)
    Y = np.fft.rfft(y, N)
    eps = 1e-6 * np.max(np.abs(X) ** 2)
    wgt = np.abs(X) ** 2 / (np.abs(X) ** 2 + eps)
    H = (Y / np.where(np.abs(X) > 1e-12, X, 1e-12)) * wgt
    ir = np.fft.irfft(H, N)

    freqs = np.fft.rfftfreq(N, 1 / sr)
    mag_db = db_tf(np.abs(H))
    phase = np.unwrap(np.angle(H))
    omega = 2 * np.pi * np.maximum(freqs, 1e-9)
    gd = -np.gradient(phase, omega) / sr * 1000.0  # ms

    peak = int(np.argmax(np.abs(ir)))
    if peak > N // 2:
        peak -= N
    latency_ms = peak / sr * 1000.0

    band = (freqs >= 40) & (freqs <= 20000)
    db_band = mag_db[band]
    lo, hi = np.percentile(db_band, 20), np.percentile(db_band, 80)
    tilt_db_per_oct = None
    if band.sum() > 10:
        lf = np.log2(freqs[band])
        tilt_db_per_oct = float(np.polyfit(lf - lf.mean(), db_band, 1)[0])

    res = {
        "sample_rate": sr,
        "latency_ms": round(float(latency_ms), 3),
        "mean_level_db": round(float(np.mean(db_band)), 2),
        "tilt_db_per_octave": None if tilt_db_per_oct is None else round(tilt_db_per_oct, 3),
        "min_db": round(float(db_band.min()), 2),
        "max_db": round(float(db_band.max()), 2),
        "freqs": freqs[band].round(1).tolist()[::8],
        "magnitude_db": db_band.round(2).tolist()[::8],
        "group_delay_ms": np.clip(gd[band], -50, 200).round(2).tolist()[::8],
    }
    print(json.dumps({k: v for k, v in res.items() if k not in ("freqs", "magnitude_db", "group_delay_ms")},
                     ensure_ascii=False, indent=2))
    if args.out:
        os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
        with open(args.out + ".json", "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False)
        grid, sm = smooth_log(freqs[band], db_band)
        save_plot(args.out + ".png", grid, sm, "Hz", "dB",
                  f"Frequency response (latency {latency_ms:.1f} ms)", logx=True)
    return res


def cmd_thd(args):
    sr, f0 = args.sr, args.f0
    levels = np.array(args.levels, dtype=float)
    rows = []
    plugin = open_plugin(args.plugin, sr)
    settle(plugin, sr)

    for lv in levels:
        amp = 10 ** (lv / 20.0)
        n = int(sr * 1.6)
        t = np.arange(n) / sr
        x = (amp * np.sin(2 * np.pi * f0 * t)).astype(np.float32)
        y = render(plugin, x, sr)[0]
        ss = y[int(sr * 0.6):]
        w = np.blackman(len(ss))
        spec = np.abs(np.fft.rfft(ss * w))
        f_axis = np.fft.rfftfreq(len(ss), 1 / sr)

        def amp_at(freq):
            i = int(np.argmin(np.abs(f_axis - freq)))
            return float(np.max(spec[max(0, i - 2): i + 3]))

        fund = amp_at(f0)
        harm = [amp_at(f0 * k) for k in range(2, 11)]
        thd = float(np.sqrt(np.sum(np.square(harm))) / max(fund, 1e-12))
        out_lv = float(db(np.sqrt(np.mean(ss ** 2)) * np.sqrt(2)))
        rows.append({
            "in_dbfs": round(float(lv), 1),
            "out_dbfs": round(out_lv, 1),
            "gain_db": round(out_lv - float(lv), 2),
            "thd_pct": round(thd * 100, 4),
            "thd_db": round(float(20 * np.log10(max(thd, 1e-9))), 2),
        })

    print(json.dumps(rows, ensure_ascii=False, indent=2))
    if args.out:
        os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
        with open(args.out + ".json", "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False)
        save_plot(args.out + ".png",
                  [r["in_dbfs"] for r in rows], [max(r["thd_db"], -160) for r in rows],
                  "input dBFS", "THD (dB)", f"THD vs level @ {f0} Hz")
    return rows


def cmd_levels(args):
    sr = args.sr
    steps = np.linspace(args.lo, args.hi, args.steps)
    seg = 0.7
    x_parts, bounds = [], []
    for lv in steps:
        amp = 10 ** (lv / 20.0)
        n = int(sr * seg)
        t = np.arange(n) / sr
        x_parts.append((amp * np.sin(2 * np.pi * 1000 * t)).astype(np.float32))
        bounds.append((len(np.concatenate(x_parts)) - n, len(np.concatenate(x_parts)))
                      if x_parts else (0, 0))
    x = np.concatenate(x_parts)

    plugin = open_plugin(args.plugin, sr)
    settle(plugin, sr)
    y = render(plugin, x, sr)[0]

    rows = []
    pos = 0
    for lv in steps:
        n = int(sr * seg)
        s = y[pos + int(n * 0.55): pos + n]
        rms = float(np.sqrt(np.mean(s ** 2)))
        rows.append({"in_dbfs": round(float(lv), 1),
                     "out_dbfs": round(float(db(rms * np.sqrt(2))), 2)})
        pos += n

    slope = None
    if len(rows) > 3:
        i_in = np.array([r["in_dbfs"] for r in rows])
        o_in = np.array([r["out_dbfs"] for r in rows])
        mid = (i_in > -30) & (i_in < -6)
        if mid.sum() >= 3:
            slope = float(np.polyfit(i_in[mid], o_in[mid], 1)[0])

    print(json.dumps({"transfer": rows,
                      "compression_ratio_est": None if slope is None else round(slope, 2)},
                     ensure_ascii=False, indent=2))
    if args.out:
        os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
        with open(args.out + ".json", "w", encoding="utf-8") as f:
            json.dump({"transfer": rows, "compression_ratio_est": slope}, f, ensure_ascii=False)
        save_plot(args.out + ".png", [r["in_dbfs"] for r in rows], [r["out_dbfs"] for r in rows],
                  "input dBFS", "output dBFS", "Static transfer curve")
    return rows


def cmd_params(args):
    plugin = open_plugin(args.plugin, args.sr)

    def clean(v):
        rng = getattr(v, "range", None)
        val = None
        for attr in ("value", "raw_value", "default_value"):
            try:
                val = float(getattr(v, attr))
                break
            except (TypeError, ValueError, AttributeError):
                val = None
        if val is None:
            try:
                val = float(v)
            except (TypeError, ValueError):
                m = re.search(r"value=([-+0-9.eE]+)", str(v))
                val = round(float(m.group(1)), 4) if m else str(v)
        item = {"value": round(val, 4) if isinstance(val, float) else val}
        if rng:
            try:
                item["range"] = [round(float(rng[0]), 3), round(float(rng[1]), 3)]
            except (TypeError, ValueError, IndexError):
                pass
        return item

    params = {k: clean(v) for k, v in dict(plugin.parameters).items()}
    payload = {"count": len(params), "parameters": params}
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    if args.out:
        with open(args.out + ".json", "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
    return payload


def cmd_sweep_param(args):
    sr = args.sr
    plugin = open_plugin(args.plugin, sr)
    if args.param not in plugin.parameters:
        raise SystemExit("没有参数 %s，可用: %s" % (args.param, ", ".join(plugin.parameters.keys())))

    lo, hi = args.lo, args.hi
    rng = getattr(plugin.parameters[args.param], "range", None)
    if lo is None:
        lo = float(rng[0]) if rng else 0.0
    if hi is None:
        hi = float(rng[1]) if rng else 1.0

    vals = np.linspace(lo, hi, args.steps)
    settle(plugin, sr)

    rows = []
    for v in vals:
        setattr(plugin, args.param, float(v))
        n = int(sr * 0.9)
        t = np.arange(n) / sr
        x = (0.1 * np.sin(2 * np.pi * args.f0 * t)).astype(np.float32)
        y = render(plugin, x, sr)[0]
        ss = y[int(n * 0.5):]
        rms = float(np.sqrt(np.mean(ss ** 2)))
        spec = np.abs(np.fft.rfft(ss * np.blackman(len(ss))))
        f_axis = np.fft.rfftfreq(len(ss), 1 / sr)
        i = int(np.argmin(np.abs(f_axis - args.f0)))
        rows.append({"value": round(float(v), 4),
                     "out_dbfs": round(float(db(rms * np.sqrt(2))), 2),
                     "fundamental_db": round(float(db(np.max(spec[max(0, i - 2): i + 3]))), 2)})

    print(json.dumps({"param": args.param, "curve": rows}, ensure_ascii=False, indent=2))
    if args.out:
        os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
        with open(args.out + ".json", "w", encoding="utf-8") as f:
            json.dump({"param": args.param, "curve": rows}, f, ensure_ascii=False)
        save_plot(args.out + ".png", [r["value"] for r in rows], [r["out_dbfs"] for r in rows],
                  args.param, "output dBFS", f"Parameter sweep: {args.param}")
    return rows


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("ir"); a.add_argument("plugin"); a.add_argument("-o", "--out")
    a.add_argument("--sr", type=int, default=48000); a.add_argument("--dur", type=float, default=15)
    a.add_argument("--f1", type=float, default=20); a.add_argument("--f2", type=float, default=22000)
    a.set_defaults(func=cmd_ir)

    b = sub.add_parser("thd"); b.add_argument("plugin"); b.add_argument("-o", "--out")
    b.add_argument("--sr", type=int, default=48000); b.add_argument("--f0", type=float, default=1000)
    b.add_argument("--levels", type=float, nargs="+", default=[-60, -48, -36, -24, -18, -12, -6, -3, 0])
    b.set_defaults(func=cmd_thd)

    c = sub.add_parser("levels"); c.add_argument("plugin"); c.add_argument("-o", "--out")
    c.add_argument("--sr", type=int, default=48000)
    c.add_argument("--lo", type=float, default=-60); c.add_argument("--hi", type=float, default=6)
    c.add_argument("--steps", type=int, default=24)
    c.set_defaults(func=cmd_levels)

    d = sub.add_parser("params"); d.add_argument("plugin"); d.add_argument("-o", "--out")
    d.add_argument("--sr", type=int, default=48000)
    d.set_defaults(func=cmd_params)

    e = sub.add_parser("sweep-param"); e.add_argument("plugin"); e.add_argument("-o", "--out")
    e.add_argument("--param", required=True); e.add_argument("--lo", type=float, default=None)
    e.add_argument("--hi", type=float, default=None); e.add_argument("--steps", type=int, default=11)
    e.add_argument("--f0", type=float, default=1000); e.add_argument("--sr", type=int, default=48000)
    e.set_defaults(func=cmd_sweep_param)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
