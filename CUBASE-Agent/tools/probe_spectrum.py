"""Fine spectrum probe: 1/12-octave average + peak/valley detection."""
from __future__ import annotations

import sys
import numpy as np
import soundfile as sf

def db(x):
    return 10 * np.log10(np.maximum(x, 1e-20))

def main(path):
    data, sr = sf.read(path, dtype="float64", always_2d=True)
    mono = data.mean(axis=1)
    n = len(mono)
    win = np.hanning(8192)
    nfft = 8192
    acc = np.zeros(nfft // 2 + 1)
    cnt = 0
    step = nfft // 2
    for i in range(0, n - nfft, step):
        seg = mono[i:i + nfft] * win
        acc += np.abs(np.fft.rfft(seg)) ** 2
        cnt += 1
    acc /= max(cnt, 1)
    freqs = np.fft.rfftfreq(nfft, 1 / sr)

    print(f"frames {cnt}, {sr} Hz, {n/sr:.1f} s")

    # 1/12 octave bands from 40 Hz to 16 kHz
    centres = []
    f = 40.0
    while f <= 16000:
        centres.append(f)
        f *= 2 ** (1 / 12)

    rows = []
    for c in centres:
        lo = c * 2 ** (-1 / 24)
        hi = c * 2 ** (1 / 24)
        m = (freqs >= lo) & (freqs < hi)
        if not m.any():
            continue
        p = acc[m].mean()
        rows.append((c, db(p)))

    if not rows:
        return
    vals = np.array([v for _, v in rows])
    top = vals.max()
    rel = vals - top

    print(f"{'Hz':>8} {'rel dB':>8}  bar")
    print("-" * 60)
    for (c, v), r in zip(rows, rel):
        bar = "#" * max(0, int(round((r + 60) / 2)))
        mark = ""
        if c < 250 and r > -6:
            mark = "  <-- LOW BOOST"
        if c > 3000 and r < -40:
            mark = "  <-- EMPTY"
        print(f"{c:8.0f} {r:8.1f}  {bar}{mark}")

    # find the strongest peak below 300 Hz and the deepest dip above 1 kHz
    low = [(c, r) for (c, _), r in zip(rows, rel) if c <= 300]
    if low:
        c, r = max(low, key=lambda x: x[1])
        print(f"\nlow-end peak   {c:.0f} Hz  ({r:+.1f} dB rel)")
    high = [(c, r) for (c, _), r in zip(rows, rel) if 1000 <= c <= 8000]
    if high:
        c, r = min(high, key=lambda x: x[1])
        print(f"mid dip        {c:.0f} Hz  ({r:+.1f} dB rel)")
    hi2 = [(c, r) for (c, _), r in zip(rows, rel) if c >= 4000]
    if hi2:
        print(f"above 4 kHz    mean {np.mean([r for _, r in hi2]):+.1f} dB rel to low peak")

    # octave energy shares for reference
    print("\noctave shares:")
    for lo, hi, name in [(20, 60, "sub 20-60"), (60, 120, "60-120"), (120, 250, "120-250"),
                         (250, 500, "250-500"), (500, 1000, "0.5-1k"), (1000, 2000, "1-2k"),
                         (2000, 4000, "2-4k"), (4000, 8000, "4-8k"), (8000, 20000, "8-20k")]:
        m = (freqs >= lo) & (freqs < hi)
        p = acc[m].sum()
        tot = acc[(freqs >= 20) & (freqs < 20000)].sum()
        print(f"  {name:<12} {p/tot*100:5.1f}%  {db(p/tot):6.1f} dB")

if __name__ == "__main__":
    main(sys.argv[1])