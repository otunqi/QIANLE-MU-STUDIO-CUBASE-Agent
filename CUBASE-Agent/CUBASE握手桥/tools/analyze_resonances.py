"""从人声素材里找应该"减"的频段：长期平均谱上高出局部趋势的窄峰。

用法: python analyze_resonances.py 人声.wav [--top 8]
输出: 峰值频率、高出趋势多少 dB、建议 Q 与削减量。
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import soundfile as sf
from scipy import signal


def load(path: str):
    x, sr = sf.read(path, always_2d=True)
    return x.mean(axis=1), sr


def voiced_part(x: np.ndarray, sr: int) -> np.ndarray:
    """只保留有声的帧（RMS 高于全曲 90 分位的 -25 dB），避免把噪声/静音算进谱。"""
    win = int(0.05 * sr)
    frames = np.lib.stride_tricks.sliding_window_view(x, win)[:: win // 2]
    rms = np.sqrt((frames ** 2).mean(axis=1)) + 1e-12
    thr = np.percentile(rms, 90) * 10 ** (-25 / 20)
    keep = frames[rms > thr]
    return keep.reshape(-1)


def spectrum(x: np.ndarray, sr: int):
    nper = 16384
    f, pxx = signal.welch(x, fs=sr, nperseg=nper, noverlap=nper // 2)
    return f, 10 * np.log10(pxx + 1e-20)


def trend(f: np.ndarray, db: np.ndarray, octaves: float = 0.5) -> np.ndarray:
    """滑动中值当作"局部趋势"（比均值抗峰）。"""
    out = np.empty_like(db)
    for i, fc in enumerate(f):
        if fc <= 0:
            out[i] = db[i]
            continue
        lo, hi = fc / 2 ** (octaves / 2), fc * 2 ** (octaves / 2)
        m = (f >= lo) & (f <= hi)
        out[i] = np.median(db[m]) if np.any(m) else db[i]
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("vocal")
    ap.add_argument("--top", type=int, default=8)
    ap.add_argument("--lo", type=float, default=120.0)
    ap.add_argument("--hi", type=float, default=10000.0)
    a = ap.parse_args()

    x, sr = load(a.vocal)
    v = voiced_part(x, sr)
    f, db = spectrum(v, sr)
    tr = trend(f, db)
    excess = db - tr

    band = (f >= a.lo) & (f <= a.hi)
    idx, _ = signal.find_peaks(excess * band, prominence=0.8, distance=8)

    peaks = sorted(((excess[i], f[i]) for i in idx if excess[i] > 1.2), reverse=True)[: a.top]

    print(f"素材 {a.vocal}  {sr} Hz  {len(x)/sr:.1f} s  有声段 {len(v)/sr:.1f} s")
    print(f"{'频率':>9} {'高出趋势':>9} {'建议削减':>9} {'建议Q':>7}")
    for ex, fc in peaks:
        cut = min(round(ex * 0.6, 1), 6.0)          # 只切超出量的六成，留余地
        q = 3.5 if fc < 400 else (4.5 if fc < 1500 else 6.0)
        print(f"{fc:>7.0f}Hz {ex:>8.1f}dB {(-cut):>8.1f}dB {q:>7.2f}")

    if not peaks:
        print("没有明显窄峰——这条人声不需要共振削减，问题在别处（低切/压缩）")

    # 分区汇总：每个常见问题区里最强的峰
    zones = [(120, 260, "厚度/浑浊"), (260, 500, "纸盒"), (500, 900, "鼻音"),
             (900, 1600, "硬"), (1600, 3200, "临场/刺"), (3200, 6000, "齿音前区")]
    print("\n分区最强峰:")
    for lo, hi, label in zones:
        m = (f >= lo) & (f < hi)
        if not np.any(m):
            continue
        i = int(np.argmax(np.where(m, excess, -99)))
        print(f"  {label:<8} {lo}-{hi}Hz  {f[i]:>6.0f}Hz  高出 {excess[i]:+.1f} dB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
