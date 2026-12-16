# -*- coding: utf-8 -*-
"""CSS（Cinematic Studio Strings）弦乐 MIDI 生成小工具。

用法（在 cubase-ai-bridge 的 venv Python 里跑）：
    from css_midi import build_css_track, sample_cc
    midi_bytes = build_css_track(
        bpm=67.0,
        notes=[(74, 3840, 5760), (72, 5760, 7680), ...],   # (音高, 名义起始 tick, 名义结束 tick)
        velocities=[55, 58, ...],                          # 连奏速度层：21-63 medium(250ms) 64-127 fast(100ms)
        cc1=[(3840, 28), (4800, 42), ...],                 # 动态（主表情）
        cc11=[(3840, 96), ...],                            # 音量
        cc2=[(3840, 50), ...],                             # 颤音
        bpm_for_shift=bpm,
        legato_ms=250.0,     # 250=medium(标准模式 21-63 / 高级模式 65-100)，100=fast，333=slow
        overlap_ticks=30,
    )

要点：
- 每轨单声部；写和弦时先把 Legato 关掉（CC58=81，见 SKILL.md）。
- 句首音不提前，其余每个音起始提前 SHIFT（= legato 延迟），上一音尾多留 overlap 触发连奏。
- 时间单位统一为名义 tick（1 小节 4/4=1920，1 拍=480）。
"""
from __future__ import annotations

import mido

PPQ = 480


def ms_to_ticks(ms: float, bpm: float) -> int:
    return int(round(ms * bpm * PPQ / 60000.0))


def sample_cc(points: list[tuple[int, int]], step: int = 60) -> list[tuple[int, int]]:
    """把折线控制点 [(tick, value), ...] 线性插值成逐 step 的密集事件，CSS 吃密集 CC 才平滑。"""
    out: dict[int, int] = {}
    for (t0, v0), (t1, v1) in zip(points, points[1:]):
        t = t0
        while t < t1:
            out[t] = int(round(v0 + (v1 - v0) * (t - t0) / max(1, t1 - t0)))
            t += step
    out[points[0][0]] = points[0][1]
    out[points[-1][0]] = points[-1][1]
    return sorted(out.items())


def build_css_track(
    bpm: float,
    notes: list[tuple[int, int, int]],
    velocities: list[int],
    cc1: list[tuple[int, int]] | None = None,
    cc11: list[tuple[int, int]] | None = None,
    cc2: list[tuple[int, int]] | None = None,
    legato_ms: float = 250.0,
    overlap_ticks: int = 30,
    track_name: str = "ai_write",
    ts: tuple[int, int] = (4, 4),
    extra_events: list[tuple[int, int, int]] | None = None,
) -> bytes:
    """extra_events: [(tick, cc_number, value)] 额外控制器（如 CC58 技法切换、CC64 踏板）。"""
    from cubase_ai_bridge.compose import midi_file_tracks

    shift = ms_to_ticks(legato_ms, bpm)
    rows = []
    for i, ((pitch, ns, ne), vel) in enumerate(zip(notes, velocities)):
        onset = ns - (0 if i == 0 else shift)
        end = ne + (overlap_ticks if i < len(notes) - 1 else 0)
        rows.append((onset, end, pitch, vel, 0))

    events: list[tuple[int, mido.Message]] = []
    for cc, pts in ((1, cc1), (11, cc11), (2, cc2)):
        if pts:
            for tick, val in sample_cc(pts):
                events.append((tick, mido.Message("control_change", channel=0, control=cc, value=val)))
    for tick, cc, val in (extra_events or []):
        events.append((tick, mido.Message("control_change", channel=0, control=cc, value=val)))
    events.sort(key=lambda e: e[0])

    return midi_file_tracks([{"name": track_name, "notes": rows, "events": events}], bpm, ts)


if __name__ == "__main__":
    # 自测：67 BPM、250ms → 134 tick
    assert ms_to_ticks(250, 67) == 134, ms_to_ticks(250, 67)
    print("css_midi self-test ok, 250ms @67BPM =", ms_to_ticks(250, 67), "ticks")