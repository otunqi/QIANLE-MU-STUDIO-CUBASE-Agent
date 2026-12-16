"""cubase 命令总入口：argparse 命令树 → commands.py 处理器。"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Callable

if __package__ in (None, ""):  # 允许 python cubase_cli\main.py 直接跑
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "cubase_cli"

from . import bridge, commands, format as fmt, skills

PROG = "cubase"


class CLIError(Exception):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise CLIError(f"{message}\n敲 cubase help 看用法。")


def _common() -> argparse.ArgumentParser:
    c = argparse.ArgumentParser(add_help=False)
    c.add_argument("--dry", action="store_true", help="只演练不落盘（dry_run）")
    c.add_argument("--yes", action="store_true", help="确认破坏性操作（confirm=true）")
    c.add_argument("--raw", action="store_true", help="输出原始 JSON")
    c.add_argument("--no-color", action="store_true", help="关闭颜色")
    return c


def build_parser() -> argparse.ArgumentParser:
    common = _common()
    p = Parser(
        prog=PROG,
        description="完整控制 Cubase 的 CLI：走带、混音台、写 MIDI、混音、母带、交付，还能随时去 GitHub 拉技能。",
        epilog="cubase 不带参数显示状态；cubase help <命令> 看细节；cubase tools 列全部 108 个底层工具。",
    )
    p.add_argument("--version", action="version", version=f"cubase CLI {__import__('cubase_cli').__version__}")
    sub = p.add_subparsers(dest="cmd", metavar="命令")

    def add(name: str, help_: str, **kw) -> argparse.ArgumentParser:
        parents = kw.pop("parents", None) or [common]
        return sub.add_parser(name, help=help_, parents=parents, **kw)

    # ---- 状态 / 环境
    add("status", "Cubase 桥接 + 走带状态总览").set_defaults(func=commands.cmd_status)
    add("doctor", "环境自检：bridge / loopMIDI 端口 / Cubase 进程").set_defaults(func=commands.cmd_doctor)
    sp = add("config", "查看或修改配置")
    cs = sp.add_subparsers(dest="cfg_action")
    c1 = cs.add_parser("show", help="查看配置")
    c1.set_defaults(func=commands.cmd_config_show)
    c2 = cs.add_parser("set", help="设置 bridge 路径")
    c2.add_argument("path")
    c2.set_defaults(func=commands.cmd_config_set)
    sp.set_defaults(func=commands.cmd_config_show)

    # ---- 工具目录 / 直连
    sp = add("tools", "列出底层工具（可加关键词过滤）")
    sp.add_argument("kw", nargs="?", help="过滤关键词")
    sp.add_argument("--schema", action="store_true", help="输出完整参数 schema")
    sp.set_defaults(func=commands.cmd_tools)

    sp = add("tool", "直连任意底层工具（key=value 传参）")
    sp.add_argument("name", help="工具名，如 cubase_write_midi")
    sp.add_argument("rest", nargs=argparse.REMAINDER, help="key=value 参数，或 --json '{}'")
    sp.add_argument("--json", help="直接给 JSON 参数")
    sp.add_argument("--schema", action="store_true", help="只看这个工具的参数")
    sp.set_defaults(func=commands.cmd_tool)

    # ---- 走带
    add("play", "播放").set_defaults(func=commands.cmd_play)
    add("stop", "停止").set_defaults(func=commands.cmd_stop)
    sp = add("rec", "开始录音")
    sp.add_argument("--confirm", action="store_true", help="确认录音（confirm_record）")
    sp.set_defaults(func=commands.cmd_rec)
    sp = add("cycle", "循环开关（不带参数＝取反）")
    sp.add_argument("on", nargs="?", choices=["on", "off"])
    sp.set_defaults(func=commands.cmd_cycle)
    sp = add("click", "节拍器开关（不带参数＝取反）")
    sp.add_argument("on", nargs="?", choices=["on", "off"])
    sp.set_defaults(func=commands.cmd_click)
    sp = add("goto", "光标跳到指定位置（如 9.1.1.0 或 00:00:10:00）")
    sp.add_argument("pos")
    sp.set_defaults(func=commands.cmd_goto)
    sp = add("loc", "设置循环区左右定位点")
    sp.add_argument("left")
    sp.add_argument("right")
    sp.set_defaults(func=commands.cmd_loc)
    sp = add("tempo", "查看或设置速度（BPM）")
    sp.add_argument("bpm", nargs="?", type=float)
    sp.set_defaults(func=commands.cmd_tempo)
    add("transport", "查看走带状态").set_defaults(func=commands.cmd_transport)

    # ---- 混音台 / 轨道
    sp = add("mixer", "混音台通道列表")
    sp.add_argument("--all", action="store_true", help="含空通道")
    sp.set_defaults(func=commands.cmd_mixer)
    add("meters", "通道电平快照").set_defaults(func=commands.cmd_meters)
    sp = add("fader", "推子：fader <通道> <dB>")
    sp.add_argument("channel")
    sp.add_argument("db", type=float)
    sp.set_defaults(func=commands.cmd_fader)
    sp = add("mute", "静音：mute <通道> [on|off]（默认 on）")
    sp.add_argument("channel")
    sp.add_argument("on", nargs="?", default="on", choices=["on", "off"])
    sp.set_defaults(func=commands.cmd_mute)
    sp = add("solo", "独奏：solo <通道> [on|off]（默认 on）")
    sp.add_argument("channel")
    sp.add_argument("on", nargs="?", default="on", choices=["on", "off"])
    sp.set_defaults(func=commands.cmd_solo)
    sp = add("pan", "声像：pan <通道> <值>")
    sp.add_argument("channel")
    sp.add_argument("value", type=float)
    sp.set_defaults(func=commands.cmd_pan)
    sp = add("arm", "录音预备：arm <通道> [on|off]（默认 on）")
    sp.add_argument("channel")
    sp.add_argument("on", nargs="?", default="on", choices=["on", "off"])
    sp.set_defaults(func=commands.cmd_arm)
    sp = add("add", "加轨道：add <类型> [名字]（audio/instrument/midi/drum/group/fx…）")
    sp.add_argument("type")
    sp.add_argument("name", nargs="?")
    sp.add_argument("--count", type=int)
    sp.set_defaults(func=commands.cmd_add)
    sp = add("rename", "轨道改名：rename <通道> <新名字>")
    sp.add_argument("channel")
    sp.add_argument("name")
    sp.set_defaults(func=commands.cmd_rename)
    sp = add("dup", "复制轨道：dup <通道> [新名字]")
    sp.add_argument("channel")
    sp.add_argument("name", nargs="?")
    sp.set_defaults(func=commands.cmd_dup)
    sp = add("rm", "删轨道（不可逆，需 --yes）")
    sp.add_argument("channel")
    sp.set_defaults(func=commands.cmd_rm)

    # ---- 工程
    sp = add("project", "工程管理（不带参数＝看已打开的工程）")
    ps = sp.add_subparsers(dest="p_action")
    p1 = ps.add_parser("open", help="打开工程")
    p1.add_argument("path")
    p1.add_argument("--keep", action="store_true", help="不自动关其它工程")
    p1.add_argument("--others", choices=["keep_if_unsaved", "save", "discard"])
    p1.add_argument("--rate", choices=["ask", "adjust", "keep"], help="采样率不同时怎么办")
    p1.set_defaults(func=commands.cmd_project_open)
    p2 = ps.add_parser("new", help="新建空工程")
    p2.add_argument("name")
    p2.add_argument("--folder")
    p2.add_argument("--template")
    p2.set_defaults(func=commands.cmd_project_new)
    p3 = ps.add_parser("save", help="保存当前工程")
    p3.set_defaults(func=commands.cmd_project_save)
    p4 = ps.add_parser("close", help="关闭当前工程")
    g = p4.add_mutually_exclusive_group()
    g.add_argument("--save", action="store_true")
    g.add_argument("--discard", action="store_true", help="不保存直接关")
    p4.set_defaults(func=commands.cmd_project_close)
    p5 = ps.add_parser("check", help="工程体检（独奏忘关、路由没接之类）")
    p5.add_argument("--deep", action="store_true")
    p5.set_defaults(func=commands.cmd_project_check)
    p6 = ps.add_parser("report", help="把工程写成 Markdown 说明")
    p6.add_argument("--path")
    p6.add_argument("--mix", action="store_true")
    p6.add_argument("--chords", action="store_true")
    p6.set_defaults(func=commands.cmd_project_report)
    sp.set_defaults(func=commands.cmd_project_info)

    sp = add("ckpt", "工程还原点：ckpt save|list|restore")
    cs = sp.add_subparsers(dest="action")
    k1 = cs.add_parser("save")
    k1.add_argument("name")
    k1.add_argument("--overwrite", action="store_true")
    k1.set_defaults(func=commands.cmd_ckpt)
    k2 = cs.add_parser("list")
    k2.set_defaults(func=commands.cmd_ckpt)
    k3 = cs.add_parser("restore")
    k3.add_argument("name")
    k3.set_defaults(func=commands.cmd_ckpt)
    sp.set_defaults(func=_need_sub)

    sp = add("snap", "混音快照：snap save|list|diff|restore")
    ss = sp.add_subparsers(dest="action")
    s1 = ss.add_parser("save")
    s1.add_argument("name")
    s1.add_argument("--overwrite", action="store_true")
    s1.set_defaults(func=commands.cmd_snap)
    s2 = ss.add_parser("list")
    s2.set_defaults(func=commands.cmd_snap)
    s3 = ss.add_parser("diff")
    s3.add_argument("a")
    s3.add_argument("b", nargs="?", help="不填＝和当前混音比")
    s3.set_defaults(func=commands.cmd_snap)
    s4 = ss.add_parser("restore")
    s4.add_argument("name")
    s4.set_defaults(func=commands.cmd_snap)
    sp.set_defaults(func=_need_sub)

    # ---- 插件
    sp = add("plugins", "搜索已安装插件")
    sp.add_argument("query", nargs="?")
    sp.add_argument("--vendor")
    sp.add_argument("--limit", type=int)
    sp.set_defaults(func=commands.cmd_plugins)

    sp = add("insert", "插入槽：insert list|load|on|off|bypass|unbypass|remove|params|set")
    ins = sp.add_subparsers(dest="i_action")
    i1 = ins.add_parser("list")
    i1.add_argument("channel")
    i1.set_defaults(func=commands.cmd_insert_list)
    i2 = ins.add_parser("load")
    i2.add_argument("channel")
    i2.add_argument("plugin")
    i2.add_argument("--slot", type=int)
    i2.add_argument("--vendor")
    i2.add_argument("--replace", action="store_true")
    i2.set_defaults(func=commands.cmd_insert_load)
    for verb in ("on", "off", "bypass", "unbypass"):
        iv = ins.add_parser(verb)
        iv.add_argument("channel")
        iv.add_argument("slot", type=int)
        iv.set_defaults(func=commands.cmd_insert_state, state=verb)
    i3 = ins.add_parser("remove")
    i3.add_argument("channel")
    i3.add_argument("slot", type=int)
    i3.set_defaults(func=commands.cmd_insert_remove)
    i4 = ins.add_parser("params")
    i4.add_argument("channel")
    i4.add_argument("slot", type=int)
    i4.add_argument("query", nargs="?")
    i4.add_argument("--limit", type=int)
    i4.set_defaults(func=commands.cmd_insert_params)
    i5 = ins.add_parser("set")
    i5.add_argument("channel")
    i5.add_argument("slot", type=int)
    i5.add_argument("param")
    i5.add_argument("value")
    i5.set_defaults(func=commands.cmd_insert_set)
    sp.set_defaults(func=_need_sub)

    sp = add("strip", "看通道条（滤波/门/压缩/EQ 现状）")
    sp.add_argument("channel")
    sp.set_defaults(func=commands.cmd_strip)

    sp = add("eq", "通道 EQ：eq <通道> <1-4> --gain/-freq/--q/--type")
    sp.add_argument("channel")
    sp.add_argument("band", type=int, choices=[1, 2, 3, 4])
    sp.add_argument("--gain", type=float)
    sp.add_argument("--freq", type=float)
    sp.add_argument("--q", type=float)
    sp.add_argument("--type")
    g = sp.add_mutually_exclusive_group()
    g.add_argument("--on", action="store_true")
    g.add_argument("--off", action="store_true")
    sp.set_defaults(func=commands.cmd_eq)

    sp = add("filter", "通道前置滤波：--lowcut 80 / --highcut 12000 / off 关")
    sp.add_argument("channel")
    sp.add_argument("--pre-gain", type=float)
    sp.add_argument("--lowcut", help="Hz 或 off")
    sp.add_argument("--highcut", help="Hz 或 off")
    sp.add_argument("--phase", action="store_true")
    sp.set_defaults(func=commands.cmd_filter)

    sp = add("send", "发送：send <通道> <发送号或名字> --level -6")
    sp.add_argument("channel")
    sp.add_argument("send")
    sp.add_argument("--level", type=float)
    g = sp.add_mutually_exclusive_group()
    g.add_argument("--on", action="store_true")
    g.add_argument("--off", action="store_true")
    sp.add_argument("--pre", action="store_true", help="推子前")
    sp.set_defaults(func=commands.cmd_send)

    sp = add("bus", "从通道建总线：bus <通道> fx|group <名字>")
    sp.add_argument("channel")
    sp.add_argument("type", choices=["fx", "group"])
    sp.add_argument("name")
    sp.add_argument("--plugin")
    sp.set_defaults(func=commands.cmd_bus)

    sp = add("sounds", "列出插件暴露的音色/鼓组选项")
    sp.add_argument("channel")
    sp.add_argument("--insert", type=int)
    sp.set_defaults(func=commands.cmd_sounds)

    sp = add("preset", "插件预设：preset list|save|load")
    pr = sp.add_subparsers(dest="action")
    r1 = pr.add_parser("list")
    r1.add_argument("channel")
    r1.add_argument("insert", type=int)
    r1.add_argument("words", nargs="?")
    r1.set_defaults(func=commands.cmd_preset)
    r2 = pr.add_parser("save")
    r2.add_argument("channel")
    r2.add_argument("insert", type=int)
    r2.add_argument("name")
    r2.add_argument("--folder")
    r2.add_argument("--overwrite", action="store_true")
    r2.set_defaults(func=commands.cmd_preset)
    r3 = pr.add_parser("load")
    r3.add_argument("channel")
    r3.add_argument("insert", type=int)
    r3.add_argument("name")
    r3.set_defaults(func=commands.cmd_preset)
    sp.set_defaults(func=_need_sub)

    sp = add("chain", "效果链模板：chain save|apply|copy|list")
    ch = sp.add_subparsers(dest="action")
    h1 = ch.add_parser("save")
    h1.add_argument("channel")
    h1.add_argument("name")
    h1.add_argument("--strip", action="store_true")
    h1.add_argument("--overwrite", action="store_true")
    h1.set_defaults(func=commands.cmd_chain)
    h2 = ch.add_parser("apply")
    h2.add_argument("channel")
    h2.add_argument("name")
    h2.set_defaults(func=commands.cmd_chain)
    h3 = ch.add_parser("copy")
    h3.add_argument("from_channel")
    h3.add_argument("channel")
    h3.add_argument("--strip", action="store_true")
    h3.set_defaults(func=commands.cmd_chain)
    h4 = ch.add_parser("list")
    h4.set_defaults(func=commands.cmd_chain)
    sp.set_defaults(func=_need_sub)

    # ---- 导入导出
    sp = add("import", "导入音频或 MIDI（按后缀判断）")
    sp.add_argument("path")
    sp.add_argument("--to", help="导入到哪条轨")
    sp.add_argument("--at", help="位置（默认光标处）")
    sp.set_defaults(func=commands.cmd_import)

    sp = add("export", "导出：export midi|mixdown|stems|loop")
    ex = sp.add_subparsers(dest="e_action")
    e1 = ex.add_parser("midi")
    e1.add_argument("path")
    e1.add_argument("--tracks")
    e1.add_argument("--start", type=int)
    e1.add_argument("--end", type=int)
    e1.set_defaults(func=commands.cmd_export_midi)
    e2 = ex.add_parser("mixdown", help="导出总混音")
    e2.add_argument("--name")
    e2.add_argument("--start")
    e2.add_argument("--end")
    e2.add_argument("--folder")
    e2.add_argument("--analyze", action="store_true", help="顺手分析响度")
    e2.set_defaults(func=commands.cmd_export_mixdown)
    e3 = ex.add_parser("stems", help="导出分轨")
    e3.add_argument("--tracks", help="all 或逗号分隔的名字")
    e3.add_argument("--start")
    e3.add_argument("--end")
    e3.add_argument("--folder")
    e3.add_argument("--mix", action="store_true")
    e3.add_argument("--analyze", action="store_true")
    e3.set_defaults(func=commands.cmd_export_stems)
    e4 = ex.add_parser("loop", help="导出无缝循环")
    e4.add_argument("start", type=int)
    e4.add_argument("end", type=int)
    e4.add_argument("--tail", type=int, help="尾巴多导几小节")
    e4.add_argument("--track")
    e4.add_argument("--name")
    e4.add_argument("--folder")
    e4.set_defaults(func=commands.cmd_export_loop)
    sp.set_defaults(func=commands.cmd_export_mixdown)

    sp = add("deliver", "一键交付：母带响度 + 导出 + 交付文件夹")
    sp.add_argument("--folder")
    sp.add_argument("--start", type=int)
    sp.add_argument("--end", type=int)
    sp.add_argument("--lufs", type=float, help="响度目标，如 -14")
    sp.add_argument("--ceiling", type=float, help="真峰值上限，如 -1")
    sp.add_argument("--stems", action="store_true")
    sp.add_argument("--midi", action="store_true")
    sp.set_defaults(func=commands.cmd_deliver)

    # ---- 编曲
    sp = add("song", "一键起歌：速度/拍号/段落标记/轨道/混响")
    sp.add_argument("--tempo", type=float)
    sp.add_argument("--sig")
    sp.add_argument("--sections", help="逗号分隔，如 Intro:4,Verse:8,Chorus:8")
    sp.add_argument("--tracks", help="逗号分隔，如 Piano:instrument:HALion,Vocal:audio,Bass")
    sp.add_argument("--reverb", help="发到混响的轨道，如 Vocal,Piano")
    sp.set_defaults(func=commands.cmd_song)

    sp = add("write", "写 MIDI：和弦/贝斯/鼓型/旋律，一次写进一条轨")
    sp.add_argument("track")
    sp.add_argument("--bar", type=int, default=1)
    sp.add_argument("--chords", help="如 'Fmaj7 Em7 | Dm7:2 G7:2'")
    sp.add_argument("--bass", help="贝斯音高行，如 'F1:4 C1:4 r:2'（音符:时值:力度）")
    sp.add_argument("--drums", help="如 kick=x...x...,snare=....x....")
    sp.add_argument("--notes", help="旋律音符")
    sp.add_argument("--style", choices=["block", "arp", "arp_down", "pulse"])
    sp.add_argument("--rate", type=float)
    sp.add_argument("--voicing", choices=["smooth", "root", "spread"])
    sp.add_argument("--octave", type=int)
    sp.add_argument("--bass-octave", type=int)
    sp.add_argument("--steps", type=int)
    sp.add_argument("--swing", type=float)
    sp.add_argument("--repeat", type=int)
    sp.add_argument("--velocity", type=int)
    sp.add_argument("--new", choices=["instrument", "midi"], help="没有这条轨就新建")
    sp.add_argument("--instrument")
    sp.add_argument("--counter-to", help="对着某条轨写副旋律")
    sp.add_argument("--bass-follow", help="贝斯跟某条鼓轨的底鼓")
    sp.add_argument("--midi-file")
    sp.add_argument("--sustain")
    sp.set_defaults(func=commands.cmd_write)

    sp = add("drums", "用采样拼鼓 loop（one-shot 采样，不用鼓插件）")
    sp.add_argument("track")
    sp.add_argument("pattern", help="如 kick=x...x...,snare=....x....,hat=x.x.x.x.x.x.")
    sp.add_argument("--bar", type=int, default=1)
    sp.add_argument("--kit", help="JSON：{鼓名: 采样路径或关键词}")
    sp.add_argument("--repeat", type=int)
    sp.add_argument("--steps", type=int, default=16)
    sp.add_argument("--swing", type=float)
    sp.add_argument("--gain", type=float)
    sp.add_argument("--seed", type=int)
    sp.set_defaults(func=commands.cmd_drums)

    sp = add("fill", "段落交界加鼓过门")
    sp.add_argument("track")
    sp.add_argument("--at", help="位置（小节或时间）")
    sp.add_argument("--style", choices=["snare", "toms", "build", "stop"])
    sp.add_argument("--beats", type=float)
    sp.add_argument("--crash", action="store_true")
    sp.set_defaults(func=commands.cmd_fill)

    sp = add("riser", "合成过渡音效（上扬/下落/冲击/反镲）")
    sp.add_argument("kind", choices=["riser", "reverse_cymbal", "impact", "downlifter"])
    sp.add_argument("--at")
    sp.add_argument("--bars", type=float)
    sp.add_argument("--track")
    sp.add_argument("--gain", type=float)
    sp.set_defaults(func=commands.cmd_riser)

    sp = add("chords", "和弦轨：chords write|read|from-audio")
    cd = sp.add_subparsers(dest="action")
    d1 = cd.add_parser("write")
    d1.add_argument("chords", help="如 'C G Am F'")
    d1.add_argument("--bar", type=int, default=1)
    d1.set_defaults(func=commands.cmd_chords)
    d2 = cd.add_parser("read")
    d2.add_argument("--from", dest="frm", type=int)
    d2.add_argument("--to", type=int)
    d2.set_defaults(func=commands.cmd_chords)
    d3 = cd.add_parser("from-audio", help="从录音扒和弦")
    d3.add_argument("track")
    d3.add_argument("--from", dest="frm", type=int)
    d3.add_argument("--to", type=int)
    d3.add_argument("--write", action="store_true", help="写进和弦轨（默认只看）")
    d3.set_defaults(func=commands.cmd_chords)
    sp.set_defaults(func=_need_sub)

    sp = add("harmony", "分析工程里的调性与和弦")
    sp.add_argument("--tracks")
    sp.add_argument("--from", dest="frm", type=int)
    sp.add_argument("--to", type=int)
    sp.add_argument("--per", choices=["bar", "half", "beat"])
    sp.set_defaults(func=commands.cmd_harmony)

    sp = add("harmony-check", "检查和声问题（冲突音、平行五八度等）")
    sp.add_argument("--tracks")
    sp.add_argument("--from", dest="frm", type=int)
    sp.add_argument("--to", type=int)
    sp.add_argument("--key")
    sp.add_argument("--parallels", action="store_true")
    sp.set_defaults(func=commands.cmd_harmony_check)

    sp = add("midiedit", "改已有 MIDI：移调/量化/力度/人性化/和声/琶音…")
    sp.add_argument("track")
    sp.add_argument("--from", dest="frm", type=int, required=True)
    sp.add_argument("--to", type=int)
    sp.add_argument("--transpose", type=int)
    sp.add_argument("--quantize")
    sp.add_argument("--strength", type=float)
    sp.add_argument("--velocity", type=int)
    sp.add_argument("--velocity-scale", type=float)
    sp.add_argument("--velocity-add", type=int)
    sp.add_argument("--humanize-t", type=int, help="人性化：时值抖动 ms")
    sp.add_argument("--humanize-v", type=int, help="人性化：力度抖动")
    sp.add_argument("--length")
    sp.add_argument("--scale", help="吸附到音阶")
    sp.add_argument("--harmonize", help="加和声，如 3,7")
    sp.add_argument("--strum", type=int)
    sp.add_argument("--double", help="叠八度，如 -12")
    sp.add_argument("--nudge-ms", type=float)
    sp.add_argument("--seed", type=int)
    sp.add_argument("--swing", type=float)
    sp.add_argument("--groove-from")
    sp.add_argument("--fold", help="折进乐器音域")
    sp.add_argument("--revoice", help="和弦重排位 smooth/drop2…")
    sp.add_argument("--cleanup", help="MIDI 清理 true 或 JSON")
    sp.add_argument("--thin", help="变稀 true 或 JSON")
    sp.add_argument("--sustain")
    sp.add_argument("--velocity-compress", type=float)
    sp.set_defaults(func=commands.cmd_midiedit)

    sp = add("audio2midi", "音频转 MIDI（旋律/和弦/鼓）")
    sp.add_argument("track")
    sp.add_argument("--at")
    sp.add_argument("--mode", choices=["melody", "chords", "drums"], default="melody")
    sp.add_argument("--quantize")
    sp.add_argument("--write-to")
    sp.add_argument("--new", choices=["instrument", "midi"])
    sp.add_argument("--instrument")
    sp.set_defaults(func=commands.cmd_audio2midi)

    sp = add("arrange", "结构编辑：arrange insert|delete|copy|move|marker")
    ar = sp.add_subparsers(dest="what")
    a1 = ar.add_parser("insert")
    a1.add_argument("--bar", type=int, required=True)
    a1.add_argument("--bars", type=int, required=True)
    a1.set_defaults(func=commands.cmd_arrange)
    for verb in ("delete", "copy", "move"):
        av = ar.add_parser(verb)
        av.add_argument("--from", dest="frm", type=int, required=True)
        av.add_argument("--to", type=int, required=True)
        if verb in ("copy", "move"):
            av.add_argument("--dest", type=int, required=True)
        av.set_defaults(func=commands.cmd_arrange)
    a5 = ar.add_parser("marker")
    a5.add_argument("--bar", type=int, required=True)
    a5.add_argument("--name", required=True)
    a5.set_defaults(func=commands.cmd_arrange)
    sp.set_defaults(func=_need_sub)

    sp = add("form", "按段落拼整首歌")
    sp.add_argument("--sections", required=True, help='JSON，如 \'{"A":[1,4],"B":[5,8]}\'')
    sp.add_argument("--form", required=True, help='JSON，如 \'["A","B","A","B"]\'')
    sp.add_argument("--at", type=int)
    sp.add_argument("--markers", action="store_true")
    sp.set_defaults(func=commands.cmd_form)

    sp = add("tempomap", "速度轨：不带参数＝读；--tempo 120 --sig 4/4＝写")
    sp.add_argument("--tempo", type=float)
    sp.add_argument("--sig")
    sp.set_defaults(func=commands.cmd_tempomap)

    sp = add("follow", "让工程跟着一段自由速度的录音走")
    sp.add_argument("track")
    sp.add_argument("--bpm", type=float)
    sp.add_argument("--downbeat", type=int)
    sp.add_argument("--resolution", choices=["bar", "beat"])
    sp.set_defaults(func=commands.cmd_tempomap_follow)

    sp = add("clicktrack", "按速度轨渲染节拍器音轨")
    sp.add_argument("--from", dest="frm", type=int)
    sp.add_argument("--to", type=int)
    sp.add_argument("--name")
    sp.add_argument("--accent", type=float, help="重拍增益 dB")
    sp.set_defaults(func=commands.cmd_clicktrack)

    sp = add("modulate", "转调：从某小节起整首升降")
    sp.add_argument("--from", dest="frm", type=int, required=True)
    sp.add_argument("--semitones", type=int, required=True)
    sp.add_argument("--to", type=int)
    sp.add_argument("--tracks")
    sp.add_argument("--no-audio", action="store_true")
    sp.add_argument("--no-chords", action="store_true")
    sp.set_defaults(func=commands.cmd_modulate)

    sp = add("render", "Render in Place 渲染成音频")
    sp.add_argument("track")
    sp.add_argument("--bar")
    sp.set_defaults(func=commands.cmd_render)

    sp = add("energy", "逐小节响度能量图")
    sp.add_argument("--start", type=int)
    sp.add_argument("--end", type=int)
    sp.set_defaults(func=commands.cmd_energy)

    # ---- 混音
    sp = add("mix", "混音：mix check|balance|gain|spread|unmask|carve|tame|compress|ride|lows|reverb|delay|phase|timing|mono|gainmatch|name")
    mx = sp.add_subparsers(dest="m_action")
    m1 = mx.add_parser("check", help="混音体检")
    m1.add_argument("--start")
    m1.add_argument("--end")
    m1.add_argument("--reference", help="参考曲 WAV")
    m1.add_argument("--label")
    m1.add_argument("--snapshot")
    m1.add_argument("--stems", help="顺便导的分轨")
    m1.add_argument("--keep-stems", action="store_true")
    m1.set_defaults(func=commands.cmd_mix_check)
    m2 = mx.add_parser("balance", help="按 LUFS 目标配平推子")
    m2.add_argument("--targets", required=True, help='JSON，如 \'{"Kick":-14,"Bass":-16}\'')
    m2.add_argument("--start")
    m2.add_argument("--end")
    m2.add_argument("--passes", type=int)
    m2.set_defaults(func=commands.cmd_mix_balance)
    m3 = mx.add_parser("gain", help="增益分级（gain staging）")
    m3.add_argument("--target", type=float, default=-18.0)
    m3.add_argument("--measure", choices=["rms", "peak", "lufs"], default="rms")
    m3.add_argument("--tracks")
    m3.add_argument("--start")
    m3.add_argument("--end")
    m3.add_argument("--keep-balance", action="store_true")
    m3.set_defaults(func=commands.cmd_mix_gain)
    m4 = mx.add_parser("spread", help="声场铺开")
    m4.add_argument("--width", type=float, default=90)
    m4.add_argument("--tracks")
    m4.add_argument("--start")
    m4.add_argument("--end")
    m4.set_defaults(func=commands.cmd_mix_spread)
    m5 = mx.add_parser("unmask", help="解决掩蔽：给每轨让出频段")
    m5.add_argument("--tracks")
    m5.add_argument("--priority", help="优先保留的轨")
    m5.add_argument("--max-cut", type=float, default=3)
    m5.add_argument("--pan", action="store_true")
    m5.add_argument("--spread", type=float)
    m5.add_argument("--start")
    m5.add_argument("--end")
    m5.set_defaults(func=commands.cmd_mix_unmask)
    m6 = mx.add_parser("carve", help="EQ 匹配参考曲")
    m6.add_argument("reference")
    m6.add_argument("--channel", default="master")
    m6.add_argument("--amount", type=float, default=70)
    m6.add_argument("--max-gain", type=float, default=3)
    m6.add_argument("--bands", type=int, default=6)
    m6.add_argument("--start")
    m6.add_argument("--end")
    m6.add_argument("--replace", action="store_true")
    m6.add_argument("--passes", type=int)
    m6.set_defaults(func=commands.cmd_mix_carve)
    m7 = mx.add_parser("tame", help="消固定共振峰")
    m7.add_argument("tracks", nargs="+")
    m7.add_argument("--min-excess", type=float, default=6)
    m7.add_argument("--max-cut", type=float, default=6)
    m7.add_argument("--max-bands", type=int, default=5)
    m7.add_argument("--start")
    m7.add_argument("--end")
    m7.set_defaults(func=commands.cmd_mix_tame)
    m8 = mx.add_parser("compress", help="量出来的压缩器")
    m8.add_argument("track")
    m8.add_argument("--style", choices=["vocal", "drums", "bass", "bus", "gentle"], default="vocal")
    m8.add_argument("--gr", type=float, default=3, help="目标压缩量 dB")
    m8.add_argument("--ratio", type=float)
    m8.add_argument("--attack", type=float)
    m8.add_argument("--release", type=float)
    m8.add_argument("--start")
    m8.add_argument("--end")
    m8.set_defaults(func=commands.cmd_mix_compress)
    m9 = mx.add_parser("ride", help="像工程师那样骑推子")
    m9.add_argument("track")
    m9.add_argument("--start", type=int, required=True)
    m9.add_argument("--end", type=int, required=True)
    m9.add_argument("--lufs", type=float, default=-23)
    m9.add_argument("--max-db", type=float, default=6)
    m9.add_argument("--step", type=float, default=0.25)
    m9.set_defaults(func=commands.cmd_mix_ride)
    m10 = mx.add_parser("lows", help="清理低频堆积")
    m10.add_argument("--tracks")
    m10.add_argument("--keep-pct", type=float)
    m10.add_argument("--start")
    m10.add_argument("--end")
    m10.set_defaults(func=commands.cmd_mix_lows)
    m11 = mx.add_parser("reverb", help="一把混响做前后层次")
    m11.add_argument("--tracks")
    m11.add_argument("--layers", help="JSON 分层配置")
    m11.add_argument("--levels", help="JSON 发送量配置")
    m11.add_argument("--reverb")
    m11.add_argument("--plugin")
    m11.add_argument("--predelay")
    m11.set_defaults(func=commands.cmd_mix_reverb)
    m12 = mx.add_parser("delay", help="延迟对齐拍子")
    m12.add_argument("track")
    m12.add_argument("--note", required=True, help="如 1/4、1/8.、1/8T")
    m12.add_argument("--right-note")
    m12.add_argument("--insert", type=int)
    m12.add_argument("--feedback", type=float)
    m12.add_argument("--mix-pct", type=float)
    m12.add_argument("--bar", type=int)
    m12.set_defaults(func=commands.cmd_mix_delay)
    m13 = mx.add_parser("phase", help="对齐同源多轨相位")
    m13.add_argument("reference")
    m13.add_argument("--tracks", required=True)
    m13.add_argument("--max-ms", type=float, default=10)
    m13.add_argument("--start")
    m13.add_argument("--end")
    m13.set_defaults(func=commands.cmd_mix_phase)
    m14 = mx.add_parser("timing", help="检查各轨对拍情况")
    m14.add_argument("--tracks")
    m14.add_argument("--start")
    m14.add_argument("--end")
    m14.add_argument("--grid", default="1/16")
    m14.add_argument("--reference")
    m14.set_defaults(func=commands.cmd_mix_timing)
    m15 = mx.add_parser("mono", help="单声道兼容性检查")
    m15.add_argument("--start")
    m15.add_argument("--end")
    m15.set_defaults(func=commands.cmd_mix_mono)
    m16 = mx.add_parser("gainmatch", help="响度匹配插件前后（公平 A/B）")
    m16.add_argument("track")
    m16.add_argument("insert", type=int)
    m16.add_argument("--start")
    m16.add_argument("--end")
    m16.add_argument("--apply", action="store_true")
    m16.set_defaults(func=commands.cmd_mix_gainmatch)
    m17 = mx.add_parser("name", help="按内容给默认名轨道改名（Audio 01→Kick…）")
    m17.add_argument("--tracks")
    m17.add_argument("--overwrite", action="store_true")
    m17.set_defaults(func=commands.cmd_mix_name)
    sp.set_defaults(func=commands.cmd_mix_check)

    # ---- 母带 / 分析
    sp = add("master", "母带：按目标响度压限")
    sp.add_argument("--lufs", type=float, default=-14)
    sp.add_argument("--ceiling", type=float, default=-1)
    sp.add_argument("--start")
    sp.add_argument("--end")
    sp.add_argument("--limiter")
    sp.add_argument("--passes", type=int)
    sp.add_argument("--tolerance", type=float)
    sp.set_defaults(func=commands.cmd_master)

    sp = add("qc", "交付 QC：格式/响度/真峰值")
    sp.add_argument("--start")
    sp.add_argument("--end")
    sp.add_argument("--file", help="或直接查一个 WAV")
    sp.set_defaults(func=commands.cmd_qc)

    sp = add("analyze", "分析 WAV（响度/频谱/音高，不用开 Cubase）")
    sp.add_argument("path")
    sp.set_defaults(func=commands.cmd_analyze)

    sp = add("songmap", "给整首歌建地图：速度/小节网格/段落")
    sp.add_argument("path")
    sp.add_argument("--bpm", type=float)
    sp.add_argument("--chords", action="store_true")
    sp.set_defaults(func=commands.cmd_songmap)

    sp = add("compare", "拿参考曲对比当前工程（编曲层面）")
    sp.add_argument("reference")
    sp.add_argument("--bpm", type=float)
    sp.add_argument("--start", type=int)
    sp.add_argument("--end", type=int)
    sp.set_defaults(func=commands.cmd_compare)

    # ---- 其他
    sp = add("run", "执行 Cubase 快捷键命令（按名字）")
    sp.add_argument("command", help="如 'Project/Duplicate Tracks'")
    sp.set_defaults(func=commands.cmd_run_command)

    sp = add("keys", "搜索 Cubase 快捷键命令")
    sp.add_argument("query")
    sp.add_argument("--limit", type=int)
    sp.set_defaults(func=commands.cmd_keys)

    sp = add("batch", "一次跑多个工具")
    sp.add_argument("steps", nargs="?", help="JSON 数组，如 [{'tool':'cubase_set_transport','args':{'action':'play'}}]")
    sp.add_argument("--file", help="或从文件读 JSON")
    sp.add_argument("--keep-going", action="store_true", help="出错继续")
    sp.set_defaults(func=commands.cmd_batch)

    sp = add("direct", "底层对象树直连：direct tree|params|call")
    dr = sp.add_subparsers(dest="action")
    g1 = dr.add_parser("tree")
    g1.add_argument("--obj", type=int)
    g1.add_argument("--depth", type=int, default=1)
    g1.set_defaults(func=commands.cmd_direct)
    g2 = dr.add_parser("params")
    g2.add_argument("--obj", type=int, required=True)
    g2.set_defaults(func=commands.cmd_direct)
    g3 = dr.add_parser("call")
    g3.add_argument("--obj", type=int, required=True)
    g3.add_argument("--fn", required=True)
    g3.add_argument("--args", dest="direct_args", help="JSON 数组")
    g3.set_defaults(func=commands.cmd_direct)
    sp.set_defaults(func=_need_sub)

    sp = add("dialog", "点 Cubase 弹出的对话框按钮")
    sp.add_argument("button", help="如 保存/不保存/激活")
    sp.add_argument("--title")
    sp.set_defaults(func=commands.cmd_dialog)

    # ---- 技能
    sp = add("skill", "技能：skill list|show|search|fetch|remove|run（可随时去 GitHub 找）")
    sk = sp.add_subparsers(dest="s_action")
    k1 = sk.add_parser("list")
    k1.set_defaults(func=cmd_skills_list)
    k2 = sk.add_parser("show")
    k2.add_argument("name")
    k2.add_argument("--all", action="store_true")
    k2.set_defaults(func=cmd_skills_show)
    k3 = sk.add_parser("search", help="在 GitHub 搜技能")
    k3.add_argument("query")
    k3.add_argument("--limit", type=int, default=15)
    k3.set_defaults(func=cmd_skills_search)
    k4 = sk.add_parser("fetch", help="从 GitHub 拉技能（owner/repo）")
    k4.add_argument("repo")
    k4.add_argument("--branch", default="main")
    k4.add_argument("--force", action="store_true")
    k4.set_defaults(func=cmd_skills_fetch)
    k5 = sk.add_parser("remove")
    k5.add_argument("name")
    k5.set_defaults(func=cmd_skills_remove)
    k6 = sk.add_parser("run", help="运行技能的 run.py / run.cmd")
    k6.add_argument("name")
    k6.add_argument("rest", nargs=argparse.REMAINDER)
    k6.set_defaults(func=cmd_skills_run)
    sp.set_defaults(func=cmd_skills_list)

    # ---- 帮助
    sp = add("help", "看用法：help 或 help <命令>")
    sp.add_argument("topic", nargs="?")
    sp.set_defaults(func=cmd_cli_help)

    # ---- REPL
    sp = add("repl", "交互模式：敲命令聊天式干活，exit 退出", parents=[])
    sp.set_defaults(func=cmd_repl)

    return p


def cmd_cli_help(ns) -> int:
    parser = build_parser()
    if ns.topic:
        choices = getattr(getattr(parser, "_subparsers", None), "_group_actions", [None])[0].choices if hasattr(parser, "_subparsers") else {}
        subp = choices.get(ns.topic)
        if subp is None:
            raise CLIError(f"没有这个命令：{ns.topic}。敲 cubase help 看全部命令。")
        subp.print_help()
    else:
        parser.print_help()
    return 0


# ---- 技能与 REPL 的分发（避免 skills.py 依赖 argparse 细节） ----

def cmd_skills_list(ns) -> int:
    skills.cmd_list()
    return 0


def cmd_skills_show(ns) -> int:
    skills.cmd_show(ns.name, ns.all)
    return 0


def cmd_skills_search(ns) -> int:
    skills.cmd_search(ns.query, ns.limit)
    return 0


def cmd_skills_fetch(ns) -> int:
    skills.cmd_fetch(ns.repo, ns.branch, ns.force)
    return 0


def cmd_skills_remove(ns) -> int:
    skills.cmd_remove(ns.name, ns.yes)
    return 0


def cmd_skills_run(ns) -> int:
    return skills.cmd_run(ns.name, ns.rest)


def cmd_repl(ns) -> int:
    from . import repl

    return repl.repl()


def _need_sub(ns) -> None:
    raise CLIError(f"这个命令还差子命令，敲 cubase help {ns.cmd} 看有哪些。")


def _strip_repl_tools(ns) -> None:
    """tool 子命令的 REMAINDER 会把开关吞掉，这里捞回来。"""
    rest = getattr(ns, "rest", None)
    if not rest:
        return
    kept: list[str] = []
    i = 0
    while i < len(rest):
        piece = rest[i]
        if piece == "--dry":
            ns.dry = True
        elif piece == "--yes":
            ns.yes = True
        elif piece == "--raw":
            ns.raw = True
        elif piece == "--schema":
            ns.schema = True
        elif piece == "--json" and i + 1 < len(rest):
            ns.json = rest[i + 1]
            i += 1
        else:
            kept.append(piece)
        i += 1
    ns.rest = kept


def run(argv: list[str]) -> int:
    parser = build_parser()
    try:
        ns = parser.parse_args(argv)
    except SystemExit as e:
        code = e.code
        return code if isinstance(code, int) else 1
    if getattr(ns, "no_color", False):
        fmt.USE_COLOR = False
    _strip_repl_tools(ns)
    func: Callable = getattr(ns, "func", None)
    if func is None:
        if ns.cmd is not None:
            raise CLIError(f"这个命令还差子命令/参数。敲 cubase help {ns.cmd} 看用法。")
        return commands.cmd_status(ns)
    try:
        code = func(ns)
    except KeyboardInterrupt:
        print("\n已中断")
        return 130
    return code if isinstance(code, int) else 0


def main() -> None:
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    if os.name == "nt":
        os.system("")  # 打开 Windows 控制台的 ANSI 转义
    if not sys.argv[1:]:
        sys.exit(commands.cmd_status(__import__("argparse").Namespace(dry=False, yes=False, raw=False)))
    try:
        code = run(sys.argv[1:])
    except CLIError as e:
        print(fmt.paint("red", "✗ " + str(e)))
        code = 2
    sys.exit(code)


if __name__ == "__main__":
    main()
