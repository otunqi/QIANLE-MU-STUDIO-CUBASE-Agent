# -*- coding: utf-8 -*-
"""对比 BitForge PM 渲染出的鼓音色 与 NOSI-DUR 原样例的声学特征"""
import os
import glob
import numpy as np
import soundfile as sf

REF_DIR = r"C:\Users\Administrator\Desktop\Agent\CUBASE-Agent\参考样例"
TEST_DIR = os.path.join(REF_DIR, "BF测试")
BANDS = [(20, 80), (80, 150), (150, 400), (400, 1200), (1200, 3000), (3000, 8000), (8000, 20000)]
NAMES = ["sub", "低", "低中", "中", "中高", "高", "空气"]


def load_mono(p):
    d, sr = sf.read(p)
    if d.ndim > 1:
        d = d.mean(1)
    d = d.astype(np.float64)
    return d / (np.abs(d).max() + 1e-12), sr


def first_hit(x, sr, thresh=0.06, pre=0.005):
    """找第一个明显起音"""
    k = int(0.002 * sr)
    env = np.abs(np.convolve(x, np.ones(k) / k, mode="same"))
    idx = np.where(env > thresh)[0]
    if not len(idx):
        idx = np.where(env > env.max() * 0.3)[0]
    n0 = max(0, int(idx[0] - pre * sr))
    return n0


def feats(seg, sr):
    w = np.hanning(len(seg))
    S = np.abs(np.fft.rfft(seg * w))
    fr = np.fft.rfftfreq(len(seg), 1 / sr)
    tot = (S ** 2).sum() + 1e-20
    bands = []
    for lo, hi in BANDS:
        m = (fr >= lo) & (fr < hi)
        bands.append(float((S[m] ** 2).sum() / tot))
    cent = float((S * fr).sum() / (S.sum() + 1e-20))
    m50 = fr > 50
    flat = float(np.exp(np.log(S[m50] + 1e-20).mean()) / (S[m50].mean() + 1e-20))
    # 衰减
    env = np.abs(seg)
    k = int(0.003 * sr)
    env = np.convolve(env, np.ones(k) / k, mode="same")
    step = int(0.02 * sr)
    blocks = [float(np.sqrt((env[i:i + step] ** 2).mean())) for i in range(0, max(step, len(env) - step), step)]
    t20 = None
    if blocks and blocks[0] > 0:
        for i, b in enumerate(blocks):
            if 20 * np.log10(b / blocks[0] + 1e-9) < -20:
                t20 = i * 20
                break
    # 谱峰
    db = 20 * np.log10(S / S.max() + 1e-12)
    from scipy import signal as sg
    pk = sg.find_peaks(S, height=S.max() * 0.08, distance=max(1, int(40 / (sr / len(seg)))))[0]
    top = pk[np.argsort(S[pk])[::-1]][:6]
    peaks = sorted(float(fr[i]) for i in top)
    return dict(bands=bands, cent=cent, flat=flat, t20=t20 or 999, peaks=peaks)


def show(tag, f):
    print(f"  {tag}: 质心={f['cent']:.0f}Hz 平坦={f['flat']:.2f} 衰减-20dB={f['t20']}ms")
    print("      " + " ".join(f"{n}{b*100:.0f}%" for n, b in zip(NAMES, f["bands"])))
    print("      谱峰: " + ", ".join(f"{p:.0f}" for p in f["peaks"]))


refs = {}
for p in glob.glob(os.path.join(REF_DIR, "NOSI_*.wav")):
    x, sr = load_mono(p)
    refs[os.path.basename(p)[:-4]] = feats(x, sr)

print("=== 原样例（NOSI-DUR）===")
for k, v in refs.items():
    show(k, v)

print("\n=== BitForge PM 渲染 ===")
tests = {}
for p in sorted(glob.glob(os.path.join(TEST_DIR, "*.wav"))):
    x, sr = load_mono(p)
    n0 = first_hit(x, sr)
    seg = x[n0: n0 + int(0.35 * sr)]
    f = feats(seg, sr)
    tests[os.path.basename(p)[:-4]] = f
    show(os.path.basename(p)[:-4], f)

# 相似度：频段能量向量的余弦距离
def dist(a, b):
    va, vb = np.array(a["bands"]), np.array(b["bands"])
    cos = float(va @ vb / (np.linalg.norm(va) * np.linalg.norm(vb) + 1e-12))
    dc = abs(np.log2((a["cent"] + 1) / (b["cent"] + 1)))
    return cos, dc

if tests and refs:
    print("\n=== 匹配度（余弦越近 1 越好，质心差以八度计越小越好）===")
    for tk, tv in tests.items():
        for rk, rv in refs.items():
            cos, dc = dist(tv, rv)
            print(f"  {tk:12s} vs {rk:12s}  余弦={cos:.4f}  质心差={dc:.2f} oct  "
                  f"衰减 {tv['t20']}ms/{rv['t20']}ms")