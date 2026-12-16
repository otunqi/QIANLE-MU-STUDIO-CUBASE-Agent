# -*- coding: utf-8 -*-
"""逐小节测量人声干声的响度起伏，给出音量包络补偿建议。
6/8 拍 @ 90 BPM -> 1 小节 = 2 秒。
"""
import sys
import numpy as np
import soundfile as sf

path = sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\Administrator\Desktop\红尘问道\Audio\红尘问道修音干声.wav"
BAR = 2.0
FLOOR = -60.0
STRENGTH = 0.6
LIMIT = 3.0

data, sr = sf.read(path, always_2d=True)
mono = data.mean(axis=1)
dur = len(mono) / sr
print("file=%s" % path)
print("sr=%d dur=%.1fs ch=%d bars=%.1f" % (sr, dur, data.shape[1], dur / BAR))

n = int(round(dur / BAR))
rms = np.full(n, FLOOR)
for i in range(n):
    seg = mono[int(i * BAR * sr):int((i + 1) * BAR * sr)]
    if len(seg) == 0:
        continue
    r = float(np.sqrt(np.mean(seg.astype(np.float64) ** 2)))
    rms[i] = 20.0 * np.log10(r + 1e-12)

active = rms > FLOOR
med = np.array([np.median(rms[max(0, i - 2):i + 3]) for i in range(n)])
dev = np.where(active, rms - med, 0.0)
gain = np.clip(-STRENGTH * dev, -LIMIT, LIMIT)
gain = np.where(active, gain, 0.0)

print("\n bar   rms     med      dev    corr")
for i in range(n):
    flag = "" if active[i] else "  (silent)"
    print("%4d  %6.1f  %6.1f  %+6.1f  %+6.1f%s" % (i + 1, rms[i], med[i], dev[i], gain[i], flag))

# 压缩成关键点：合并相邻同等补偿量的段落
pts = []
i = 0
while i < n:
    j = i
    while j + 1 < n and abs(gain[j + 1] - gain[i]) < 0.75:
        j += 1
    val = round(float(np.mean(gain[i:j + 1])), 2)
    pts.append((i + 1, val))
    i = j + 1

print("\ncompressed points (bar, dB offset):")
print(", ".join("[%d, %.1f]" % p for p in pts))
print("\nrange of correction: %.1f .. %.1f dB" % (gain.min(), gain.max()))