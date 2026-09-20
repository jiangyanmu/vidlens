"""M5：自動產生 EDL —— 去靜音／口頭禪，以及精華候選。

兩者都只是「先幫你挑一輪」，產出的仍是普通 EDL，交給人或 Claude 再改。
"""
from __future__ import annotations

import re

from .common import load_config, tc

Span = tuple[float, float]


def _merge(spans: list[Span], gap: float = 0.0) -> list[Span]:
    """排序後合併重疊或間隔小於 gap 的區間。"""
    out: list[Span] = []
    for s, e in sorted(spans):
        if out and s - out[-1][1] <= gap:
            out[-1] = (out[-1][0], max(out[-1][1], e))
        else:
            out.append((s, e))
    return out


def _subtract(keep: list[Span], cut: list[Span]) -> list[Span]:
    """從 keep 區間扣掉 cut 區間。"""
    out = list(keep)
    for cs, ce in _merge(cut):
        nxt: list[Span] = []
        for s, e in out:
            if ce <= s or cs >= e:      # 沒交集
                nxt.append((s, e))
                continue
            if s < cs:
                nxt.append((s, cs))
            if ce < e:
                nxt.append((ce, e))
        out = nxt
    return out


def _filler_spans(segments: list[dict], fillers: list[str]) -> list[Span]:
    """找出口頭禪的時間區間；沒有逐字時間碼時只能整句比對。"""
    pattern = re.compile("|".join(re.escape(f) for f in fillers), re.I) if fillers else None
    if not pattern:
        return []
    spans: list[Span] = []
    for seg in segments:
        if words := seg.get("words"):
            for w in words:
                stripped = w["word"].strip(" ,.，。、！？!?")
                if stripped and pattern.fullmatch(stripped):
                    spans.append((w["start"], w["end"]))
        elif pattern.fullmatch(seg["text"].strip(" ,.，。、！？!?")):
            spans.append((seg["start"], seg["end"]))  # 整句都是語助詞才敢剪
    return spans


def tighten(source: str, duration: float, transcript: dict, silence: list[dict]) -> dict:
    """產生「去掉靜音與口頭禪」的 EDL。"""
    cfg = load_config()["auto"]
    pad, min_clip, gap = cfg["keep_padding"], cfg["min_clip"], cfg["merge_gap"]

    cut = [(s["start"], s["end"]) for s in silence]
    cut += _filler_spans(transcript.get("segments", []), cfg.get("fillers") or [])
    # 剪點往內縮 padding，避免切掉字頭字尾
    cut = [(s + pad, e - pad) for s, e in _merge(cut) if e - s > pad * 2]

    keep = _merge(_subtract([(0.0, duration)], cut), gap)
    clips = [
        {"start": round(s, 2), "end": round(e, 2), "reason": "保留有語音的段落"}
        for s, e in keep
        if e - s >= min_clip
    ]

    removed = duration - sum(c["end"] - c["start"] for c in clips)
    return {
        "source": source,
        "goal": f"自動去除靜音與口頭禪（原長 {tc(duration)}，剪掉約 {tc(removed)}）",
        "target_duration": None,   # 剪完多長就多長，沒有目標
        "clips": clips,
    }


def _score(scene: dict, transcript: dict, silence: list[dict], has_text: bool) -> float:
    """資訊密度：每秒講幾個字，扣掉靜音佔比。

    整支影片都沒有逐字稿時（純音樂、無對白）改用「非靜音比例」排序，
    否則每個場景都會是 0 分、挑不出任何候選。
    """
    from .silence import overlap
    from .transcribe import text_between

    dur = scene["end"] - scene["start"]
    if dur <= 0:
        return 0.0
    voiced = 1 - overlap(silence, scene["start"], scene["end"]) / dur
    if not has_text:
        return voiced
    chars = len(text_between(transcript.get("segments", []), scene["start"], scene["end"]))
    return (chars / dur) * voiced


def highlights(
    source: str, target: float, scenes: list[dict], transcript: dict, silence: list[dict]
) -> dict:
    """依資訊密度挑出接近 target 秒數的精華候選。"""
    cfg = load_config()["auto"]
    lo, hi = cfg["min_highlight"], cfg["max_highlight"]

    segments = transcript.get("segments", [])
    has_text = any(s.get("text") for s in segments)
    ranked = sorted(
        (
            (_score(sc, transcript, silence, has_text), sc)
            for sc in scenes
            if sc["end"] - sc["start"] >= lo
        ),
        key=lambda t: -t[0],
    )

    picked, total = [], 0.0
    for score, sc in ranked:
        if score <= 0 or total >= target:
            break
        end = min(sc["end"], sc["start"] + hi)
        end = min(end, sc["start"] + (target - total))   # 最後一段截到剛好滿足目標
        if end - sc["start"] < lo:
            continue
        picked.append((sc, round(end, 2), round(score, 2)))
        total += end - sc["start"]

    picked.sort(key=lambda t: t[0]["start"])             # 輸出仍照原片順序
    clips = [
        {
            "start": sc["start"],
            "end": end,
            "reason": f"場景 {sc['id']}，{'語速密度' if has_text else '非靜音比例'} {score}",
        }
        for sc, end, score in picked
    ]
    return {
        "source": source,
        "goal": f"自動挑選 {target:.0f} 秒精華候選",
        "target_duration": target,
        "clips": clips,
    }
