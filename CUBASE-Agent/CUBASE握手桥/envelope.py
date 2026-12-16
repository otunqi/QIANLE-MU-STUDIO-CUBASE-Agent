#!/usr/bin/env python3
"""envelope - 按段落调整事件音量（等效分段音量包络，非 automation）

效率设计：整条流程（停播 → 全选 → 逐边界切分 → 逐段选区间 → 调事件音量）
打包成 **一次 cubase_batch 往返**，而不是十几次独立调用。桥是串行资源，
逐条调用的等待会成倍放大，批量调用把 16 步压成一次。

前提（踩过的坑，勿删）：
  * 必须先停播，否则光标被播放头推走，切点全错；
  * 段的所有 from/to 都要切，漏切末段结束点会让末段延伸到工程结尾；
  * 同一时刻只允许一个进程调桥，起任务前先清残留进程。

用法:
  python envelope.py --track "Audio 01" --project-bpm 120 --music-bpm 90 \
      --segments '[{"from":1,"to":33,"gain":-2},{"from":33,"to":41,"gain":2}]' [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import sys

from cx import (DEC_EVENT_VOLUME, INC_EVENT_VOLUME, SELECT_BEFORE_CURSOR,
                bridge, log)

SELECT_IN_CYCLE = "Process Project Logical Editor/Select All Data on Selected Tracks inside Cycle"
END_POSITION = "120. 1. 1. 0"


def sec_to_barpos(t: float, bpm: float = 120.0, bpb: float = 4.0) -> str:
    bar_len = bpb * 60.0 / bpm
    bi = int(t // bar_len) + 1
    inbar = t - (bi - 1) * bar_len
    beat_len = 60.0 / bpm
    beat = int(inbar // beat_len) + 1
    inbeat = inbar - (beat - 1) * beat_len
    s16 = round(inbeat / (beat_len / 4))
    if s16 >= 4:
        s16 = 0
        beat += 1
        if beat > bpb:
            beat = 1
            bi += 1
    return f"{bi}. {beat}. {s16 + 1}. 0"


def music_bar_to_sec(bar: float, music_bpm: float, bpb: float = 4.0) -> float:
    return (bar - 1) * (bpb * 60.0 / music_bpm)


def build_steps(track: str, segs: list[dict], project_bpm: float,
                music_bpm: float, step: float) -> list[dict]:
    steps: list[dict] = [
        {"tool": "cubase_set_transport", "args": {"action": "stop"}},
        {"tool": "cubase_set_channel", "args": {"channel": track, "select": True}},
        {"tool": "cubase_set_transport", "args": {"position": END_POSITION}},
        {"tool": "cubase_run_command", "args": {"command": SELECT_BEFORE_CURSOR}},
    ]
    bounds = sorted({b for s in segs for b in (s["from"], s["to"])} - {1})
    for b in sorted(bounds, reverse=True):
        pos = sec_to_barpos(music_bar_to_sec(b, music_bpm), project_bpm)
        steps.append({"tool": "cubase_set_transport", "args": {"position": pos}})
        steps.append({"tool": "cubase_run_command", "args": {"command": "Split at Cursor"}})
    for s in segs:
        gain = float(s["gain"])
        if abs(gain) < 0.5:
            continue
        left = sec_to_barpos(music_bar_to_sec(s["from"], music_bpm), project_bpm)
        right = sec_to_barpos(music_bar_to_sec(s["to"], music_bpm), project_bpm)
        steps.append({"tool": "cubase_set_transport",
                      "args": {"cycle_left": left, "cycle_right": right}})
        steps.append({"tool": "cubase_run_command", "args": {"command": SELECT_IN_CYCLE}})
        cmd = DEC_EVENT_VOLUME if gain > 0 else INC_EVENT_VOLUME
        for _ in range(max(1, int(round(abs(gain) / step)))):
            steps.append({"tool": "cubase_run_command", "args": {"command": cmd}})
    return steps


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", required=True)
    ap.add_argument("--project-bpm", type=float, default=120.0)
    ap.add_argument("--music-bpm", type=float, default=90.0)
    ap.add_argument("--segments", required=True)
    ap.add_argument("--step", type=float, default=1.0)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    segs = json.loads(a.segments)
    bounds = sorted({b for s in segs for b in (s["from"], s["to"])} - {1})

    print(f"轨道 {a.track}  工程 {a.project_bpm} BPM / 歌曲 {a.music_bpm} BPM")
    for b in bounds:
        t = music_bar_to_sec(b, a.music_bpm)
        print(f"  切分 音乐第 {b:>3} 小节 = {t:7.2f}s -> 工程 {sec_to_barpos(t, a.project_bpm)}")
    for s in segs:
        print(f"  段 {s['from']:>3}-{s['to']:<3}  {s['gain']:+.1f} dB")

    steps = build_steps(a.track, segs, a.project_bpm, a.music_bpm, a.step)
    print(f"共 {len(steps)} 步，打包成 1 次 cubase_batch 往返")
    if a.dry_run:
        print(json.dumps(steps, ensure_ascii=False, indent=1))
        return

    r = bridge("cubase_batch", {"steps": steps, "brief": True}, timeout=600)
    if not r.get("ok"):
        sys.exit(f"ERR 批量执行失败: {json.dumps(r, ensure_ascii=False)[:600]}")
    rows = (r.get("observed") or {}).get("steps", [])
    bad = [s for s in rows if not s.get("ok")]
    for i, s in enumerate(rows, 1):
        mark = "OK  " if s.get("ok") else "FAIL"
        print(f"{mark} {i:>2}. {s.get('tool'):<22} {s.get('error') or ''}")
    print(f"\n=== {len(rows) - len(bad)}/{len(rows)} 步成功 ===")
    log(f"包络：{a.track} 分段事件音量 " +
        "，".join(f"{s['from']}-{s['to']} {s['gain']:+.1f}dB" for s in segs))
    if bad:
        sys.exit("有步骤失败，先 read_arrangement 验证再决定是否回滚")


if __name__ == "__main__":
    main()