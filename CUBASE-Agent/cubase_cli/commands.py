"""高层命令：把 cubase-ai-bridge 的 108 个工具包装成顺手的一句话命令。

每个 cmd_xxx(ns) 接收 argparse 的 namespace，组装工具参数，调用 bridge.call 并渲染结果。
"""
from __future__ import annotations

import json
import sys
from typing import Any

from . import bridge, format as fmt

_MISS = object()


def _props(name: str) -> set:
    t = bridge.schema(name)
    return set((t.inputSchema.get("properties") or {}).keys()) if t else set()


def run(ns, tool: str, args: dict[str, Any]) -> int:
    """调用工具并渲染。ns 里的 --dry/--yes/--raw 全局开关在这里生效。"""
    props = _props(tool)
    if getattr(ns, "dry", False) and "dry_run" in props:
        args["dry_run"] = True
    if getattr(ns, "yes", False) and "confirm" in props:
        args["confirm"] = True
    return fmt.render_envelope(bridge.call(tool, args), raw=getattr(ns, "raw", False))


def _csv(s: str | None) -> list[str]:
    return [x.strip() for x in s.split(",") if x.strip()] if s else []


def _json(s: str, what: str) -> Any:
    try:
        return json.loads(s)
    except json.JSONDecodeError as e:
        sys.exit(f"--{what} 不是合法 JSON：{e}")


def _find_key(obj: Any, keys: tuple[str, ...]) -> Any:
    if isinstance(obj, dict):
        for k, v in obj.items():
            kk = str(k).lower().replace("-", "_")
            if any(c == kk or kk.endswith(c) for c in keys):
                return v
        for v in obj.values():
            r = _find_key(v, keys)
            if r is not _MISS:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = _find_key(v, keys)
            if r is not _MISS:
                return r
    return _MISS


def _flag(v: Any) -> bool:
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v != 0
    if isinstance(v, str):
        return v.strip().lower() in ("on", "true", "1", "yes", "enabled")
    return False


def _num(v: Any) -> float | None:
    try:
        return float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- 状态总览 --

def cmd_status(ns) -> int:
    env = bridge.call("cubase_bridge_status", {})
    if not env.get("ok"):
        fmt.render_envelope(env)
        print()
        print(fmt.dim("接线提示：loopMIDI 需有 AIBRIDGE_TO_CUBASE / AIBRIDGE_FROM_CUBASE 两个端口；"
                      "Cubase 里启用脚本 'CubaseAIBridge AIBridge'。运行 cubase doctor 自检。"))
        return 1
    print(fmt.bold("═══ Cubase 桥接 ═══"))
    fmt.render_observed(env.get("observed"))
    env2 = bridge.call("cubase_get_transport", {})
    if env2.get("ok"):
        print()
        print(fmt.bold("走带"))
        fmt.render_observed(env2.get("observed"))
    return 0


def cmd_doctor(ns) -> int:
    bridge.doctor()
    return 0


