#!/usr/bin/env python3
"""静态体检 VST 插件：判定格式、位数、是否加壳、依赖库、导出符号。

用法:
    python probe_plugin.py <插件路径> [--json out.json]

路径可以是 .dll / .vst / 单个 .vst3 模块，也可以是 .vst3 包目录，
脚本会自动在 Contents/<arch>-win/ 下找到真正的 PE 文件。
"""
import argparse
import json
import math
import os
import sys

import pefile

PACKER_SIGNS = {
    "UPX": ["UPX0", "UPX1", "UPX2", ".UPX0"],
    "VMProtect": [".vmp0", ".vmp1", ".vmp2"],
    "Themida / WinLicense": [".themida", ".tmd", ".winlice"],
    "ASPack": [".aspack", ".adata"],
    "MPRESS": [".MPRESS1", ".MPRESS2", ".MPRESS3"],
    "PECompact": ["PEC2", "PECompact2", ".pec"],
    "Petite": [".petite"],
    "Enigma Protector": [".enigma1", ".enigma2"],
    "Obsidium": [".obsidium", ".obsi"],
    "NSPack": [".nsp0", ".nsp1", ".nsp2"],
    "RLPack": [".rlpack"],
    "MoleBox": [".mbox", ".mbx"],
    "NeoLite": [".neolit"],
    "Armadillo": [".adata"],
    "SafeDisc": [".sdata"],
}

NOTABLE_IMPORTS = {
    "fftw": "FFT 库（说明内部做频域处理：卷积/滤波/频谱类效果）",
    "ipp": "Intel IPP 信号处理库",
    "mkl": "Intel MKL（常见于大规模卷积/FFT）",
    "cudart": "CUDA 运行时（有 GPU 加速）",
    "cublas": "CUDA BLAS",
    "libsndfile": "音频文件 IO",
    "mp3": "MP3 编解码",
    "libmpg123": "MP3 解码",
    "vorbis": "Ogg Vorbis 编解码",
    "flac": "FLAC 编解码",
    "rubberband": "变速变调库",
    "ffmpeg": "音视频处理",
    "python": "内嵌 Python（可能有 .py/.pyc 资源）",
    "lua": "内嵌 Lua 脚本引擎（参数/预设常在里面）",
    "onnx": "内嵌 ONNX 推理（AI 类效果）",
    "tensorflow": "TensorFlow",
    "libtorch": "PyTorch",
    "winhttp": "联网（激活或在线校验，留意授权逻辑）",
    "curl": "联网请求",
    "crypt": "加解密（常见于授权校验）",
}


def resolve_target(path):
    """把 .vst3 包目录或任意路径归一到实际 PE 文件。"""
    if os.path.isdir(path):
        for arch in ("x86_64-win", "x86-win", "arm64-win"):
            d = os.path.join(path, "Contents", arch)
            if os.path.isdir(d):
                for f in os.listdir(d):
                    if f.lower().endswith((".vst3", ".dll")):
                        return os.path.join(d, f)
        for root, _, files in os.walk(path):
            for f in files:
                if f.lower().endswith((".vst3", ".dll")):
                    return os.path.join(root, f)
        raise SystemExit(f"目录里找不到 PE 模块: {path}")
    return path


def section_entropy(data):
    if not data:
        return 0.0
    counts = {}
    for b in data:
        counts[b] = counts.get(b, 0) + 1
    n = len(data)
    return -sum((c / n) * math.log2(c / n) for c in counts.values())


def probe(path):
    pe_path = resolve_target(path)
    pe = pefile.PE(pe_path, fast_load=True)
    pe.parse_data_directories(directories=[
        pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_IMPORT'],
        pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_EXPORT'],
        pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_RESOURCE'],
    ])

    is64 = pe.FILE_HEADER.Machine == 0x8664
    machine = {0x8664: "x86-64", 0x14c: "x86 (32-bit)", 0xaa64: "ARM64"}.get(
        pe.FILE_HEADER.Machine, hex(pe.FILE_HEADER.Machine))

    sections = []
    for s in pe.sections:
        name = s.Name.decode(errors="ignore").strip("\x00")
        sections.append({
            "name": name,
            "vsize": s.Misc_VirtualSize,
            "raw": s.SizeOfRawData,
            "entropy": round((s.get_entropy() if hasattr(s, "get_entropy") else section_entropy(s.get_data())), 2),
        })

    packer_hits = []
    for label, names in PACKER_SIGNS.items():
        for sec in sections:
            if sec["name"].lower() in [n.lower() for n in names]:
                packer_hits.append(label)
                break
    if not packer_hits:
        high = [s for s in sections if s["entropy"] > 7.2 and s["raw"] > 65536]
        if high:
            packer_hits.append(f"疑似加壳/加密段: {[s['name'] for s in high]} (熵 > 7.2)")

    exports = []
    if hasattr(pe, "DIRECTORY_ENTRY_EXPORT") and pe.DIRECTORY_ENTRY_EXPORT:
        exports = [e.name.decode(errors="ignore") if e.name else f"ord{e.ordinal}"
                   for e in pe.DIRECTORY_ENTRY_EXPORT.symbols]

    dlls, notable = [], []
    if hasattr(pe, "DIRECTORY_ENTRY_IMPORT"):
        dlls = [e.dll.decode(errors="ignore") for e in pe.DIRECTORY_ENTRY_IMPORT]
    joined = " ".join(dlls).lower() + " " + " ".join(exports).lower()
    for key, desc in NOTABLE_IMPORTS.items():
        if key in joined:
            notable.append(f"{key}: {desc}")

    fmt = "VST3"
    if any(e in ("VSTPluginMain", "VstPluginMain", "main") for e in exports):
        fmt = "VST2"
    if "GetPluginFactory" in exports:
        fmt = "VST3"
    if "MAudioPlugins" in " ".join(exports) or "MPlugInMain" in " ".join(exports):
        fmt = "AAX/其它"

    signed = bool(pe.OPTIONAL_HEADER.DATA_DIRECTORY[4].Size)

    return {
        "file": pe_path,
        "format": fmt,
        "machine": machine,
        "sections": sections,
        "packer": packer_hits,
        "exports": exports[:40],
        "imports": dlls[:60],
        "notable": notable,
        "authenticode": signed,
        "size_mb": round(os.path.getsize(pe_path) / 1048576, 2),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plugin")
    ap.add_argument("--json", help="结果写入该文件")
    a = ap.parse_args()

    info = probe(a.plugin)
    print(json.dumps(info, ensure_ascii=False, indent=2))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(info, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    sys.exit(main())
