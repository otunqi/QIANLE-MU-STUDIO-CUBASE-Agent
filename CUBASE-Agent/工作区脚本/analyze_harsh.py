import numpy as np
from scipy.io import wavfile
from scipy import signal

path = r"C:\Users\Administrator\Desktop\红尘问道\红尘问道修音干声.wav"
fs, x = wavfile.read(path)
if x.ndim > 1:
    x = x.mean(axis=1)
x = x.astype(np.float64) / 32768.0
print("fs=%d  dur=%.2fs  peak=%.3f" % (fs, len(x) / fs, np.max(np.abs(x))))


def spec(seg):
    n = min(8192, len(seg))
    f, P = signal.welch(seg, fs, nperseg=n, noverlap=n // 2)
    return f, 10 * np.log10(P + 1e-20)


def peaks(seg, lo=1500, hi=6000, top=6):
    f, db = spec(seg)
    m = (f >= lo) & (f <= hi)
    ff, dd = f[m], db[m]
    # 局部极大
    idx = [i for i in range(1, len(dd) - 1) if dd[i] > dd[i - 1] and dd[i] >= dd[i + 1]]
    idx.sort(key=lambda i: -dd[i])
    ref = np.median(dd)
    out = [(ff[i], dd[i], dd[i] - ref) for i in idx[:top]]
    return out


print("\n=== 频谱峰值（相对该段中值突出度） ===")
for t0, t1, name in [(43.8, 45.2, "44-45s"), (67.5, 69.0, "1:08")]:
    a, b = int(t0 * fs), int(t1 * fs)
    seg = x[a:b]
    print("\n[%s]  段 RMS = %.1f dBFS" % (name, 20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-9)))
    for fr, d, r in peaks(seg):
        print("   %6.0f Hz   %7.1f dB   突出 %+5.1f dB" % (fr, d, r))

# 逐帧：2.5-4k 相对 1-2k 的能量比，找最刺的时刻
print("\n=== 逐帧 2.5-4k 相对 1-2k 的突出度 ===")
frame, hop = int(0.05 * fs), int(0.025 * fs)
for t0, t1, name in [(43.5, 45.5, "44-45s"), (67.0, 69.5, "1:08")]:
    rows = []
    for i in range(int(t0 * fs), int(t1 * fs) - frame, hop):
        seg = x[i:i + frame]
        if np.sqrt(np.mean(seg ** 2)) < 1e-4:
            continue
        f, db = spec(seg)
        def band(lo, hi):
            m = (f >= lo) & (f < hi)
            return 10 * np.log10(np.mean(10 ** (db[m] / 10)) + 1e-20)
        ratio = band(2500, 4000) - band(1000, 2000)
        rows.append((i / fs, ratio, band(2500, 4000)))
    rows.sort(key=lambda r: -r[1])
    print("\n[%s] 最刺帧 top6：" % name)
    for t, r, e in rows[:6]:
        print("   %.2fs  2.5-4k比1-2k 高 %+5.1f dB   (该带 %.1f dB)" % (t, r, e))