"""階段 A-7：彙整成 video_index.md —— Claude 唯一需要讀的檔案。"""
from __future__ import annotations

from pathlib import Path

from .common import tc
from .silence import overlap
from .transcribe import text_between

_EXCERPT = 40  # 場景表格內逐字稿摘錄上限字數


def build_index(
    ws: Path,
    name: str,
    meta: dict,
    transcript: dict,
    scenes: list[dict],
    silence: list[dict],
    sheets: list[dict],
) -> Path:
    segs = transcript["segments"]
    total_silence = sum(s["duration"] for s in silence)

    L = [
        f"# {name}",
        "",
        f"- 長度：{tc(meta['duration'], ms=False)} ｜ 解析度：{meta['width']}x{meta['height']} ｜ fps：{meta['fps']}",
        f"- 場景數：{len(scenes)} ｜ 靜音段總長：{tc(total_silence, ms=False)} ｜ 逐字稿語言：{transcript.get('language', '?')}",
    ]
    if sheets:
        listing = "、".join(
            f"{s['file']}（場景 {s['first_scene']}–{s['last_scene']}）" for s in sheets
        )
        L.append(f"- 縮圖牆：{listing}")
    L += ["", "## 場景與逐字稿", "", "| # | 起 | 迄 | 逐字稿摘錄 | 備註 |", "|---|---|---|---|---|"]

    for sc in scenes:
        text = text_between(segs, sc["start"], sc["end"]).replace("|", "｜")
        excerpt = (text[:_EXCERPT] + "…") if len(text) > _EXCERPT else (text or "（無語音）")
        sil = overlap(silence, sc["start"], sc["end"])
        notes = [] if sc.get("cut", True) else ["同鏡頭續"]
        if sil >= 1.0:
            notes.append(f"靜音 {sil}s")
        note = "、".join(notes)
        L.append(f"| {sc['id']} | {tc(sc['start'])} | {tc(sc['end'])} | {excerpt} | {note} |")

    L += ["", "## 完整逐字稿", ""]
    L += [f"[{tc(s['start'])} → {tc(s['end'])}] {s['text']}" for s in segs] or ["（無語音內容）"]
    L.append("")

    out = ws / "video_index.md"
    out.write_text("\n".join(L), encoding="utf-8")
    return out
