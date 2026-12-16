import wave, numpy as np, json, sys

V = r'C:\Users\Administrator\Desktop\红尘问道\红尘问道修音干声.wav'
w = wave.open(V)
sr = w.getframerate()
a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0

hop = 0.1
win = 0.15
n = int(len(a) / sr / hop)
rms = np.zeros(n)
for i in range(n):
    s = int(i * hop * sr); e = int((i * hop + win) * sr)
    seg = a[s:e]
    rms[i] = 20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-9)

db = rms.copy()
# local reference: rolling median over 4 s
k = 40
med = np.zeros(n)
for i in range(n):
    a0 = max(0, i - k); b0 = min(n, i + k)
    med[i] = np.median(db[a0:b0])

ex = db - med
# only compress where clearly above local norm, and vocal is actually sounding
comp = np.zeros(n)
for i in range(n):
    if db[i] > -45 and ex[i] > 1.5:
        comp[i] = min(3.0, ex[i] * 0.75)
# smooth
sm = comp.copy()
for _ in range(2):
    t = sm.copy()
    for i in range(1, n - 1):
        sm[i] = (t[i - 1] + 2 * t[i] + t[i + 1]) / 4.0

out = []
for i in range(n):
    out.append((round(i * hop, 2), int(i * hop / 2.0) + 1, round(float(db[i]), 1), round(float(med[i]), 1), round(float(sm[i]), 2)))

# summarize contiguous compressed regions
regs = []
i = 0
while i < n:
    if sm[i] > 0.3:
        j = i
        while j < n and sm[j] > 0.3:
            j += 1
        peak = max(sm[i:j])
        regs.append((out[i][0], out[j - 1][0], round(float(peak), 1)))
        i = j
    else:
        i += 1

print("regions=%d" % len(regs))
for r in regs:
    print("%.1f-%.1fs  -%.1fdB" % r)

json.dump(out, open(sys.argv[1], 'w'), ensure_ascii=False)
print("saved", sys.argv[1])