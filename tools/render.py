"""找執行檔、逐鏡渲染、編碼、合併。成品通過檢驗才取代舊檔。"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from . import BUILD, ENGINE, ROOT
from .quality import inspect

NAMES = {"GODOT_BIN": ("godot", "godot4"), "FFMPEG_BIN": ("ffmpeg",), "FFPROBE_BIN": ("ffprobe",)}


def find(var: str) -> str | None:
    """環境變數 → PATH → 專案內 .tools/（只有 Godot）。環境變數指錯就視為找不到。"""
    if os.environ.get(var):
        return shutil.which(os.environ[var])
    for name in NAMES[var]:
        if hit := shutil.which(name):
            return hit
    if var == "GODOT_BIN":
        # Windows 用 console 版，否則收不到 stdout 與錯誤訊息
        hits = sorted((ROOT / ".tools" / "godot").glob("*console.exe"))
        return str(hits[-1]) if hits else None
    return None


def need(var: str) -> str:
    if not (exe := find(var)):
        raise RuntimeError(f"找不到 {var}，請執行 python -m tools.cli doctor")
    return exe


def run(cmd: list, log: Path) -> str:
    """跑外部程式並保留完整輸出。"""
    p = subprocess.run([str(c) for c in cmd], cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    log.write_text(f"{cmd}\n返回碼 {p.returncode}\n{p.stdout}", encoding="utf-8")
    if p.returncode:
        raise RuntimeError(f"{Path(str(cmd[0])).name} 失敗（{p.returncode}），紀錄：{log}\n{p.stdout[-1500:]}")
    return p.stdout


def render(spec: dict, spec_path: Path, out: Path, frame_numbers: bool = False) -> dict:
    godot, ffmpeg = need("GODOT_BIN"), need("FFMPEG_BIN")
    need("FFPROBE_BIN")
    work = BUILD / spec["id"]
    work.mkdir(parents=True, exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    report = {"spec": spec["id"], "shots": []}
    t0 = time.perf_counter()

    for shot in spec["shots"]:
        avi, mp4 = work / f"{shot['id']}.avi", work / f"{shot['id']}.mp4"
        avi.unlink(missing_ok=True)
        t1 = time.perf_counter()
        log = run([godot, "--path", ENGINE, "--write-movie", avi, "--fixed-fps", spec["fps"],
                   "--resolution", f"{spec['width']}x{spec['height']}", "--quit-after", shot["frames"],
                   "--", "--spec", spec_path.resolve(), "--shot", shot["id"],
                   *(["--frame-numbers"] if frame_numbers else [])], work / f"{shot['id']}_godot.log")
        # GDScript 執行期錯誤不會讓 Godot 回傳非零，得看輸出
        if "ERROR:" in log or not avi.exists():
            raise RuntimeError(f"鏡頭 {shot['id']} 渲染有錯，紀錄：{work / (shot['id'] + '_godot.log')}")
        t2 = time.perf_counter()
        # Godot 的 AVI 是 MJPEG（full range、BT.601），轉成一般播放器預期的 BT.709 limited
        run([ffmpeg, "-y", "-i", avi, "-an",
             "-vf", "scale=in_range=full:in_color_matrix=bt601:out_range=limited:out_color_matrix=bt709,format=yuv420p",
             "-c:v", "libx264", "-crf", 18, "-color_range", "tv", "-colorspace", "bt709",
             "-color_primaries", "bt709", "-color_trc", "bt709", mp4], work / f"{shot['id']}_ffmpeg.log")
        t3 = time.perf_counter()
        if errs := inspect(mp4, spec, shot["frames"]):
            raise RuntimeError(f"鏡頭 {shot['id']} 檢驗失敗：" + "；".join(errs))
        report["shots"].append({"id": shot["id"], "frames": shot["frames"],
                                "render_s": round(t2 - t1, 2), "encode_s": round(t3 - t2, 2)})

    lst = work / "concat.txt"
    # 只寫檔名：ID 限定小寫英數，避開 concat 清單的路徑跳脫問題
    lst.write_text("".join(f"file '{s['id']}.mp4'\n" for s in spec["shots"]), encoding="utf-8")
    tmp = out.with_name(f".{out.stem}.tmp.mp4")
    try:
        run([ffmpeg, "-y", "-f", "concat", "-i", lst, "-c", "copy", "-movflags", "+faststart", tmp],
            work / "concat.log")
        if errs := inspect(tmp, spec):
            raise RuntimeError("成片檢驗失敗：" + "；".join(errs))
        os.replace(tmp, out)
    finally:
        tmp.unlink(missing_ok=True)
    report["total_s"] = round(time.perf_counter() - t0, 2)
    (work / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