def cmd_config_set(ns) -> int:
    cfg = {}
    if bridge.CONFIG_FILE.is_file():
        try:
            cfg = json.loads(bridge.CONFIG_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            cfg = {}
    cfg["bridge"] = ns.path
    bridge.CONFIG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    print(fmt.paint("green", "✓ bridge 路径已写入") + f" {bridge.CONFIG_FILE}")
    print(f"  现在指向：{bridge.bridge_root()}")
    return 0


def cmd_config_show(ns) -> int:
    print(f"bridge 目录：{bridge.bridge_root()}  " + ("（默认）" if not bridge.CONFIG_FILE.is_file() else "（config 文件）"))
    print(f"skills 目录：{__import__('cubase_cli.skills', fromlist=['SKILLS_DIR']).SKILLS_DIR}")
    print(f"环境变量：CUBASE_BRIDGE（改 bridge）、CUBASE_SKILLS（改技能目录）、NO_COLOR（去颜色）")
    return 0


# ---------------------------------------------------------------- 工具目录 --

_ALIAS = {
    "混音": "mix", "母带": "master", "鼓": "drum", "贝斯": "bass", "和弦": "chord", "走带": "transport",
    "工程": "project", "导出": "export", "导入": "import", "插件": "plugin", "轨道": "track", "音色": "sound",
    "预设": "preset", "自动化": "automation", "响度": "loudness", "速度": "tempo", "音频": "audio", "midi": "midi",
    "循环": "loop", "删除": "remove", "复制": "duplicate", "快照": "snapshot", "检查": "check", "分析": "analyze",
    "压缩": "compress", "均衡": "eq", "发送": "send", "混响": "reverb", "延迟": "delay", "相位": "phase",
    "采样": "sample", "编曲": "arrang", "节奏": "timing", "转调": "modulate",
}


def _match_tool(n: str, kw: str | None) -> bool:
    if not kw:
        return True
    t = bridge.schema(n)
    hay = (n + " " + (t.description or "")).lower()
    terms = [kw.lower()]
    for zh, en in _ALIAS.items():
        if zh in kw:
            terms.append(en)
    return any(term in hay for term in terms)


def cmd_tools(ns) -> int:
    from .format import dim, paint, table

    matched = [n for n in bridge.names() if _match_tool(n, ns.kw)]
    if ns.schema:
        for n in matched:
            t = bridge.schema(n)
            print(f"### {n}")
            print(t.description)
            print(json.dumps(t.inputSchema, ensure_ascii=False, indent=2))
            print()
        return 0
    rows = []
    for n in matched:
        t = bridge.schema(n)
        first = (t.description or "").splitlines()[0] if t and t.description else ""
        z = bridge.zone(n)
        color = {"green": "green", "yellow": "yellow", "red": "red"}.get(z, "gray")
        rows.append([n, first[:70], paint(color, z)])
    print(table(["工具（共 %d 个，命中 %d）" % (len(bridge.names()), len(matched)), "一句话说明", "区域"], rows))
    if not ns.kw:
        print()
        print(dim("cubase tool <工具名> key=value… 直连任意工具；cubase tools <关键词> 过滤（支持 混音/鼓/母带 等中文）；--schema 看完整参数。"))
    else:
        print()
        print(dim(f"cubase tool <工具名> key=value… 直连；--schema 看完整参数。"))
    return 0


def cmd_tool(ns) -> int:
    t = bridge.schema(ns.name)
    if t is None:
        sys.exit(f"✗ 没有这个工具：{ns.name}\n  cubase tools 列出全部，cubase tools <关键词> 过滤。")
    if ns.schema:
        print(t.description)
        print(json.dumps(t.inputSchema, ensure_ascii=False, indent=2))
        return 0
    if ns.json is not None:
        args = _json(ns.json, "json")
    else:
        args = {}
        for piece in ns.rest:
            if "=" in piece:
                k, v = piece.split("=", 1)
                vv: Any = v
                try:
                    vv = json.loads(v)
                except json.JSONDecodeError:
                    pass
                if k in args:
                    args[k] = args[k] + [vv] if isinstance(args[k], list) else [args[k], vv]
                else:
                    args[k] = vv
            else:
                args[piece] = True
    if ns.dry and "dry_run" in _props(ns.name):
        args["dry_run"] = True
    if ns.yes and "confirm" in _props(ns.name):
        args["confirm"] = True
    return fmt.render_envelope(bridge.call(ns.name, args), raw=ns.raw)


# ---------------------------------------------------------------- 走带 ------

def cmd_transport(ns): return run(ns, "cubase_get_transport", {})
def cmd_play(ns): return run(ns, "cubase_set_transport", {"action": "play"})
def cmd_stop(ns): return run(ns, "cubase_set_transport", {"action": "stop"})
def cmd_rec(ns):
    args = {"action": "record"}
    if getattr(ns, "confirm", False):
        args["confirm_record"] = True
    return run(ns, "cubase_set_transport", args)


def cmd_cycle(ns):
    if ns.on is None:
        env = bridge.call("cubase_get_transport", {})
        ns.on = not _flag(_find_key(env.get("observed"), ("cycle", "cycle_on")))
    return run(ns, "cubase_set_transport", {"action": "cycle_on" if ns.on else "cycle_off"})


def cmd_click(ns):
    if ns.on is None:
        env = bridge.call("cubase_get_transport", {})
        ns.on = not _flag(_find_key(env.get("observed"), ("metronome", "click", "click_on")))
    return run(ns, "cubase_set_transport", {"action": "metronome_on" if ns.on else "metronome_off"})


def cmd_goto(ns): return run(ns, "cubase_set_transport", {"position": ns.pos})


def cmd_loc(ns):
    args = {"cycle_left": ns.left, "cycle_right": ns.right}
    return run(ns, "cubase_set_transport", args)


def cmd_tempo(ns):
    if ns.bpm is None:
        return cmd_transport(ns)
    return run(ns, "cubase_set_transport", {"tempo_bpm": ns.bpm})


# ---------------------------------------------------------------- 混音台 ----

def cmd_mixer(ns):
    args = {"include_empty": True} if ns.all else {}
    return run(ns, "cubase_list_channels", args)


def cmd_meters(ns):
    return run(ns, "cubase_get_meters", {})


def cmd_fader(ns):
    return run(ns, "cubase_set_channel", {"channel": ns.channel, "volume_db": ns.db})


def cmd_mute(ns):
    return run(ns, "cubase_set_channel", {"channel": ns.channel, "mute": ns.on})


def cmd_solo(ns):
    return run(ns, "cubase_set_channel", {"channel": ns.channel, "solo": ns.on})


def cmd_pan(ns):
    return run(ns, "cubase_set_channel", {"channel": ns.channel, "pan": ns.value})


def cmd_arm(ns):
    return run(ns, "cubase_set_channel", {"channel": ns.channel, "record_enable": ns.on})


def cmd_add(ns):
    args: dict[str, Any] = {"type": ns.type}
    if ns.name:
        args["name"] = ns.name
    if ns.count:
        args["count"] = ns.count
    return run(ns, "cubase_add_track", args)


def cmd_rename(ns):
    return run(ns, "cubase_rename_track", {"channel": ns.channel, "name": ns.name})


def cmd_dup(ns):
    args: dict[str, Any] = {"channel": ns.channel}
    if ns.name:
        args["name"] = ns.name
    return run(ns, "cubase_duplicate_track", args)


def cmd_rm(ns):
    if not ns.yes:
        sys.exit(fmt.paint("red", "删除轨道会连同内容和设置一起删掉。确认的话加 --yes。"))
    return run(ns, "cubase_remove_track", {"channel": ns.channel, "confirm": True})


# ---------------------------------------------------------------- 工程 ------

def cmd_project_info(ns):
    return run(ns, "cubase_list_projects", {})


def cmd_project_open(ns):
    args: dict[str, Any] = {"path": ns.path, "close_others": not ns.keep}
    if ns.others:
        args["others"] = ns.others
    if ns.rate:
        args["sample_rate"] = ns.rate
    return run(ns, "cubase_open_project", args)


def cmd_project_new(ns):
    args: dict[str, Any] = {"name": ns.name}
    if ns.folder:
        args["folder"] = ns.folder
    if ns.template:
        args["template"] = ns.template
    return run(ns, "cubase_new_project", args)


def cmd_project_save(ns):
    return run(ns, "cubase_save_project", {})


def cmd_project_close(ns):
    args: dict[str, Any] = {}
    if ns.save:
        args["save"] = True
    elif ns.discard:
        args["save"] = False
    return run(ns, "cubase_close_project", args)


def cmd_project_check(ns):
    return run(ns, "cubase_project_check", {"deep": bool(ns.deep)})


def cmd_project_report(ns):
    args: dict[str, Any] = {"chords": ns.chords, "mix": ns.mix}
    if ns.path:
        args["path"] = ns.path
    return run(ns, "cubase_project_report", args)


def cmd_ckpt(ns):
    args: dict[str, Any] = {"action": ns.action}
    if ns.name:
        args["name"] = ns.name
    if ns.overwrite:
        args["overwrite"] = True
    return run(ns, "cubase_checkpoint", args)


def cmd_snap(ns):
    if ns.action == "save":
        args: dict[str, Any] = {"name": ns.name}
        if ns.overwrite:
            args["overwrite"] = True
        return run(ns, "cubase_snapshot_save", args)
    if ns.action == "list":
        return run(ns, "cubase_snapshot_list", {})
    if ns.action == "diff":
        args = {"a": ns.a}
        if ns.b:
            args["b"] = ns.b
        return run(ns, "cubase_snapshot_diff", args)
    return run(ns, "cubase_snapshot_restore", {"name": ns.name, "confirm": ns.yes})


# ---------------------------------------------------------------- 插件 ------

def cmd_plugins(ns):
    args: dict[str, Any] = {}
    if ns.query:
        args["query"] = ns.query
    if ns.vendor:
        args["vendor"] = ns.vendor
    if ns.limit:
        args["limit"] = ns.limit
    return run(ns, "cubase_list_plugins", args)


def cmd_insert_list(ns):
    return run(ns, "cubase_list_inserts", {"channel": ns.channel})


def cmd_insert_load(ns):
    args: dict[str, Any] = {"channel": ns.channel, "plugin": ns.plugin}
    if ns.slot:
        args["slot"] = ns.slot
    if ns.vendor:
        args["vendor"] = ns.vendor
    if ns.replace:
        args["replace"] = True
    return run(ns, "cubase_load_plugin", args)


def cmd_insert_state(ns):
    args: dict[str, Any] = {"channel": ns.channel, "insert": ns.slot}
    if ns.state == "on":
        args["on"] = True
    elif ns.state == "off":
        args["on"] = False
    elif ns.state == "bypass":
        args["bypass"] = True
    else:
        args["bypass"] = False
    return run(ns, "cubase_set_insert_state", args)


def cmd_insert_remove(ns):
    if not ns.yes:
        sys.exit(fmt.paint("red", "移除插件会丢掉它的设置。确认的话加 --yes。"))
    return run(ns, "cubase_remove_plugin", {"channel": ns.channel, "insert": ns.slot, "confirm": True})


def cmd_insert_params(ns):
    args: dict[str, Any] = {"channel": ns.channel, "insert": ns.slot}
    if ns.query:
        args["query"] = ns.query
    if ns.limit:
        args["limit"] = ns.limit
    return run(ns, "cubase_get_plugin_params", args)


def cmd_insert_set(ns):
    v: Any = ns.value
    n = _num(v)
    if n is not None:
        v = n
    return run(ns, "cubase_set_plugin_param", {"channel": ns.channel, "insert": ns.slot, "param": ns.param, "value": v})


def cmd_strip(ns):
    return run(ns, "cubase_get_channel_strip", {"channel": ns.channel})


def cmd_eq(ns):
    args: dict[str, Any] = {"channel": ns.channel, "band": ns.band}
    if ns.gain is not None:
        args["gain_db"] = ns.gain
    if ns.freq is not None:
        args["freq_hz"] = ns.freq
    if ns.q is not None:
        args["q"] = ns.q
    if ns.type:
        args["type"] = ns.type
    if ns.on:
        args["on"] = True
    elif ns.off:
        args["on"] = False
    return run(ns, "cubase_set_channel_eq", args)


def cmd_filter(ns):
    args: dict[str, Any] = {"channel": ns.channel}
    if ns.pre_gain is not None:
        args["pre_gain_db"] = ns.pre_gain
    if ns.lowcut:
        args["low_cut"] = ns.lowcut != "off"
        if _num(ns.lowcut):
            args["low_cut_hz"] = _num(ns.lowcut)
    if ns.highcut:
        args["high_cut"] = ns.highcut != "off"
        if _num(ns.highcut):
            args["high_cut_hz"] = _num(ns.highcut)
    if ns.phase:
        args["phase_invert"] = True
    return run(ns, "cubase_set_channel_filter", args)


def cmd_send(ns):
    args: dict[str, Any] = {"channel": ns.channel, "send": ns.send}
    if ns.level is not None:
        args["level_db"] = ns.level
    if ns.on:
        args["on"] = True
    elif ns.off:
        args["on"] = False
    if ns.pre:
        args["pre_fader"] = True
    return run(ns, "cubase_set_send", args)


def cmd_bus(ns):
    args: dict[str, Any] = {"channel": ns.channel, "type": ns.type, "name": ns.name}
    if ns.plugin:
        args["plugin"] = ns.plugin
    return run(ns, "cubase_create_bus", args)


def cmd_sounds(ns):
    args: dict[str, Any] = {"channel": ns.channel}
    if ns.insert:
        args["insert"] = ns.insert
    return run(ns, "cubase_list_sounds", args)


def cmd_preset(ns):
    args: dict[str, Any] = {"channel": ns.channel, "insert": ns.insert}
    if ns.action == "list":
        if ns.words:
            args["words"] = ns.words
        return run(ns, "cubase_list_presets", args)
    if ns.action == "save":
        args["name"] = ns.name
        if ns.folder:
            args["folder"] = ns.folder
        if ns.overwrite:
            args["overwrite"] = True
        return run(ns, "cubase_save_preset", args)
    args["preset"] = ns.name
    if ns.yes:
        args["confirm"] = True
    return run(ns, "cubase_load_preset", args)


def cmd_chain(ns):
    args: dict[str, Any] = {"action": ns.action}
    if ns.channel:
        args["channel"] = ns.channel
    if ns.from_channel:
        args["from_channel"] = ns.from_channel
    if ns.name:
        args["name"] = ns.name
    if ns.strip:
        args["strip"] = True
    if ns.overwrite:
        args["overwrite"] = True
    return run(ns, "cubase_fx_chain", args)


# ---------------------------------------------------------------- 导入导出 --

def cmd_import(ns):
    p = ns.path.lower()
    if p.endswith((".mid", ".midi")):
        args: dict[str, Any] = {"path": ns.path}
        return run(ns, "cubase_import_midi", args)
    args = {"path": ns.path}
    if ns.to:
        args["channel"] = ns.to
    if ns.at:
        args["position"] = ns.at
    return run(ns, "cubase_import_audio", args)


def cmd_export_midi(ns):
    args: dict[str, Any] = {"path": ns.path}
    if ns.tracks:
        args["tracks"] = _csv(ns.tracks)
    if ns.start:
        args["start"] = ns.start
    if ns.end:
        args["end"] = ns.end
    return run(ns, "cubase_export_midi", args)


def cmd_export_mixdown(ns):
    args: dict[str, Any] = {}
    for cli_k, tool_k in (("name", "name"), ("start", "start"), ("end", "end"), ("folder", "folder")):
        v = getattr(ns, cli_k, None)
        if v is not None:
            args[tool_k] = v
    if getattr(ns, "analyze", False):
        args["analyze"] = True
    return run(ns, "cubase_export_mixdown", args)


def cmd_export_stems(ns):
    args: dict[str, Any] = {}
    if ns.tracks:
        args["tracks"] = "all" if ns.tracks == "all" else _csv(ns.tracks)
    if ns.start:
        args["start"] = ns.start
    if ns.end:
        args["end"] = ns.end
    if ns.folder:
        args["folder"] = ns.folder
    if ns.mix:
        args["mix"] = True
    if ns.analyze:
        args["analyze"] = True
    return run(ns, "cubase_export_stems", args)


def cmd_export_loop(ns):
    args: dict[str, Any] = {"start": ns.start, "end": ns.end}
    if ns.tail:
        args["tail_bars"] = ns.tail
    if ns.track:
        args["track"] = ns.track
    if ns.name:
        args["name"] = ns.name
    if ns.folder:
        args["folder"] = ns.folder
    return run(ns, "cubase_export_loop", args)


def cmd_deliver(ns):
    args: dict[str, Any] = {}
    if ns.folder:
        args["folder"] = ns.folder
    if ns.start:
        args["start"] = ns.start
    if ns.end:
        args["end"] = ns.end
    if ns.lufs is not None:
        args["master_lufs"] = ns.lufs
    if ns.ceiling is not None:
        args["ceiling_dbtp"] = ns.ceiling
    if ns.stems:
        args["stems"] = True
    if ns.midi:
        args["midi"] = True
    return run(ns, "cubase_deliver", args)


# ---------------------------------------------------------------- 编曲 ------

def _track_spec(s: str) -> Any:
    if s.startswith("{"):
        return _json(s, "tracks")
    parts = s.split(":")
    if len(parts) == 1:
        return parts[0]
    spec: dict[str, Any] = {"name": parts[0], "type": parts[1]}
    if len(parts) > 2:
        spec["instrument"] = parts[2]
    return spec


def cmd_song(ns):
    args: dict[str, Any] = {}
    if ns.tempo:
        args["tempo"] = ns.tempo
    if ns.sig:
        args["signature"] = ns.sig
    if ns.sections:
        args["sections"] = _csv(ns.sections)
    if ns.tracks:
        args["tracks"] = [_track_spec(t) for t in _csv(ns.tracks)]
    if ns.reverb:
        args["reverb"] = {"from": _csv(ns.reverb)}
    return run(ns, "cubase_setup_song", args)


def _drums_obj(s: str) -> dict:
    if "=" not in s:
        return {"kick": s.strip()}
    out = {}
    for piece in s.split(","):
        if "=" in piece:
            k, v = piece.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def cmd_write(ns):
    args: dict[str, Any] = {"track": ns.track}
    for cli_k, tool_k in (("bar", "bar"), ("chords", "chords"), ("bass", "bass"), ("notes", "notes"),
                          ("style", "style"), ("rate", "rate"), ("voicing", "voicing"), ("octave", "octave"),
                          ("bass_octave", "bass_octave"), ("steps", "steps"), ("swing", "swing"),
                          ("repeat", "repeat"), ("velocity", "velocity"), ("new", "new_track"),
                          ("instrument", "instrument"), ("counter_to", "counter_to"), ("bass_follow", "bass_follow"),
                          ("midi_file", "midi_file"), ("sustain", "sustain")):
        v = getattr(ns, cli_k, None)
        if v is not None:
            args[tool_k] = v
    if ns.drums:
        args["drums"] = _drums_obj(ns.drums)
    return run(ns, "cubase_write_midi", args)


def cmd_drums(ns):
    args: dict[str, Any] = {"track": ns.track, "pattern": _drums_obj(ns.pattern)}
    for cli_k, tool_k in (("bar", "bar"), ("repeat", "repeat"), ("steps", "steps"), ("swing", "swing"),
                          ("gain", "gain_db"), ("seed", "seed")):
        v = getattr(ns, cli_k, None)
        if v is not None:
            args[tool_k] = v
    if ns.kit:
        args["kit"] = _json(ns.kit, "kit")
    return run(ns, "cubase_drum_loop", args)


def cmd_fill(ns):
    args: dict[str, Any] = {"track": ns.track}
    for cli_k, tool_k in (("at", "at"), ("style", "style"), ("beats", "beats"), ("crash", "crash")):
        v = getattr(ns, cli_k, None)
        if v is not None:
            args[tool_k] = v
    return run(ns, "cubase_drum_fill", args)


def cmd_riser(ns):
    args: dict[str, Any] = {"kind": ns.kind}
    for cli_k, tool_k in (("at", "at"), ("bars", "bars"), ("track", "track"), ("gain", "gain_db")):
        v = getattr(ns, cli_k, None)
        if v is not None:
            args[tool_k] = v
    return run(ns, "cubase_transition_fx", args)


def cmd_chords(ns):
    if ns.action == "write":
        return run(ns, "cubase_write_chords", {"chords": ns.chords, **({"bar": ns.bar} if ns.bar else {})})
    if ns.action == "read":
        args: dict[str, Any] = {}
        if ns.frm:
            args["from_bar"] = ns.frm
        if ns.to:
            args["to_bar"] = ns.to
        return run(ns, "cubase_read_chords", args)
    args: dict[str, Any] = {"track": ns.track}
    if ns.frm:
        args["from_bar"] = ns.frm
    if ns.to:
        args["to_bar"] = ns.to
    if ns.write:
        args["write"] = True
    return run(ns, "cubase_chords_from_audio", args)


def cmd_harmony(ns):
    args: dict[str, Any] = {}
    if ns.tracks:
        args["tracks"] = _csv(ns.tracks)
    if ns.frm:
        args["from_bar"] = ns.frm
    if ns.to:
        args["to_bar"] = ns.to
    if ns.per:
        args["per"] = ns.per
    return run(ns, "cubase_analyze_harmony", args)


def cmd_harmony_check(ns):
    args: dict[str, Any] = {}
    if ns.tracks:
        args["tracks"] = _csv(ns.tracks)
    if ns.frm:
        args["from_bar"] = ns.frm
    if ns.to:
        args["to_bar"] = ns.to
    if ns.key:
        args["key"] = ns.key
    if ns.parallels:
        args["parallels"] = True
    return run(ns, "cubase_check_harmony", args)


def cmd_midiedit(ns):
    args: dict[str, Any] = {"track": ns.track, "from_bar": ns.frm}
    for cli_k, tool_k in (("to", "to_bar"), ("transpose", "transpose"), ("quantize", "quantize"),
                          ("strength", "strength"), ("velocity", "velocity"), ("velocity_scale", "velocity_scale"),
                          ("velocity_add", "velocity_add"), ("humanize_t", "humanize_timing"),
                          ("humanize_v", "humanize_velocity"), ("length", "length"), ("scale", "scale"),
                          ("harmonize", "harmonize"), ("strum", "strum"), ("double", "double"),
                          ("nudge_ms", "nudge_ms"), ("seed", "seed"), ("swing", "swing"),
                          ("groove_from", "groove_from"), ("fold", "fold_range"), ("revoice", "revoice"),
                          ("cleanup", "cleanup"), ("thin", "thin"), ("sustain", "sustain"),
                          ("velocity_compress", "velocity_compress")):
        v = getattr(ns, cli_k, None)
        if v is not None:
            args[tool_k] = v
    return run(ns, "cubase_edit_midi", args)


def cmd_audio2midi(ns):
    args: dict[str, Any] = {"track": ns.track}
    for cli_k, tool_k in (("at", "at"), ("mode", "mode"), ("quantize", "quantize"), ("write_to", "write_to"),
                          ("new", "new_track"), ("instrument", "instrument")):
        v = getattr(ns, cli_k, None)
        if v is not None:
            args[tool_k] = v
    return run(ns, "cubase_audio_to_midi", args)


def cmd_arrange(ns):
    action_map = {"insert": "insert_bars", "delete": "delete_bars", "copy": "copy_bars",
                  "move": "move_bars", "marker": "add_marker"}
    args: dict[str, Any] = {"action": action_map[ns.what]}
    if ns.bar:
        args["bar"] = ns.bar
    if ns.bars:
        args["bars"] = ns.bars
    if ns.frm:
        args["from_bar"] = ns.frm
    if ns.to:
        args["to_bar"] = ns.to
    if ns.dest:
        args["to"] = ns.dest
    if ns.name:
        args["name"] = ns.name
    return run(ns, "cubase_edit_arrangement", args)


def cmd_form(ns):
    args: dict[str, Any] = {"sections": _json(ns.sections, "sections"), "form": _json(ns.form, "form")}
    if ns.at:
        args["at"] = ns.at
    if ns.markers:
        args["markers"] = True
    return run(ns, "cubase_song_form", args)


def cmd_tempomap(ns):
    if ns.tempo is None and ns.sig is None:
        return run(ns, "cubase_read_tempo_map", {})
    args: dict[str, Any] = {}
    if ns.tempo is not None:
        args["tempo"] = ns.tempo
    if ns.sig:
        args["signature"] = ns.sig
    return run(ns, "cubase_set_tempo_map", args)


def cmd_tempomap_follow(ns):
    args: dict[str, Any] = {"track": ns.track}
    for cli_k, tool_k in (("bpm", "bpm"), ("downbeat", "downbeat"), ("resolution", "resolution")):
        v = getattr(ns, cli_k, None)
        if v is not None:
            args[tool_k] = v
    return run(ns, "cubase_follow_tempo", args)


def cmd_clicktrack(ns):
    args: dict[str, Any] = {}
    if ns.frm:
        args["from_bar"] = ns.frm
    if ns.to:
        args["to_bar"] = ns.to
    if ns.name:
        args["name"] = ns.name
    if ns.accent is not None:
        args["accent_db"] = ns.accent
    return run(ns, "cubase_click_track", args)


def cmd_modulate(ns):
    args: dict[str, Any] = {"from_bar": ns.frm, "semitones": ns.semitones,
                            "audio": not ns.no_audio, "chord_track": not ns.no_chords}
    if ns.to:
        args["to_bar"] = ns.to
    if ns.tracks:
        args["tracks"] = _csv(ns.tracks)
    return run(ns, "cubase_modulate", args)


def cmd_render(ns):
    args: dict[str, Any] = {"track": ns.track}
    if ns.bar:
        args["bar"] = ns.bar
    return run(ns, "cubase_render", args)


def cmd_energy(ns):
    args: dict[str, Any] = {}
    if ns.start:
        args["start"] = ns.start
    if ns.end:
        args["end"] = ns.end
    return run(ns, "cubase_energy_map", args)


# ---------------------------------------------------------------- 混音 ------

def cmd_mix_check(ns):
    args: dict[str, Any] = {}
    for cli_k, tool_k in (("start", "start"), ("end", "end"), ("reference", "reference"),
                          ("label", "label"), ("snapshot", "snapshot")):
        v = getattr(ns, cli_k, None)
        if v is not None:
            args[tool_k] = v
    if getattr(ns, "stems", None):
        args["stems"] = _csv(ns.stems)
    if getattr(ns, "keep_stems", False):
        args["keep_stems"] = True
    return run(ns, "cubase_mix_check", args)


def cmd_mix_balance(ns):
    args: dict[str, Any] = {"targets": _json(ns.targets, "targets")}
    for cli_k, tool_k in (("start", "start"), ("end", "end"), ("passes", "passes")):
        v = getattr(ns, cli_k, None)
        if v is not None:
            args[tool_k] = v
    return run(ns, "cubase_balance", args)


def cmd_mix_gain(ns):
    args: dict[str, Any] = {}
    for cli_k, tool_k in (("tracks", "tracks"), ("measure", "measure"), ("target", "target"),
                          ("start", "start"), ("end", "end")):
        v = getattr(ns, cli_k, None)
        if v is not None:
            args[tool_k] = _csv(v) if cli_k == "tracks" else v
    if ns.keep_balance:
        args["keep_balance"] = True
    return run(ns, "cubase_gain_stage", args)


def cmd_mix_spread(ns):
    args: dict[str, Any] = {}
    for cli_k, tool_k in (("tracks", "tracks"), ("width", "width"), ("start", "start"), ("end", "end")):
        v = getattr(ns, cli_k, None)
        if v is not None:
            args[tool_k] = _csv(v) if cli_k == "tracks" else v
    return run(ns, "cubase_spread_pan", args)


def cmd_mix_unmask(ns):
    args: dict[str, Any] = {}
    for cli_k, tool_k in (("tracks", "tracks"), ("priority", "priority"), ("max_cut", "max_cut_db"),
                          ("spread", "spread"), ("start", "start"), ("end", "end")):
        v = getattr(ns, cli_k, None)
        if v is not None:
            args[tool_k] = _csv(v) if cli_k in ("tracks", "priority") else v
    if ns.pan:
        args["pan"] = True
    return run(ns, "cubase_unmask", args)


def cmd_mix_carve(ns):
    args: dict[str, Any] = {"reference": ns.reference}
    for cli_k, tool_k in (("channel", "channel"), ("amount", "amount"), ("max_gain", "max_gain_db"),
                          ("bands", "bands"), ("start", "start"), ("end", "end"), ("passes", "passes")):
        v = getattr(ns, cli_k, None)
        if v is not None:
            args[tool_k] = v
    if ns.replace:
        args["replace"] = True
    return run(ns, "cubase_match_eq", args)


def cmd_mix_tame(ns):
    args: dict[str, Any] = {"tracks": ns.tracks}
    for cli_k, tool_k in (("min_excess", "min_excess_db"), ("max_cut", "max_cut_db"),
                          ("max_bands", "max_bands"), ("start", "start"), ("end", "end")):
        v = getattr(ns, cli_k, None)
        if v is not None:
            args[tool_k] = v
    return run(ns, "cubase_tame_resonances", args)


def cmd_mix_compress(ns):
    args: dict[str, Any] = {"track": ns.track}
    for cli_k, tool_k in (("style", "style"), ("gr", "target_gr_db"), ("ratio", "ratio"),
                          ("attack", "attack_ms"), ("release", "release_ms"), ("start", "start"), ("end", "end")):
        v = getattr(ns, cli_k, None)
        if v is not None:
            args[tool_k] = v
    return run(ns, "cubase_compress", args)


def cmd_mix_ride(ns):
    args: dict[str, Any] = {"track": ns.track, "start": ns.start, "end": ns.end}
    for cli_k, tool_k in (("lufs", "target_lufs"), ("max_db", "max_db"), ("step", "step")):
        v = getattr(ns, cli_k, None)
        if v is not None:
            args[tool_k] = v
    return run(ns, "cubase_ride_volume", args)


def cmd_mix_lows(ns):
    args: dict[str, Any] = {}
    for cli_k, tool_k in (("tracks", "tracks"), ("keep_pct", "keep_pct"), ("start", "start"), ("end", "end")):
        v = getattr(ns, cli_k, None)
        if v is not None:
            args[tool_k] = _csv(v) if cli_k == "tracks" else v
    return run(ns, "cubase_clean_lows", args)


def cmd_mix_reverb(ns):
    args: dict[str, Any] = {}
    for cli_k, tool_k in (("tracks", "tracks"), ("reverb", "reverb"), ("plugin", "plugin"), ("predelay", "predelay")):
        v = getattr(ns, cli_k, None)
        if v is not None:
            args[tool_k] = _csv(v) if cli_k == "tracks" else v
    if ns.layers:
        args["layers"] = _json(ns.layers, "layers")
    if ns.levels:
        args["levels"] = _json(ns.levels, "levels")
    return run(ns, "cubase_reverb_depth", args)


def cmd_mix_delay(ns):
    args: dict[str, Any] = {"track": ns.track, "note": ns.note}
    for cli_k, tool_k in (("right_note", "right_note"), ("insert", "insert"), ("feedback", "feedback_pct"),
                          ("mix_pct", "mix_pct"), ("bar", "bar")):
        v = getattr(ns, cli_k, None)
        if v is not None:
            args[tool_k] = v
    return run(ns, "cubase_sync_delay", args)


def cmd_mix_phase(ns):
    args: dict[str, Any] = {"reference": ns.reference, "tracks": _csv(ns.tracks)}
    for cli_k, tool_k in (("max_ms", "max_ms"), ("start", "start"), ("end", "end")):
        v = getattr(ns, cli_k, None)
        if v is not None:
            args[tool_k] = v
    return run(ns, "cubase_align_phase", args)


def cmd_mix_timing(ns):
    args: dict[str, Any] = {}
    for cli_k, tool_k in (("tracks", "tracks"), ("start", "start"), ("end", "end"),
                          ("grid", "grid"), ("reference", "reference")):
        v = getattr(ns, cli_k, None)
        if v is not None:
            args[tool_k] = _csv(v) if cli_k == "tracks" else v
    return run(ns, "cubase_timing_check", args)


def cmd_mix_mono(ns):
    args: dict[str, Any] = {}
    if ns.start:
        args["start"] = ns.start
    if ns.end:
        args["end"] = ns.end
    return run(ns, "cubase_mono_check", args)


def cmd_mix_gainmatch(ns):
    args: dict[str, Any] = {"track": ns.track, "insert": ns.insert}
    if ns.start:
        args["start"] = ns.start
    if ns.end:
        args["end"] = ns.end
    if ns.apply:
        args["apply"] = True
    return run(ns, "cubase_gain_match", args)


def cmd_mix_name(ns):
    args: dict[str, Any] = {}
    if ns.tracks:
        args["tracks"] = _csv(ns.tracks)
    if ns.overwrite:
        args["overwrite"] = True
    return run(ns, "cubase_name_tracks", args)


# ---------------------------------------------------------------- 母带 ------

def cmd_master(ns):
    args: dict[str, Any] = {}
    for cli_k, tool_k in (("lufs", "target_lufs"), ("ceiling", "ceiling_dbtp"), ("start", "start"),
                          ("end", "end"), ("limiter", "limiter"), ("passes", "max_passes"), ("tolerance", "tolerance")):
        v = getattr(ns, cli_k, None)
        if v is not None:
            args[tool_k] = v
    return run(ns, "cubase_master_loudness", args)


def cmd_qc(ns):
    args: dict[str, Any] = {}
    if ns.start:
        args["start"] = ns.start
    if ns.end:
        args["end"] = ns.end
    if ns.file:
        args["file"] = ns.file
    return run(ns, "cubase_master_qc", args)


def cmd_analyze(ns):
    return run(ns, "cubase_analyze_audio", {"path": ns.path, "musical": True})


def cmd_songmap(ns):
    args: dict[str, Any] = {"path": ns.path}
    if ns.bpm:
        args["bpm"] = ns.bpm
    if ns.chords:
        args["chords"] = True
    return run(ns, "cubase_analyze_song", args)


def cmd_compare(ns):
    args: dict[str, Any] = {"reference": ns.reference}
    if ns.bpm:
        args["reference_bpm"] = ns.bpm
    if ns.start:
        args["start"] = ns.start
    if ns.end:
        args["end"] = ns.end
    return run(ns, "cubase_compare_song", args)


# ---------------------------------------------------------------- 其他 ------

def cmd_run_command(ns):
    args: dict[str, Any] = {"command": ns.command}
    if ns.yes:
        args["confirm"] = True
    return run(ns, "cubase_run_command", args)


def cmd_keys(ns):
    args: dict[str, Any] = {"query": ns.query}
    if ns.limit:
        args["limit"] = ns.limit
    return run(ns, "cubase_search_commands", args)


def cmd_batch(ns):
    if ns.file:
        try:
            steps = json.loads(open(ns.file, encoding="utf-8").read())
        except OSError as e:
            sys.exit(f"读不了 {ns.file}：{e}")
    else:
        steps = _json(ns.steps, "steps")
    return run(ns, "cubase_batch", {"steps": steps, "stop_on_error": not ns.keep_going})


def cmd_direct(ns):
    args: dict[str, Any] = {"action": ns.action}
    if ns.obj is not None:
        args["obj"] = ns.obj
    if ns.depth is not None:
        args["depth"] = ns.depth
    if ns.fn:
        args["fn"] = ns.fn
    if ns.direct_args:
        args["args"] = _json(ns.direct_args, "args")
    return run(ns, "cubase_direct_access", args)


def cmd_dialog(ns):
    args: dict[str, Any] = {"button": ns.button}
    if ns.title:
        args["title"] = ns.title
    return run(ns, "cubase_answer_dialog", args)
