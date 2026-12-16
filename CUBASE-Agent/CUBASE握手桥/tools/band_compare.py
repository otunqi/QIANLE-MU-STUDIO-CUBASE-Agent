#!/usr/bin/env python3
"""人声 vs 参考人声：1/3 倍频程形状对比。

用法: python band_compare.py 干声.wav 参考.wav

两条轨各以自己的最强频段归零（-rel），比较的是音色形状而不是响度。
差值 = 干声 - 参考，正数表示干声在该频段多余。
"""
from __future__ import annotations

import sys

import numpy as np
import soundfile as sf
from scipy import signal

CENTERS = np.array([50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630,
                    800, 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000,
                    6300, 8000, 10000, 12500, 16000], dtype=float)


def load(path, sr_target):
    x, sr = sf.read(path, always_2d=True)
    x = x.mean(axis=1).astype(np.float64)
    if sr != sr_target:
        g = np.gcd(int(sr), int(sr_target))
        x = signal.resample_poly(x, sr_target // g, sr // g)
    return x


def bands(x, sr):
    nper = min(16384, max(2048, int(sr * 0.25)))
    f, pxx = signal.welch(x, fs=sr, nperseg=nper, noverlap=nper // 2)
    out = []
    for fc in CENTERS:
        lo, hi = fc / 2 ** (1 / 6), fc * 2 ** (1 / 6)
        m = (f >= lo) & (f < hi)
        out.append(float(np.sum(pxx[m])) if np.any(m) else 1e-30)
    out = np.array(out) + 1e-30
    return 10 * np.log10(out / out.max())


def main():
    a, b = sys.argv[1], sys.argv[2]
    sr = 48000
    xa, xb = load(a, sr), load(b, sr)
    ba, bb = bands(xa, sr), bands(xb, sr)
    print(f"{'Hz':>7} {'干声':>8} {'参考':>8} {'差':>8}   判读")
    print("-" * 56)
    for fc, va, vb in zip(CENTERS, ba, bb):
        d = va - vb
        note = ""
        if va > -28 and d >= 4:
            note = "干声多　→ 削" if d < 12 else "干声多很多 → 重点低切/削"
        elif vb > -28 and d <= -4:
            note = "干声少　→ 可加" if d > -12 else "干声少很多 → 缺口"
        print(f"{fc:>7.0f} {va:>8.1f} {vb:>8.1f} {d:>+8.1f}   {note}")


if __name__ == "__main__":
    main()
