# -*- coding: utf-8 -*-
"""按演唱段（乐句组）测量人声响度，给出段落级包络补偿建议。
6/8 拍 @ 90 BPM -> 1 小节 = 2 秒。
"""
import sys
import numpy as np
import soundfile as sf

path = sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\Administrator\Desktop\红尘问道\Audio\红尘问道修音干声.wav"
BAR = 2.0
SING = -45.0      # 小节 RMS 高于此值算在唱
GAP = 1           # 允许中间空 1 小节仍算同一段
STRENGTH = 0.6
LIMIT = 3.5

data, sr = sf.read(path, always_2d=True)
mono = data.mean(axis=1).astype(np.float64)
dur = len(mono) / sr
n = int(round(dur / BAR))

rms = np.full(n, -120.0)
for i in range(n):
    seg = mono[int(i * BAR * sr):int((i + 1) * BAR * sr)]
    if len(seg):
        rms[i] = 20.0 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-12)

active = rms > SING

# 分组成演唱段
segs = []
i = 0
while i < n:
    if not active[i]:
        i += 1
        continue
    j = i
    while j + 1 < n and (active[j + 1] or (j + 2 < n and active[j + 2] and (j + 1) - j <= GAP)):
        j += 1
    segs.append((i + 1, j + 1))
    i = j + 1

# 每段用能量平均（不是 dB 平均）
seg_db = []
for a, b in segs:
    chunks = [mono[int((k - 1) * BAR * sr):int(k * BAR * sr)] for k in range(a, b + 1)]
    cat = np.concatenate([c for c in chunks if len(c)])
    seg_db.append(20.0 * np.log10(np.sqrt(np.mean(cat ** 2)) + 1e-12) if len(cat) else -120.0)

med = float(np.median(seg_db))
print("file=%s" % path)
print("bars=%d  segments=%d  median segment loudness=%.1f dBFS" % (n, len(segs), med))
print("\n seg  bars        rms    dev    corr")
corr = []
for k, ((a, b), v) in enumerate(zip(segs, seg_db)):
    dev = v - med
    c = float(np.clip(-STRENGTH * dev, -LIMIT, LIMIT))
    corr.append(c)
    print("%3d  %3d-%-3d  %6.1f  %+6.1f  %+6.1f" % (k + 1, a, b, v, dev, c))

print("\npoints (bar, dB offset) — each segment's midpoint:")
pts = []
for (a, b), c in zip(segs, corr):
    pts.append("[%d, %.1f]" % ((a + b) // 2, c))
print(", ".join(pts))
print("\nspread: %.1f .. %.1f dB" % (min(seg_db), max(seg_db)))