"""找人声里"固定不动"的窄峰（共振/嗡声），而不是会随元音移动的共振峰。

原理：按 100 ms 逐帧算谱，每帧减去自身 1/3 倍频程平滑曲线（去掉整体音色倾斜），
再把各帧的残差取中位数。元音的共振峰每帧位置不同 → 中位数≈0；
房间共振、咪头染色、电源嗡声是全曲固定的 → 中位数是一个持久的正峰。

用法: python find_fixed_peaks.py 人声.wav [--top 8] [--min 3]
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import soundfile as sf
from scipy import signal


def smooth_third_octave(f: np.ndarray, db: np.ndarray) -> np.ndarray:
    out = np.empty_like(db)
    for i, fc in enumerate(f):
        if fc <= 0:
            out[i] = db[i]
            continue
        m = (f >= fc / 2 ** (1 / 6)) & (f <= fc * 2 ** (1 / 6))
        out[i] = np.median(db[m]) if np.any(m) else db[i]
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("vocal")
    ap.add_argument("--top", type=int, default=8)
    ap.add_argument("--min", type=float, default=3.0, help="最小持久残差 dB")
    a = ap.parse_args()

    x, sr = sf.read(a.vocal, always_2d=True)
    x = x.mean(axis=1)
    nper = 8192
    f, t, Z = signal.stft(x, fs=sr, nperseg=nper, noverlap=nper // 2)
    mag = 20 * np.log10(np.abs(Z) + 1e-12)

    # 只保留有唱有奏的帧
    energy = mag.mean(axis=0)
    keep = energy > np.percentile(energy, 60)
    mag = mag[:, keep]

    resid = np.empty_like(mag)
    for j in range(mag.shape[1]):
        resid[:, j] = mag[:, j] - smooth_third_octave(f, mag[:, j])
    med = np.median(resid, axis=1)

    band = (f >= 100) & (f <= 12000)
    idx, props = signal.find_peaks(np.where(band, med, -99), prominence=0.7, distance=6)

    cands = [(med[i], f[i], props["prominences"][k]) for k, i in enumerate(idx) if med[i] >= a.min]
    cands.sort(reverse=True)

    print(f"{a.vocal}  {sr} Hz  有效帧 {mag.shape[1]}")
    print(f"{'频率':>9} {'持久残差':>9} {'建议削减':>9} {'建议Q':>7}")
    for lvl, fc, prom in cands[: a.top]:
        cut = min(round(lvl * 0.7, 1), 5.0)
        q = 3.0 if fc < 300 else (4.0 if fc < 1200 else 6.0)
        print(f"{fc:>7.0f}Hz {lvl:>8.1f}dB {-cut:>8.1f}dB {q:>7.2f}")

    # 电源嗡声检查（50 Hz 及谐波）
    print("\n50 Hz 系列残差（>3 dB 说明有电源嗡声，该用 dehum 不该用 EQ）:")
    for h in (50, 100, 150, 200, 250, 300):
        i = int(np.argmin(np.abs(f - h)))
        print(f"  {h:>4} Hz  {med[i]:+.1f} dB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
