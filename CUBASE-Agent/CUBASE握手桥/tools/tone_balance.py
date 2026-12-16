"""测人声的宽频段音色平衡，找"闷"的来源。

前一个脚本（find_fixed_peaks）按帧归一只找固定窄峰，对宽带倾斜是瞎的；
闷 = 200-500 Hz 相对 1-3 kHz 堆积，或者 2-5 kHz 相对不足，必须直接量倾斜。

用法: python tone_balance.py 人声.wav [--ref 参考人声.wav]
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import soundfile as sf
from scipy import signal

OCTAVES = [63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]

# 男声流行贴唱的长期平均谱（以 1 kHz 为 0 dB 的近似目标倾斜）
TARGET_MALE = {63: -24, 125: -15, 250: -9, 500: -4.5, 1000: 0,
               2000: -1, 4000: -3, 8000: -8.5, 16000: -15}


def sung_part(x: np.ndarray, sr: int) -> np.ndarray:
    """按 50 ms 帧挑出有声帧（高于 70 分位），直接堆成二维做平均，不拼接避免接缝。"""
    n = int(0.05 * sr)
    hop = n // 2
    frames = np.lib.stride_tricks.sliding_window_view(x, n)[::hop]
    rms = np.sqrt((frames ** 2).mean(axis=1)) + 1e-12
    thr = np.percentile(rms, 70)
    return frames[rms > thr]


def octave_levels(x: np.ndarray, sr: int) -> dict[int, float]:
    nper = 16384
    f, pxx = signal.welch(x, fs=sr, nperseg=nper, noverlap=nper // 2)
    out = {}
    for fc in OCTAVES:
        lo, hi = fc / 2 ** 0.5, fc * 2 ** 0.5
        m = (f >= lo) & (f < hi)
        out[fc] = 10 * np.log10(np.sum(pxx[m]) + 1e-20)
    ref = out[1000]
    return {k: v - ref for k, v in out.items()}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("vocal")
    ap.add_argument("--ref", default=None)
    a = ap.parse_args()

    x, sr = sf.read(a.vocal, always_2d=True)
    x = x.mean(axis=1)
    frames = sung_part(x, sr).reshape(-1)

    lv = octave_levels(frames, sr)
    print(f"{a.vocal}  以 1 kHz 为 0 dB 的相对倾斜")
    print(f"{'倍频程':>8} {'实测':>8} {'目标':>8} {'偏差':>8}")
    for fc in OCTAVES:
        print(f"{fc:>6}Hz {lv[fc]:>8.1f} {TARGET_MALE[fc]:>8.1f} {lv[fc]-TARGET_MALE[fc]:>+8.1f}")

    # 闷的两个指标
    mud = (lv[250] + lv[500]) / 2 - (lv[1000] + lv[2000]) / 2
    body = lv[250] - lv[1000]
    presence = lv[4000] - lv[1000]
    print(f"\n低频堆积指数 (250/500 平均 − 1k/2k 平均): {mud:+.1f} dB")
    print(f"250 Hz 相对 1 kHz: {body:+.1f} dB")
    print(f"4 kHz 相对 1 kHz（临场感）: {presence:+.1f} dB")

    if mud > 3:
        print("→ 明确偏闷：250-500 Hz 相对堆积，先做 200-600 Hz 宽而浅的减法")
    elif mud > 1:
        print("→ 略偏闷：小幅度处理即可，别大动")
    else:
        print("→ 低频不堆积，闷感若还在，多半来自 2-5 kHz 不足或空间感缺失")

    if a.ref:
        rx, rsr = sf.read(a.ref, always_2d=True)
        rv = octave_levels(sung_part(rx.mean(axis=1), rsr).reshape(-1), rsr)
        print(f"\n与参考 {a.ref} 的差值（正值=比参考多）:")
        for fc in OCTAVES:
            print(f"{fc:>6}Hz {lv[fc]-rv[fc]:>+8.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
