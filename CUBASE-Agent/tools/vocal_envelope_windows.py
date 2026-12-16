# -*- coding: utf-8 -*-
"""4 小节滑动窗口找人声的局部弱段/强段，只标记偏离超过阈值的窗口。"""
import sys
import numpy as np
import soundfile as sf

path = sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\Administrator\Desktop\红尘问道\Audio\红尘问道修音干声.wav"
WIN = 4          # 小节
BAR = 2.0
SING = -45.0
THRESH = 2.0

data, sr = sf.read(path, always_2d=True)
mono = data.mean(axis=1).astype(np.float64)
n = int(round(len(mono) / sr / BAR))

rms = np.full(n, -120.0)
for i in range(n):
    seg = mono[int(i * BAR * sr):int((i + 1) * BAR * sr)]
    if len(seg):
        rms[i] = 20.0 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-12)

# 滑动窗口（步进 1 小节），只在完全落在演唱区的窗口上统计
wins = []
for i in range(n - WIN + 1):
    chunk = rms[i:i + WIN]
    if (chunk > SING).sum() < WIN:      # 必须 4 小节都在唱
        continue
    seg = mono[int(i * BAR * sr):int((i + WIN) * BAR * sr)]
    wins.append((i + 1, i + WIN, 20.0 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-12)))

if not wins:
    print("no sustained window found")
    sys.exit(0)

vals = np.array([w[2] for w in wins])
med = float(np.median(vals))
print("windows=%d median=%.1f dBFS  min=%.1f  max=%.1f  spread=%.1f"
      % (len(wins), med, vals.min(), vals.max(), vals.max() - vals.min()))
print("\n bars      rms     dev    flag")
for a, b, v in wins:
    dev = v - med
    flag = "LOW" if dev < -THRESH else ("HIGH" if dev > THRESH else "")
    if flag:
        print("%3d-%-3d  %6.1f  %+6.1f  %s" % (a, b, v, dev, flag))

print("\nlow spots (need +dB):")
for a, b, v in wins:
    dev = v - med
    if dev < -THRESH:
        print("  bar %3d-%3d  %+5.1f dB" % (a, b, -dev))
print("high spots (need -dB):")
for a, b, v in wins:
    dev = v - med
    if dev > THRESH:
        print("  bar %3d-%3d  %+5.1f dB" % (a, b, -dev))