"""階段 A-3：faster-whisper 逐字稿 -> transcript.json / transcript.srt"""
from __future__ import annotations

from pathlib import Path

from .common import load_config, read_json, srt_time, write_json


def _device(want: str) -> tuple[str, str]:
    cfg = load_config()["whisper"]
    if want != "auto":
        return want, cfg["compute_type"]
    try:  # ponytail: torch 只用來問有沒有 GPU，沒裝就當 CPU
        import torch

        if torch.cuda.is_available():
            return "cuda", "float16"
    except ImportError:
        pass
    return "cpu", cfg["compute_type"]


def transcribe(ws: Path, force: bool = False) -> dict:
    out_json, out_srt = ws / "transcript.json", ws / "transcript.srt"
    if out_json.exists() and out_srt.exists() and not force:
        return read_json(out_json)

    from faster_whisper import WhisperModel

    cfg = load_config()["whisper"]
    device, compute = _device(cfg.get("device", "auto"))
    model = WhisperModel(cfg["model"], device=device, compute_type=compute)

    segments, info = model.transcribe(
        str(ws / "proxy.mp4"),
        language=cfg.get("language") or None,
        vad_filter=cfg.get("vad_filter", True),
        word_timestamps=cfg.get("word_timestamps", True),
    )

    segs = []
    for s in segments:
        if not s.text.strip():
            continue
        seg = {
            "id": len(segs) + 1,
            "start": round(s.start, 2),
            "end": round(s.end, 2),
            "text": s.text.strip(),
        }
        if s.words:  # 自動去口頭禪要逐字時間碼
            seg["words"] = [
                {"word": w.word, "start": round(w.start, 2), "end": round(w.end, 2)}
                for w in s.words
            ]
        segs.append(seg)
    data = {"language": info.language, "segments": segs}
    write_json(out_json, data)

    out_srt.write_text(
        "\n".join(
            f"{s['id']}\n{srt_time(s['start'])} --> {srt_time(s['end'])}\n{s['text']}\n"
            for s in segs
        ),
        encoding="utf-8",
    )
    return data


def text_between(segments: list[dict], start: float, end: float) -> str:
    """取與 [start, end) 有重疊的逐字稿，串成一行。"""
    return "".join(s["text"] for s in segments if s["end"] > start and s["start"] < end).strip()
