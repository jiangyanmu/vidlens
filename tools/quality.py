"""成片檢驗：規格、完整解碼、全黑、異常靜止，以及抽幀接觸表。"""
from __future__ import annotations

import json
import re
import subprocess
from fractions import Fraction
from pathlib import Path


def _run(var: str, *args) -> subprocess.CompletedProcess:
    from .render import need
    return subprocess.run([need(var), *map(str, args)], stdin=subprocess.DEVNULL, capture_output=True,
                          text=True, encoding="utf-8", errors="replace")


def inspect(video: Path, spec: dict, frames: int | None = None) -> list[str]:
    """回傳錯誤清單。frames 省略時用全片總幀數。"""
    frames = frames or sum(s["frames"] for s in spec["shots"])
    if not Path(video).is_file():
        return [f"找不到影片 {video}"]
    p = _run("FFPROBE_BIN", "-v", "error", "-count_frames", "-show_entries",
             "stream=codec_type,codec_name,pix_fmt,width,height,avg_frame_rate,nb_read_frames,duration", "-of", "json", video)
    streams = json.loads(p.stdout or "{}").get("streams", [])
    if p.returncode or p.stderr.strip() or not streams:
        return [f"無法讀取影片：{p.stderr.strip()[-500:]}"]
    errs = []
    if [s["codec_type"] for s in streams] != ["video"]:
        errs.append("必須只有一條視訊軌、沒有聲音")
    v = next((s for s in streams if s["codec_type"] == "video"), None)
    if v is None:
        return errs
    got = {"codec": v["codec_name"], "pix_fmt": v["pix_fmt"], "size": (v["width"], v["height"]),
           "fps": Fraction(v["avg_frame_rate"]), "frames": int(v["nb_read_frames"])}
    want = {"codec": "h264", "pix_fmt": "yuv420p", "size": (spec["width"], spec["height"]),
            "fps": Fraction(spec["fps"]), "frames": frames}
    errs += [f"{k} 應為 {want[k]}，實際 {got[k]}" for k in want if got[k] != want[k]]
    if abs(float(v["duration"]) - frames / spec["fps"]) > 1 / spec["fps"] + 1e-6:
        errs.append(f"時長 {v['duration']} 秒，應為 {frames / spec['fps']:.3f} 秒")

    # ponytail: 靜止只抓連續 1 秒完全沒變化；預定停格的鏡頭例外等 M3 有需要再加
    d = _run("FFMPEG_BIN", "-hide_banner", "-xerror", "-i", video,
             "-vf", "blackdetect=d=0.1,freezedetect=n=0.00001:d=1", "-f", "null", "-")
    if d.returncode:
        errs.append(f"解碼失敗：{d.stderr[-500:]}")
    for kind, pat in (("全黑", r"black_start:\s*([\d.]+)"), ("異常靜止", r"freeze_start:\s*([\d.]+)")):
        errs += [f"{kind}：第 {round(float(t) * spec['fps'])} 幀起" for t in re.findall(pat, d.stderr)]
    return errs


def sheet(video: Path, out: Path, picks: list[int]) -> None:
    """把指定幀由左到右、由上到下排成一張圖。"""
    cols = min(len(picks), 4)
    rows = -(-len(picks) // cols)
    out.parent.mkdir(parents=True, exist_ok=True)
    expr = "+".join(f"eq(n\\,{n})" for n in picks)
    p = _run("FFMPEG_BIN", "-v", "error", "-y", "-i", video, "-vf",
             f"select={expr},scale=640:-2,tile={cols}x{rows}", "-frames:v", 1, "-update", 1, out)
    if p.returncode:
        raise RuntimeError(f"接觸表失敗：{p.stderr[-500:]}")
