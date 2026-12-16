import sys, json
import numpy as np, soundfile as sf

wav = r'C:\Users\Administrator\Desktop\红尘问道\红尘问道修音干声.wav'
x0, x1 = 754.0, 1848.0
t0, t1 = 30.0, 38.0          # project bar16..bar20 at 120BPM
y0 = 460.0                   # 0 dB reference line (event vertical middle)
pxdb = 25.0                  # pixels per dB

data, sr = sf.read(wav, dtype='float32')
if data.ndim > 1:
    data = data.mean(axis=1)
seg = data[int(t0*sr):int(t1*sr)]
hop = int(0.05*sr)
win = int(0.15*sr)
n = max(0, (len(seg)-win)//hop)
rms = np.array([np.sqrt(np.mean(seg[i*hop:i*hop+win]**2)+1e-12) for i in range(n)])
db = 20*np.log10(rms)

inb = db > -45
ref = float(np.percentile(db[inb], 60)) if inb.any() else -20.0
excess = db - ref
comp = np.where((excess > 0.3) & inb, np.minimum(2.0, (excess-0.3)*1.0), 0.0)
ker = np.ones(9)/9.0
comp = np.convolve(comp, ker, mode='same')
comp = np.clip(np.round(comp, 2), 0, 1.5)

step = 3                     # sample every 0.15 s
pts = []
pts.append({'x': x0, 'y': y0})
for i in range(0, n, step):
    t = t0 + i*hop/sr
    x = x0 + (t-t0)/(t1-t0)*(x1-x0)
    y = y0 + float(comp[i])*pxdb
    pts.append({'x': round(x,1), 'y': round(y,1)})
pts.append({'x': x1, 'y': y0})

json.dump(pts, open(sys.argv[1],'w'))
print('points=%d  max_comp=%.2f  max_y=%.0f' % (len(pts), comp.max(), max(p['y'] for p in pts)))
inb = (db > -45)
if inb.any():
    print('vocal db mean=%.1f p10=%.1f p90=%.1f' % (db[inb].mean(), np.percentile(db[inb],10), np.percentile(db[inb],90)))