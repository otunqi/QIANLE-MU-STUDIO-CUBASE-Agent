import json, sys

src = json.load(open(sys.argv[1]))
S = float(sys.argv[2]); E = float(sys.argv[3]); y0 = int(sys.argv[4]); out = sys.argv[5]
x0 = 710.0; x1 = 1340.0

def X(bar):
    return int(round(x0 + (bar - S) * (x1 - x0) / (E - S)))

# build per-frame comp in bar units
frames = [(bar / 2.0 + 0.0, sm) for (t, bar, db, med, sm) in []]
pts = []
# reconstruct series
series = []
for t, bar, db, med, sm in src:
    series.append((t, sm))

def comp_at(t):
    for i in range(len(series) - 1):
        if series[i][0] <= t < series[i + 1][0]:
            return series[i][1]
    return 0.0

# find regions inside segment window
tS = (S - 1) * 2.0
tE = (E - 1) * 2.0
regs = []
i = 0
n = len(series)
while i < n:
    if series[i][1] > 0.3 and tS <= series[i][0] <= tE:
        j = i
        while j < n and series[j][1] > 0.3:
            j += 1
        a = series[i][0]; b = series[j - 1][0]
        peak = max(s for _, s in series[i:j])
        regs.append((a, b, peak))
        i = j
    else:
        i += 1

pts.append({"x": X(S), "y": y0})
for a, b, pk in regs:
    ba = a / 2.0 + 1; bb = b / 2.0 + 1
    xa = X(ba); xb = X(bb); xm = (xa + xb) // 2
    pre = max(710, xa - 8)
    if pre > pts[-1]["x"] + 4:
        pts.append({"x": pre, "y": y0})
    pts.append({"x": max(711, xa), "y": y0})
    pts.append({"x": xm, "y": int(round(y0 + pk * 15))})
    pts.append({"x": xb, "y": y0})
    nxt = min(1340, xb + 8)
    pts.append({"x": nxt, "y": y0})
pts.append({"x": X(E), "y": y0})

# dedupe by x
clean = []
for p in pts:
    if clean and p["x"] <= clean[-1]["x"]:
        continue
    clean.append(p)
json.dump(clean, open(out, 'w'), separators=(',', ':'))
print("regions=%d pts=%d" % (len(regs), len(clean)))
for a, b, pk in regs:
    print("  %.1f-%.1f bar %.1f-%.1f x %d-%d -%.1fdB" % (a, b, a / 2 + 1, b / 2 + 1, X(a / 2 + 1), X(b / 2 + 1), pk))