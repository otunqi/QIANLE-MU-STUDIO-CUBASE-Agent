"""Segment-level analysis for MixAgent / Cubase mixdown checks."""
from __future__ import annotations

import sys
import numpy as np
import soundfile as sf
from scipy import signal

BANDS = [20, 25, 31.5, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500,
         630, 800, 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000,
         10000, 12500, 16000, 20000]
LABELS = ["20", "25", "31", "40", "50", "63", "80", "100", "125", "160", "200",
          "250", "315", "400", "500", "630", "800", "1k", "1.3k", "1.6k", "2k",
          "2.5k", "3.2k", "4k", "5k", "6.3k", "8k", "10k", "13k", "16k", "20k"]


def k_weight(sr):
    """Two-stage K-weighting (BS.1770) as biquads."""
    f0, Q, gain_db = 1681.974450955533, 0.7071752369554196, 3.999843853973347
    A = 10 ** (gain_db / 40)
    w0 = 2 * np.pi * f0 / sr
    alpha = np.sin(w0) / (2 * Q)
    cw = np.cos(w0)
    sa = 2 * np.sqrt(A) * alpha
    b = np.array([A * ((A + 1) + (A - 1) * cw + sa),
                  -2 * A * ((A - 1) + (A + 1) * cw),
                  A * ((A + 1) + (A - 1) * cw - sa)])
    a = np.array([(A + 1) - (A - 1) * cw + sa,
                  2 * ((A - 1) - (A + 1) * cw),
                  (A + 1) - (A - 1) * cw - sa])
    shelf = (b / a[0], a / a[0])

    f0, Q = 38.13547087602444, 0.5003270373238773
    w0 = 2 * np.pi * f0 / sr
    alpha = np.sin(w0) / (2 * Q)
    cw = np.cos(w0)
    b = np.array([(1 + cw) / 2, -(1 + cw), (1 + cw) / 2])
    a = np.array([1 + alpha, -2 * cw, 1 - alpha])
    hp = (b / a[0], a / a[0])
    return shelf, hp


def lufs_from_power(p):
    return -0.691 + 10 * np.log10(np.maximum(p, 1e-20))


def db(x):
    return 20 * np.log10(np.maximum(np.abs(x), 1e-9))


def main(path: str) -> None:
    data, sr = sf.read(path, dtype="float64", always_2d=True)
    n, ch = data.shape
    mono = data.mean(axis=1) if ch > 1 else data[:, 0]
    print(f"file      {path}")
    print(f"format    {sr} Hz / {ch} ch / {n/sr:.1f} s")

    shelf, hp = k_weight(sr)
    kw = signal.lfilter(*hp, signal.lfilter(*shelf, mono))

    # ---- integrated loudness with gating ----
    blk = int(0.4 * sr)
    nb = n // blk
    pw = np.array([np.mean(kw[i*blk:(i+1)*blk] ** 2) for i in range(nb)])
    lu = lufs_from_power(pw)
    g1 = lu > -70
    if g1.any():
        rel = lufs_from_power(np.mean(pw[g1])) - 10
        keep = g1 & (lu > rel)
        integrated = lufs_from_power(np.mean(pw[keep]))
    else:
        integrated = -70.0

    short = np.array([lufs_from_power(np.mean(pw[max(0, i-7):i+1])) for i in range(nb)])
    st = short[short > -70]
    lra = (np.percentile(st, 95) - np.percentile(st, 10)) if st.size else 0.0

    print(f"integrated {integrated:.1f} LUFS    LRA {lra:.1f} LU")
    print()

    # ---- per-segment table ----
    seg = 8.0
    seg_n = int(seg * sr)
    print(f"{'time':>9} {'RMS':>7} {'LUFS':>7} {'Crest':>6} {'Cent':>7} "
          f"{'low%':>5} {'mid%':>5} {'hi%':>5} {'W':>5}  note")
    print("-" * 78)

    rows = []
    win = np.hanning(4096)
    for s0 in range(0, n - seg_n // 2, seg_n):
        chunk = mono[s0:s0 + seg_n]
        if len(chunk) < sr:
            break
        rms = np.sqrt(np.mean(chunk ** 2))
        if rms < 1e-6:
            print(f"{s0/sr:8.1f}s {'-inf':>7}   silent")
            rows.append(dict(t=s0/sr, rms=-120, low=0, mid=0, high=0, cent=0))
            continue
        peak = np.max(np.abs(chunk))
        crest = db(peak) - db(rms)

        # spectrum: average of hanning-windowed 4096 frames
        acc = np.zeros(2049)
        cnt = 0
        for i in range(0, len(chunk) - 4096, 4096):
            spec = np.abs(np.fft.rfft(chunk[i:i+4096] * win))
            acc += spec ** 2
            cnt += 1
        acc /= max(1, cnt)
        freqs = np.fft.rfftfreq(4096, 1 / sr)
        p = acc
        cent = np.sum(freqs * p) / max(np.sum(p), 1e-20)

        def band_power(lo, hi):
            m = (freqs >= lo) & (freqs <= hi)
            return np.sum(p[m])

        plo = band_power(20, 200)
        pmid = band_power(200, 2000)
        phi = band_power(2000, 20000)
        tot = max(plo + pmid + phi, 1e-20)

        # stereo width
        if ch > 1:
            l = data[s0:s0+seg_n, 0]
            r = data[s0:s0+seg_n, 1]
            mid = (l + r) / 2
            side = (l - r) / 2
            w = np.sqrt(np.mean(side ** 2)) / max(np.sqrt(np.mean(mid ** 2)), 1e-9)
        else:
            w = 0.0

        note = []
        if plo / tot > 0.55:
            note.append("low-heavy")
        if phi / tot < 0.02:
            note.append("dull")
        if crest < 6:
            note.append("squashed")

        print(f"{s0/sr:8.1f}s {db(rms):7.1f} {lu[s0//blk] if s0//blk < len(lu) else 0:7.1f} "
              f"{crest:6.1f} {cent:7.0f} {plo/tot*100:5.1f} {pmid/tot*100:5.1f} "
              f"{phi/tot*100:5.1f} {w:5.2f}  {', '.join(note)}")
        rows.append(dict(t=s0/sr, rms=db(rms), low=plo/tot, mid=pmid/tot,
                         high=phi/tot, cent=cent, crest=crest, w=w))

    # ---- summary ----
    if rows:
        rmsv = np.array([r["rms"] for r in rows if r["rms"] > -100])
        print()
        print("== summary ==")
        print(f"segment RMS spread      {rmsv.max() - rmsv.min():.1f} dB "
              f"(min {rmsv.min():.1f} / max {rmsv.max():.1f})")
        lows = np.array([r["low"] for r in rows])
        highs = np.array([r["high"] for r in rows])
        cents = np.array([r["cent"] for r in rows if r["cent"] > 0])
        ws = np.array([r["w"] for r in rows])
        print(f"low share     mean {lows.mean()*100:.1f}%   max {lows.max()*100:.1f}%")
        print(f"high share    mean {highs.mean()*100:.1f}%   min {highs.min()*100:.1f}%")
        print(f"centroid      mean {cents.mean():.0f} Hz   min {cents.min():.0f}   max {cents.max():.0f}")
        print(f"width         mean {ws.mean():.2f}   max {ws.max():.2f}")


if __name__ == "__main__":
    main(sys.argv[1])