"""階段 A-4：PySceneDetect 偵測換鏡頭 -> scenes.json，並抽出每個場景的代表畫面。"""
from __future__ import annotations

from pathlib import Path

from .common import load_config, read_json, run, write_json


def detect_scenes(ws: Path, duration: float, force: bool = False) -> list[dict]:
    out = ws / "scenes.json"
    frames_dir = ws / "frames"

    if out.exists() and not force:
        scenes = read_json(out)
    else:
        from scenedetect import ContentDetector, detect

        cfg = load_config()["scenes"]
        found = detect(
            str(ws / "proxy.mp4"),
            ContentDetector(threshold=cfg["threshold"], min_scene_len=cfg["min_scene_len"]),
        )
        # 沒偵測到切點（單鏡頭影片）就當成一整段
        pairs = [(s.get_seconds(), e.get_seconds()) for s, e in found] or [(0.0, duration)]
        scenes = [
            {
                "id": i,
                "start": round(s, 2),
                "end": round(e, 2),
                "duration": round(e - s, 2),
                "cut": cut,
            }
            for i, (s, e, cut) in enumerate(_split_long(pairs, cfg.get("max_scene_len")), 1)
        ]
        write_json(out, scenes)

    _extract_frames(ws, scenes, frames_dir, force)
    return scenes


def _split_long(pairs: list[tuple[float, float]], max_len: float | None):
    """把過長的場景等分切開。

    連續運鏡的影片（房屋巡禮、開箱）常常整支只有一個場景，
    只取一格代表畫面等於什麼都看不到。切開後 cut=False 表示
    那個邊界不是真的鏡頭切換，剪在那裡會是跳接。
    """
    for start, end in pairs:
        n = 1 if not max_len else max(1, -(-(end - start) // max_len))
        step = (end - start) / n
        for k in range(int(n)):
            yield start + k * step, start + (k + 1) * step, k == 0


def _extract_frames(ws: Path, scenes: list[dict], frames_dir: Path, force: bool) -> None:
    """每個場景取中間一格，縮到設定寬度。"""
    frames_dir.mkdir(exist_ok=True)
    width = load_config()["sheets"]["thumb_width"]
    for sc in scenes:
        img = frames_dir / f"scene_{sc['id']:04d}.jpg"
        if img.exists() and not force:
            continue
        mid = (sc["start"] + sc["end"]) / 2
        run([
            "ffmpeg", "-y", "-v", "error",
            "-ss", f"{mid:.3f}", "-i", str(ws / "proxy.mp4"),
            "-frames:v", "1", "-vf", f"scale={width}:-2",
            "-q:v", "3", str(img),
        ])
