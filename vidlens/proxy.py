"""階段 A-2：轉出低解析度代理檔，後續分析都用它。"""
from __future__ import annotations

from pathlib import Path

from .common import load_config, run


def make_proxy(video: Path, ws: Path, force: bool = False) -> Path:
    out = ws / "proxy.mp4"
    if out.exists() and not force:
        return out

    cfg = load_config()["proxy"]
    run([
        "ffmpeg", "-y", "-v", "error", "-i", str(video),
        "-vf", f"scale=-2:{cfg['height']}",
        "-c:v", "libx264", "-crf", str(cfg["crf"]), "-preset", cfg["preset"],
        "-c:a", "aac", "-b:a", "96k",
        "-movflags", "+faststart",
        str(out),
    ])
    return out
