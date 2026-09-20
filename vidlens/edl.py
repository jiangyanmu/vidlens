"""EDL（剪輯清單）格式定義與驗證。"""
from __future__ import annotations

import re
from pathlib import Path

from .common import ROOT, load_config, read_json, write_json

TOLERANCE = 0.05  # 總長允許 ±5%
_GOAL_SECONDS = re.compile(r"(\d+(?:\.\d+)?)\s*(秒|s\b|sec)", re.I)
_GOAL_MINUTES = re.compile(r"(\d+(?:\.\d+)?)\s*(分鐘|分|min)", re.I)
_XFADE = re.compile(r"crossfade[_-]?([\d.]+)s?", re.I)


def resolve(path_str: str) -> Path:
    """EDL 內的相對路徑一律相對專案根目錄。"""
    p = Path(path_str)
    return p if p.is_absolute() else ROOT / p


def clip_source(edl: dict, clip: dict) -> str:
    """片段自己的 source 優先，否則用 EDL 頂層的 source。"""
    return clip.get("source") or edl.get("source") or ""


def sources(edl: dict) -> list[str]:
    """依出現順序列出用到的來源影片（去重）。"""
    out: list[str] = []
    for c in edl.get("clips") or []:
        s = clip_source(edl, c)
        if s and s not in out:
            out.append(s)
    return out


def transition_seconds(edl: dict) -> float:
    """'crossfade_0.3s' -> 0.3；沒寫就用 config 預設。"""
    t = edl.get("transitions")
    if isinstance(t, (int, float)):
        return float(t)
    if isinstance(t, str) and (m := _XFADE.search(t)):
        return float(m.group(1))
    return float(load_config()["render"].get("transition") or 0.0)


def track_settings(edl: dict, key: str) -> dict | None:
    """額外音軌設定（music 背景音樂 / voice 旁白）。

    music 會循環鋪滿成品、音量偏低；voice 只播一次、音量為主。
    寫成字串等同只給 file。
    """
    src = edl.get("output") or {}
    t = src.get(key) if key in src else edl.get(key)   # 兩個位置都接受
    if not t:
        return None
    if isinstance(t, str):
        t = {"file": t}
    if not t.get("file"):
        return None
    defaults = load_config().get(key, {}) if key == "music" else {"volume": 1.0}
    return {**defaults, "loop": key == "music", **t}


def music_settings(edl: dict) -> dict | None:
    return track_settings(edl, "music")


def target_duration(edl: dict) -> float | None:
    """明確的 target_duration 優先；否則從 goal 的「60 秒」「2 分鐘」推。

    target_duration 明寫成 null 代表「沒有目標長度」，不要再去猜 goal。
    """
    if "target_duration" in edl:
        t = edl["target_duration"]
        return float(t) if t else None
    goal = edl.get("goal") or ""
    if m := _GOAL_SECONDS.search(goal):
        return float(m.group(1))
    if m := _GOAL_MINUTES.search(goal):
        return float(m.group(1)) * 60
    return None


def total_duration(edl: dict) -> float:
    """實際輸出長度：片段總和扣掉交叉淡入重疊的部分。"""
    clips = edl.get("clips") or []
    total = sum(c["end"] - c["start"] for c in clips if "start" in c and "end" in c)
    return round(total - transition_seconds(edl) * max(0, len(clips) - 1), 2)


def validate(edl: dict, durations: dict[str, float] | None = None) -> list[str]:
    """回傳錯誤訊息清單；空清單 = 通過。durations 是 {source 字串: 秒數}。"""
    errors: list[str] = []      # 檔案、設定層面的問題
    timing: list[str] = []      # 片段時間碼的問題

    clips = edl.get("clips") or []
    if not clips:
        timing.append("clips 是空的")
    if not edl.get("source") and not all(c.get("source") for c in clips):
        errors.append("缺少 source 欄位（頂層或每個片段至少要有一個）")

    for i, c in enumerate(clips, 1):
        if "start" not in c or "end" not in c:
            timing.append(f"clip {i}：缺少 start 或 end")
            continue
        if c["start"] >= c["end"]:
            timing.append(f"clip {i}：start({c['start']}) 必須小於 end({c['end']})")
        if c["start"] < 0:
            timing.append(f"clip {i}：start 不可為負數")
        src = clip_source(edl, c)
        if durations is not None and src in durations and c["end"] > durations[src] + 0.1:
            timing.append(
                f"clip {i}：end({c['end']}) 超過 {src} 的長度({durations[src]:.2f})"
            )

    for src in sources(edl):
        if not resolve(src).exists():
            errors.append(f"找不到來源影片：{src}")
        # 同一支影片內才需要檢查重疊；不同影片的時間碼互不相干
        same = sorted(
            (c for c in clips if clip_source(edl, c) == src and "start" in c and "end" in c),
            key=lambda c: c["start"],
        )
        for a, b in zip(same, same[1:]):
            if b["start"] < a["end"]:
                timing.append(
                    f"{src} 片段重疊：[{a['start']}, {a['end']}) 與 [{b['start']}, {b['end']})"
                )

    for key, label in (("music", "背景音樂"), ("voice", "旁白")):
        t = track_settings(edl, key)
        if t and not resolve(t["file"]).exists():
            errors.append(f"找不到{label}：{t['file']}")

    subs = (edl.get("output") or {}).get("subtitles")
    if isinstance(subs, str) and not resolve(subs).exists():
        errors.append(f"找不到字幕檔：{subs}")

    # 片段時間碼本身有錯的話，總長對不上是必然的，不用再報一次
    if (target := target_duration(edl)) and not timing:
        total = total_duration(edl)
        if abs(total - target) > target * TOLERANCE:
            timing.append(
                f"總長 {total}s 不符需求 {target}s（允許 ±{int(TOLERANCE * 100)}%）"
            )

    return timing + errors


def next_version(ws: Path) -> int:
    existing = [
        int(m.group(1))
        for p in (ws / "edl").glob("v*.json")
        if (m := re.fullmatch(r"v(\d+)", p.stem))
    ]
    return max(existing, default=0) + 1


def save(ws: Path, edl: dict) -> Path:
    """存成新版本，不覆蓋舊版。"""
    edl_dir = ws / "edl"
    edl_dir.mkdir(exist_ok=True)
    edl["version"] = next_version(ws)
    out = edl_dir / f"v{edl['version']}.json"
    write_json(out, edl)
    return out


def load(path: Path) -> dict:
    return read_json(path)
