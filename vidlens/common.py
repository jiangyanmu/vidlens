"""共用小工具：設定檔、路徑、ffmpeg 呼叫、時間碼。"""
from __future__ import annotations

import json
import subprocess
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


@lru_cache(maxsize=1)
def load_config(path: str | None = None) -> dict:
    p = Path(path) if path else ROOT / "config.yaml"
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


def workspace_for(video: Path) -> Path:
    """workspace/<影片名>/，不存在就建立。"""
    ws = ROOT / "workspace" / video.stem
    ws.mkdir(parents=True, exist_ok=True)
    return ws


def run(cmd: list[str], capture_stderr: bool = False) -> str:
    """跑外部指令；失敗直接拋出，避免半成品被當成成功。"""
    proc = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"指令失敗：{' '.join(cmd[:3])}...\n{proc.stderr[-2000:]}")
    return proc.stderr if capture_stderr else proc.stdout


def write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def tc(seconds: float, ms: bool = True) -> str:
    """12.34 -> '00:12.3'（短）或 '00:00:12'（長片用 hh:mm:ss）。"""
    s = max(0.0, float(seconds))
    h, rem = divmod(int(s), 3600)
    m, sec = divmod(rem, 60)
    if h:
        return f"{h:02d}:{m:02d}:{sec:02d}"
    return f"{m:02d}:{sec:02d}.{int((s % 1) * 10)}" if ms else f"{m:02d}:{sec:02d}"


def srt_time(seconds: float) -> str:
    s = max(0.0, float(seconds))
    h, rem = divmod(int(s), 3600)
    m, sec = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{sec:02d},{int(round((s % 1) * 1000)):03d}"
