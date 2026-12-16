"""同一套口径（只取发声段、以各自 1 kHz 归一）比较人声与伴奏的低频倾斜。

用法: python lf_tilt.py 人声.wav 伴奏.wav
"""
from __future__ import annotations

import sys

import numpy as np
import soundfile as sf
from scipy import signal

BANDS = [31.5, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000]


def mono(path):
    x, sr = sf.read(path, always_2d=True)
    return x.mean(axis=1), sr


def gated(x, sr):
    n = int(0.05 * sr)
    hop = n // 2
    fr = np.lib.stride_tricks.sliding_window_view(x, n)[::hop]
    rms = np.sqrt((fr ** 2).mean(axis=1)) + 1e-12
    return fr[rms > np.percentile(rms, 70)].reshape(-1)


def tilt(x, sr):
    f, p = signal.welch(x, fs=sr, nperseg=16384, noverlap=8192)
    out = []
    for lo, hi in zip(BANDS[:-1], BANDS[1:]):
        m = (f >= lo) & (f < hi)
        out.append(10 * np.log10(np.sum(p[m]) + 1e-20))
    out = np.array(out)
    i1k = 10 * np.log10(np.sum(p[(f >= 890) & (f < 1120)]) + 1e-20)
    return out - i1k


def main():
    v, vsr = mono(sys.argv[1])
    i, isr = mono(sys.argv[2])
    tv, ti = tilt(gated(v, vsr), vsr), tilt(gated(i, isr), isr)
    print(f"{'频段':>10} {'人声':>8} {'伴奏':>8} {'差':>8}")
    for k, a, b in zip(BANDS[:-1], tv, ti):
        print(f"{k:>8.0f}Hz {a:>8.1f} {b:>8.1f} {a-b:>+8.1f}")
    sub = ti[0:3].mean()          # 31.5-63
    low = ti[6:9].mean()          # 125-250
    mid = ti[10:12].mean()        # 315-500
    print(f"\n伴奏: 超低频(31.5-63) {sub:.1f} / 低频(125-250) {low:.1f} / 中低(315-500) {mid:.1f}")
    print(f"  超低频比中低多 {sub-mid:+.1f} dB —— 超过 {8:.0f} dB 通常是超低堆积，会轰头")


if __name__ == "__main__":
    main()
