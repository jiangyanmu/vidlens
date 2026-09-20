"""階段 A-5：ffmpeg silencedetect -> silence.json"""
from __future__ import annotations

import re
from pathlib import Path

from .common import load_config, read_json, run, write_json

_START = re.compile(r"silence_start:\s*(-?[\d.]+)")
_END = re.compile(r"silence_end:\s*(-?[\d.]+)")


def detect_silence(ws: Path, duration: float, has_audio: bool, force: bool = False) -> list[dict]:
    out = ws / "silence.json"
    if out.exists() and not force:
        return read_json(out)

    if not has_audio:
        spans = [{"start": 0.0, "end": round(duration, 2), "duration": round(duration, 2)}]
        write_json(out, spans)
        return spans

    cfg = load_config()["silence"]
    log = run([
        "ffmpeg", "-v", "info", "-i", str(ws / "proxy.mp4"),
        "-af", f"silencedetect=noise={cfg['noise_db']}dB:d={cfg['min_duration']}",
        "-f", "null", "-",
    ], capture_stderr=True)

    starts = [float(m) for m in _START.findall(log)]
    ends = [float(m) for m in _END.findall(log)]
    # silence_start 沒配對到 end 代表靜音延續到片尾
    if len(starts) > len(ends):
        ends.append(duration)

    spans = [
        {"start": round(max(0.0, s), 2), "end": round(e, 2), "duration": round(e - s, 2)}
        for s, e in zip(starts, ends)
        if e > s
    ]
    write_json(out, spans)
    return spans


def overlap(spans: list[dict], start: float, end: float) -> float:
    """[start, end) 與靜音段的重疊總秒數。"""
    return round(
        sum(max(0.0, min(end, s["end"]) - max(start, s["start"])) for s in spans), 1
    )
