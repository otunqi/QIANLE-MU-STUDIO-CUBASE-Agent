"""人声低频的 1/3 倍频程细节：80-1000 Hz 相对 1 kHz 的电平，找"闷"具体在哪。

用法: python vocal_lowdetail.py 人声.wav
"""
from __future__ import annotations

import sys

import numpy as np
import soundfile as sf
from scipy import signal

C = [80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000]
# 男声贴唱的经验目标（1 kHz = 0 dB），用来判断"多了多少"
T = {80: -20, 100: -17, 125: -14.5, 160: -12, 200: -10,
     250: -8.5, 315: -7, 400: -5.5, 500: -4, 630: -2.5, 800: -1, 1000: 0}


def main():
    x, sr = sf.read(sys.argv[1], always_2d=True)
    x = x.mean(axis=1)
    n = int(0.05 * sr)
    fr = np.lib.stride_tricks.sliding_window_view(x, n)[:: n // 2]
    rms = np.sqrt((fr ** 2).mean(axis=1)) + 1e-12
    v = fr[rms > np.percentile(rms, 70)].reshape(-1)

    f, p = signal.welch(v, fs=sr, nperseg=16384, noverlap=8192)
    lv = []
    for fc in C:
        m = (f >= fc / 2 ** (1 / 6)) & (f < fc * 2 ** (1 / 6))
        lv.append(10 * np.log10(np.sum(p[m]) + 1e-20))
    lv = np.array(lv) - lv[C.index(1000)]

    print(f"{'中心频率':>8} {'实测':>8} {'目标':>8} {'超出':>8}")
    for fc, a in zip(C, lv):
        print(f"{fc:>6}Hz {a:>8.1f} {T[fc]:>8.1f} {a-T[fc]:>+8.1f}")

    over = [(a - T[fc], fc) for fc, a in zip(C, lv) if fc <= 630]
    over.sort(reverse=True)
    print("\n超出目标最多的三段（≤630 Hz）:")
    for d, fc in over[:3]:
        if d > 0:
            print(f"  {fc} Hz  多 {d:+.1f} dB")
    if over[0][0] <= 0:
        print("  没有超出——这个口径下低频不该再切")


if __name__ == "__main__":
    main()
