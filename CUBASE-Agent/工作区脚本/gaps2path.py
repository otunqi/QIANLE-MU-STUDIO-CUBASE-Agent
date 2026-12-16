import sys, wave, json
import numpy as np

wav = r'C:\Users\Administrator\Desktop\红尘问道\红尘问道修音干声.wav'
w = wave.open(wav)
sr = w.getframerate()
data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0

x0 = int(sys.argv[1]); x1 = int(sys.argv[2])
t0 = float(sys.argv[3]); pps = float(sys.argv[4])
gap_db = float(sys.argv[5]); seg_db = float(sys.argv[6])
seg_from = float(sys.argv[7]); seg_to = float(sys.argv[8]); outp = sys.argv[9]

step = 4
xs = list(range(x0, x1 + 1, step))
# frame rms curve
db = []
for x in xs:
    t = t0 + (x - x0) / pps
    a = int(max(0, t * sr)); b = int(min(len(data), (t + 0.02) * sr))
    if b <= a:
        db.append(-120.0); continue
    seg = data[a:b]
    r = float(np.sqrt(np.mean(seg ** 2)) + 1e-9)
    db.append(20 * np.log10(r))

db = np.array(db)
# noise floor reference: 10th percentile; loud level: 90th
floor = float(np.percentile(db, 8))
loud = float(np.percentile(db, 92))
thr = floor + (loud - floor) * 0.25

total = np.zeros(len(xs))
for i, x in enumerate(xs):
    xx = x
    v = 0.0
    if seg_from <= xx <= seg_to:
        c = (seg_from + seg_to) / 2.0
        half = (seg_to - seg_from) / 2.0
        ratio = (xx - c) / half
        shape = 1.0 - ratio * ratio
        if shape > 0:
            v += seg_db * shape
    if db[i] < thr:
        # deeper dip when very quiet (pure breath / click)
        depth = 1.0
        if db[i] < floor + (loud - floor) * 0.08:
            depth = 1.0
        else:
            depth = 0.55
        v += gap_db * depth
    total[i] = min(v, 3.2)

# light smoothing only in gap regions to avoid steps
sm = total.copy()
for i in range(1, len(total) - 1):
    if total[i] > 0:
        sm[i] = (total[i - 1] + total[i] * 2 + total[i + 1]) / 4.0
sm[0] = 0.0; sm[-1] = 0.0

yzero = 461
pts = [{"x": xs[i], "y": int(round(yzero + sm[i] * 15.0))} for i in range(len(xs))]
json.dump(pts, open(outp, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))

gaps = [xs[i] for i in range(len(xs)) if db[i] < thr]
print("floor=%.1f loud=%.1f thr=%.1f maxDb=%.2f pts=%d" % (floor, loud, thr, float(sm.max()), len(pts)))
print("gapcols=%d  first10=%s" % (len(gaps), gaps[:10]))
show = ' '.join("x=%d/%.1f" % (xs[i], sm[i]) for i in range(0, len(xs), 10))
print(show)