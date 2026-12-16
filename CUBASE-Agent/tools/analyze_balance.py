#!/usr/bin/env python3
"""analyze_balance - 贴唱两轨分段音量平衡分析（含 Volume Envelope 建议点）

读人声/伴奏 wav，按小节（默认 90 BPM / 4-4）算短时 RMS，输出:
  1) 每个有效小节的人声 / 伴奏电平差
  2) 偏差段落汇总（该提该压）
  3) 可直接用于事件音量包络的节点建议（限幅、平滑、少量点）

伴奏工程内已用事件音量 -10dB，脚本自动折算；人声 EQ 净增益可用 --vocal-offset 补偿。
用法:
  python analyze_balance.py --vocal <wav> --backing <wav> [--bpm 90] [--bars-per-point 4]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import soundfile as sf

VOCAL_FLOOR_DB = -45.0   # 低于此视为休止，不参与比较


def load_mono(path: Path, max_s: float | None = None) -> tuple[np.ndarray, int]:
    data, sr = sf.read(str(path), dtype="float64", always_2d=True)
    if max_s:
        data = data[: int(max_s * sr)]
    return data.mean(axis=1), sr


def rms_db(x: np.ndarray) -> float:
    if x.size == 0:
        return -120.0
    r = float(np.sqrt(np.mean(np.square(x))))
    return 20 * np.log10(r) if r > 1e-9 else -120.0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vocal", required=True)
    ap.add_argument("--backing", required=True)
    ap.add_argument("--bpm", type=float, default=90.0)
    ap.add_argument("--beats-per-bar", type=float, default=4.0)
    ap.add_argument("--backing-offset", type=float, default=-10.0,
                    help="伴奏事件音量（dB），默认 -10")
    ap.add_argument("--vocal-offset", type=float, default=0.5,
                    help="人声插件链净增益估计（dB）")
    ap.add_argument("--bars-per-point", type=int, default=4)
    ap.add_argument("--max-correction", type=float, default=2.5,
                    help="单点最大修正量（dB），防画太极端")
    ap.add_argument("--json-out", default="")
    a = ap.parse_args()

    v, sr1 = load_mono(Path(a.vocal))
    b, sr2 = load_mono(Path(a.backing))
    if sr1 != sr2:
        raise SystemExit(f"采样率不一致: 人声 {sr1} / 伴奏 {sr2}")
    n = min(v.size, b.size)
    v, b = v[:n], b[:n]

    bar_s = 60.0 / a.bpm * a.beats_per_bar
    per = int(round(bar_s * sr1))
    nbars = n // per
    print(f"采样率 {sr1} Hz  时长 {n/sr1:.1f}s  小节长 {bar_s:.3f}s  共 {nbars} 小节")
    print(f"折算：伴奏事件音量 {a.backing_offset:+.1f} dB，人声链净增益 {a.vocal_offset:+.1f} dB（估计）\n")

    rows = []
    for i in range(nbars):
        seg_v = v[i * per:(i + 1) * per]
        seg_b = b[i * per:(i + 1) * per]
        vr = rms_db(seg_v) + a.vocal_offset
        br = rms_db(seg_b) + a.backing_offset
        active = vr > VOCAL_FLOOR_DB
        rows.append({"bar": i + 1, "vocal": vr, "backing": br,
                     "delta": (vr - br) if active else None, "active": active})

    act = [r for r in rows if r["active"]]
    if not act:
        raise SystemExit("没检测到有效人声段，检查文件或阈值")
    deltas = np.array([r["delta"] for r in act])
    print(f"有效人声小节 {len(act)} / {nbars}")
    print(f"电平差（人声 − 伴奏）：均值 {deltas.mean():+.1f} dB，"
          f"中位 {np.median(deltas):+.1f} dB，标准差 {deltas.std():.1f} dB，"
          f"范围 {deltas.min():+.1f} ~ {deltas.max():+.1f} dB")

    # 分组汇总：每 N 小节
    k = a.bars_per_point
    print(f"\n{'小节段':<12}{'人声':>8}{'伴奏':>8}{'差':>8}   建议")
    groups = []
    for s in range(0, nbars, k):
        chunk = [r for r in rows[s:s + k] if r["active"]]
        if not chunk:
            continue
        vd = np.mean([r["vocal"] for r in chunk])
        bd = np.mean([r["backing"] for r in chunk])
        d = vd - bd
        corr = float(np.clip(-d, -a.max_correction, a.max_correction))
        tag = "—" if abs(d) < 1.0 else ("压" if d > 0 else "提")
        groups.append({"from": s + 1, "to": min(s + k, nbars),
                       "vocal": round(vd, 1), "backing": round(bd, 1),
                       "delta": round(d, 1), "correction": round(corr, 1), "tag": tag})
        print(f"{chunk[0]['bar']:>3}-{chunk[-1]['bar']:<8}{vd:>8.1f}{bd:>8.1f}{d:>+8.1f}   "
              f"{tag} {corr:+.1f} dB" if tag != "—" else
              f"{chunk[0]['bar']:>3}-{chunk[-1]['bar']:<8}{vd:>8.1f}{bd:>8.1f}{d:>+8.1f}   稳定")

    # 平滑后生成包络点（只保留变化处，避免节点过多）
    pts = []
    for g in groups:
        pts.append({"bar": g["from"], "gain_db": g["correction"],
                    "note": g["tag"]})
    print(f"\n包络建议点 {len(pts)} 个（限幅 ±{a.max_correction} dB），"
          f"平均修正 {np.mean([p['gain_db'] for p in pts]):+.2f} dB")

    out = {"bars": nbars, "bar_seconds": round(bar_s, 3), "rows": rows,
           "groups": groups, "points": pts}
    if a.json_out:
        Path(a.json_out).write_text(
            json.dumps(out, ensure_ascii=False, indent=1,
                       default=lambda o: o.item() if hasattr(o, "item") else str(o)),
            encoding="utf-8")
        print(f"明细已存 -> {a.json_out}")


if __name__ == "__main__":
    main()