"""对比两个人声文件的 1/3 倍频程谱形（归一化到 200 Hz-2 kHz 的平均能量）。

用法:
    python spectrum_compare.py A.wav B.wav
"""
import sys
import numpy as np
import soundfile as sf
from scipy.signal import welch

BANDS = [
    ("2.0k", 1778, 2240), ("2.5k", 2240, 2820), ("3.15k", 2820, 3550),
    ("4.0k", 3550, 4470), ("5.0k", 4470, 5620), ("6.3k", 5620, 7080),
    ("8.0k", 7080, 8910), ("10k", 8910, 11200), ("12.5k", 11200, 14100),
    ("16k", 14100, 17780),
]


def spectrum(path):
    data, sr = sf.read(path, always_2d=True)
    mono = data.mean(axis=1)
    freqs, psd = welch(mono, fs=sr, nperseg=8192)
    band_db = {}
    for name, lo, hi in BANDS:
        sel = (freqs >= lo) & (freqs < hi)
        band_db[name] = 10 * np.log10(np.mean(psd[sel]) + 1e-20)
    ref = (freqs >= 200) & (freqs < 2000)
    ref_db = 10 * np.log10(np.mean(psd[ref]) + 1e-20)
    return {name: band_db[name] - ref_db for name in band_db}


def main() -> int:
    a, b = sys.argv[1], sys.argv[2]
    sa, sb = spectrum(a), spectrum(b)
    print(f"{'频段':>6} {'A(前)':>8} {'B(后)':>8} {'变化':>8}  dB(相对 200-2k)")
    for name, _, _ in BANDS:
        print(f"{name:>6} {sa[name]:8.2f} {sb[name]:8.2f} {sb[name] - sa[name]:+8.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
