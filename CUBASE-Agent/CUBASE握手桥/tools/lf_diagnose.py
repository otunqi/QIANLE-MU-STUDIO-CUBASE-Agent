"""低频诊断：人声与伴奏在 40-500 Hz 的绝对电平对比 + 人声低频的固定共振。

用法: python lf_diagnose.py 人声.wav 伴奏.wav
"""
from __future__ import annotations

import sys

import numpy as np
import soundfile as sf
from scipy import signal

BANDS = [40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 800]


def mono(path):
    x, sr = sf.read(path, always_2d=True)
    return x.mean(axis=1), sr


def band_db(x, sr):
    f, p = signal.welch(x, fs=sr, nperseg=16384, noverlap=8192)
    out = {}
    for lo, hi in zip(BANDS[:-1], BANDS[1:]):
        m = (f >= lo) & (f < hi)
        out[(lo, hi)] = 10 * np.log10(np.sum(p[m]) + 1e-20)
    return out


def main():
    v, vsr = mono(sys.argv[1])
    i, isr = mono(sys.argv[2])
    bv, bi = band_db(v, vsr), band_db(i, isr)

    print(f"{'频段':>12} {'人声':>8} {'伴奏':>8} {'差(人声-伴奏)':>14}")
    for k in bv:
        d = bv[k] - bi[k]
        flag = "  <<< 人声更肥" if d > 3 else ("  <<< 伴奏更肥" if d < -3 else "")
        print(f"{k[0]:>5}-{k[1]:<6} {bv[k]:>8.1f} {bi[k]:>8.1f} {d:>+13.1f}{flag}")

    # 人声 60-320 Hz 的固定窄峰（用帧间中位数法，只在这个范围找）
    nper = 8192
    f, t, Z = signal.stft(v, fs=vsr, nperseg=nper, noverlap=nper // 2)
    mag = 20 * np.log10(np.abs(Z) + 1e-12)
    keep = mag.mean(axis=0) > np.percentile(mag.mean(axis=0), 60)
    mag = mag[:, keep]
    resid = np.empty_like(mag)
    for j in range(mag.shape[1]):
        row = mag[:, j]
        sm = np.array([np.median(row[(f >= fc / 2 ** (1 / 6)) & (f <= fc * 2 ** (1 / 6))])
                       if np.any((f >= fc / 2 ** (1 / 6)) & (f <= fc * 2 ** (1 / 6))) else row[k]
                       for k, fc in enumerate(f)])
        resid[:, j] = row - sm
    med = np.median(resid, axis=1)

    print("\n人声 60-320 Hz 的固定峰:")
    m = (f >= 60) & (f <= 320)
    idx, _ = signal.find_peaks(np.where(m, med, -99), prominence=0.8, distance=4)
    if len(idx) == 0:
        print("  没有（低频是宽的，不是某个窄峰在响）")
    for i2 in idx:
        if med[i2] > 1.0:
            print(f"  {f[i2]:>6.0f} Hz  持久残差 {med[i2]:+.1f} dB")


if __name__ == "__main__":
    main()
