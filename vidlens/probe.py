"""階段 A-1：ffprobe 取得影片基本資訊 -> meta.json"""
from __future__ import annotations

import json
from pathlib import Path

from .common import run, workspace_for, write_json


def _fps(rate: str) -> float:
    num, _, den = rate.partition("/")
    den = den or "1"
    return round(float(num) / float(den), 3) if float(den) else 0.0


def probe(video: Path, ws: Path, force: bool = False) -> dict:
    out = ws / "meta.json"
    if out.exists() and not force:
        return json.loads(out.read_text(encoding="utf-8"))

    raw = json.loads(run([
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(video),
    ]))

    v = next((s for s in raw["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in raw["streams"] if s["codec_type"] == "audio"), None)
    if v is None:
        raise RuntimeError(f"{video} 沒有視訊軌")

    meta = {
        "source": str(video),
        "duration": float(raw["format"]["duration"]),
        "size_bytes": int(raw["format"]["size"]),
        "width": v["width"],
        "height": v["height"],
        "fps": _fps(v.get("avg_frame_rate") or v.get("r_frame_rate", "0/1")),
        "video_codec": v["codec_name"],
        "has_audio": a is not None,
        "audio_codec": a["codec_name"] if a else None,
        "audio_channels": a.get("channels") if a else None,
    }
    write_json(out, meta)
    return meta


def duration_of(video: Path) -> float:
    """只要長度時用這個：有 meta.json 就讀快取，否則問 ffprobe。"""
    meta = workspace_for(video) / "meta.json"
    if meta.exists():
        return float(json.loads(meta.read_text(encoding="utf-8"))["duration"])
    return float(run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "csv=p=0", str(video),
    ]).strip())


def dimensions_of(video: Path) -> tuple[int, int, float]:
    """(寬, 高, fps)，多來源合併時用來決定共同輸出規格。"""
    meta = workspace_for(video) / "meta.json"
    if meta.exists():
        m = json.loads(meta.read_text(encoding="utf-8"))
        return m["width"], m["height"], m["fps"]
    w, h, rate = run([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,avg_frame_rate",
        "-of", "csv=p=0:s=x", str(video),
    ]).strip().split("x")
    return int(w), int(h), _fps(rate)


def has_audio(video: Path) -> bool:
    meta = workspace_for(video) / "meta.json"
    if meta.exists():
        return bool(json.loads(meta.read_text(encoding="utf-8"))["has_audio"])
    return bool(run([
        "ffprobe", "-v", "error", "-select_streams", "a:0",
        "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(video),
    ]).strip())
