import wave, numpy as np

V = r'C:\Users\Administrator\Desktop\红尘问道\红尘问道修音干声.wav'
B = r'C:\Users\Administrator\Desktop\红尘问道\《红尘问道》速度90节拍68.wav'

def load(p):
    w = wave.open(p)
    sr = w.getframerate(); ch = w.getnchannels(); sw = w.getsampwidth()
    raw = w.readframes(w.getnframes())
    if sw == 2:
        a = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sw == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)
        a = (b[:, 0].astype(np.int32) | (b[:, 1].astype(np.int32) << 8) | (b[:, 2].astype(np.int32) << 16))
        a = np.where(a >= 8388608, a - 16777216, a).astype(np.float32) / 8388608.0
    else:
        a = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    return a, sr

v, sv = load(V)
b, sb = load(B)
print("vocal %.1fs  backing %.1fs" % (len(v) / sv, len(b) / sb))

win = 1.0
n = int(min(len(v) / sv, len(b) / sb) / win)
rows = []
for i in range(n):
    t0 = i * win
    va = v[int(t0 * sv):int((t0 + win) * sv)]
    ba = b[int(t0 * sb):int((t0 + win) * sb)]
    vr = 20 * np.log10(np.sqrt(np.mean(va ** 2)) + 1e-9)
    br = 20 * np.log10(np.sqrt(np.mean(ba ** 2)) + 1e-9)
    rows.append((i, t0, vr, br))

# 2 s per bar at 120 BPM
bars = {}
for i, t0, vr, br in rows:
    bar = int(t0 / 2.0) + 1
    bars.setdefault(bar, []).append((vr, br))

print("bar vocal backing delta")
for bar in sorted(bars):
    seg = bars[bar]
    vs = [x[0] for x in seg if x[0] > -55]
    bs = [x[1] for x in seg if x[1] > -55]
    if not vs or not bs:
        continue
    vv = np.mean(vs); bb = np.mean(bs)
    print("%d %.1f %.1f %.1f %s" % (bar, vv, bb, vv - bb, "SING" if vv > -40 else ""))