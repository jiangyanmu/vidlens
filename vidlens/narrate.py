"""用 TTS 把字卡念成旁白。

字卡是寫給眼睛看的（「主臥　1房1廳1衛」），直接丟給 TTS 會念得很怪，
所以先從 captions.ass 產生一份可編輯的 narration.txt，改順了再合成。
"""
from __future__ import annotations

import asyncio
import re
from pathlib import Path

from .common import load_config, run, tc

_DIALOGUE = re.compile(r"^Dialogue:\s*[^,]*,([^,]+),[^,]*,[^,]*,[^,]*,[^,]*,[^,]*,[^,]*,[^,]*,(.*)$")
_TAGS = re.compile(r"\{[^}]*\}")
_CUE = re.compile(r"^(?:(\d+):)?(\d+):(\d+(?:\.\d+)?)\s+(.+)$")


def _ass_seconds(stamp: str) -> float:
    h, m, s = stamp.strip().split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def _speakable(text: str) -> str:
    """去掉 ASS 標籤，換行與全形空格變成逗號停頓。"""
    text = _TAGS.sub("", text)
    text = text.replace(r"\N", "，").replace(r"\n", "，")
    text = re.sub(r"[　\s]+", "，", text.strip())
    return re.sub(r"，+", "，", text).strip("，")


def draft_from_ass(ass_path: Path) -> list[tuple[float, str]]:
    cues = []
    for line in ass_path.read_text(encoding="utf-8").splitlines():
        if m := _DIALOGUE.match(line):
            if text := _speakable(m.group(2)):
                cues.append((_ass_seconds(m.group(1)), text))
    return sorted(cues)


def write_script(path: Path, cues: list[tuple[float, str]]) -> Path:
    path.write_text(
        "# 每行格式：mm:ss.s<空白>要念的文字\n"
        "# 開頭 # 與空行會略過。時間是這句「開始念」的時間點。\n"
        "# 這份是從 captions.ass 自動產生的草稿，改成順口的說法再執行 narrate。\n\n"
        + "\n".join(f"{tc(t)}  {text}" for t, text in cues)
        + "\n",
        encoding="utf-8",
    )
    return path


def load_script(path: Path) -> list[tuple[float, str]]:
    cues = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = _CUE.match(line)
        if not m:
            raise ValueError(f"{path.name} 第 {n} 行格式不對：{line}")
        h, mm, ss, text = m.groups()
        cues.append(((int(h or 0) * 3600) + int(mm) * 60 + float(ss), text.strip()))
    return sorted(cues)


async def _synth_all(cues, voice: str, rate: str, out_dir: Path) -> list[Path]:
    import edge_tts

    async def one(i: int, text: str) -> Path:
        p = out_dir / f"line_{i:03d}.mp3"
        await edge_tts.Communicate(text, voice, rate=rate).save(str(p))
        return p

    return await asyncio.gather(*(one(i, t) for i, (_, t) in enumerate(cues, 1)))


def _duration(p: Path) -> float:
    return float(run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "csv=p=0", str(p),
    ]).strip())


# 挑過的候選：台灣腔優先，另放兩個中國腔供對照
DEMO_VOICES = [
    "zh-TW-HsiaoChenNeural",
    "zh-TW-HsiaoYuNeural",
    "zh-TW-YunJheNeural",
    "zh-CN-XiaoxiaoNeural",
    "zh-CN-YunyangNeural",
]
DEMO_TEXT = "近三重國小捷運站，步行只要九分鐘。權狀十點一五坪，主建八點一六坪。"


def demo(out: Path, text: str, voices: list[str], rate: str = "+0%") -> list[tuple[str, float, float]]:
    """把每個候選聲線串成一個試聽檔，回傳 [(voice, 起點, 長度)]。"""
    tmp = out.parent / "_voice_demo"
    tmp.mkdir(parents=True, exist_ok=True)
    cues = [(0.0, f"{i}號。{text}") for i, _ in enumerate(voices, 1)]

    files = asyncio.run(_synth_all_voices(cues, voices, rate, tmp))
    durations = [_duration(f) for f in files]

    cmd = ["ffmpeg", "-y", "-v", "error"]
    for f in files:
        cmd += ["-i", str(f)]
    # 每段補 0.8 秒靜音當間隔，接起來才聽得出來換人
    chains = [f"[{i}:a]aresample=44100,apad=pad_dur=0.8[p{i}]" for i in range(len(files))]
    chains.append("".join(f"[p{i}]" for i in range(len(files)))
                  + f"concat=n={len(files)}:v=0:a=1[out]")
    cmd += ["-filter_complex", ";".join(chains), "-map", "[out]",
            "-c:a", "libmp3lame", "-b:a", "192k", str(out)]
    run(cmd)

    marks, t = [], 0.0
    for v, d in zip(voices, durations):
        marks.append((v, round(t, 1), round(d, 1)))
        t += d + 0.8
    return marks


async def _synth_all_voices(cues, voices: list[str], rate: str, out_dir: Path) -> list[Path]:
    import edge_tts

    async def one(i: int, text: str, voice: str) -> Path:
        p = out_dir / f"demo_{i:02d}.mp3"
        await edge_tts.Communicate(text, voice, rate=rate).save(str(p))
        return p

    return await asyncio.gather(
        *(one(i, t, v) for i, ((_, t), v) in enumerate(zip(cues, voices), 1))
    )


def build(ws: Path, total: float, voice: str | None = None, rate: str | None = None,
          force: bool = False) -> tuple[Path, list[str]]:
    """合成旁白音軌，回傳 (音檔路徑, 時間超出下一句的警告清單)。"""
    cfg = load_config().get("narrate", {})
    voice = voice or cfg.get("voice", "zh-TW-HsiaoChenNeural")
    rate = rate or cfg.get("rate", "+0%")

    script = ws / "narration.txt"
    if not script.exists():
        ass = ws / "captions.ass"
        if not ass.exists():
            raise FileNotFoundError(f"找不到 {script}，也沒有 captions.ass 可以產生草稿")
        write_script(script, draft_from_ass(ass))

    cues = load_script(script)
    if not cues:
        raise ValueError(f"{script} 沒有任何台詞")

    lines_dir = ws / "voice"
    lines_dir.mkdir(exist_ok=True)
    out = ws / "narration.mp3"
    if out.exists() and not force:
        return out, []

    files = asyncio.run(_synth_all(cues, voice, rate, lines_dir))
    durations = [_duration(f) for f in files]

    warnings = []
    for i, ((start, text), dur) in enumerate(zip(cues, durations)):
        end = start + dur
        limit = cues[i + 1][0] if i + 1 < len(cues) else total
        if end > limit + 0.05:
            warnings.append(
                f"{tc(start)}「{text[:16]}…」念到 {tc(end)}，"
                f"蓋掉下一句（{tc(limit)}）{end - limit:.1f}s"
            )

    # 每句依起點延遲後疊在一起；normalize=0 才不會被 amix 平均掉音量
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for f in files:
        cmd += ["-i", str(f)]
    chains = [
        f"[{i}:a]adelay={int(start * 1000)}:all=1[d{i}]"
        for i, (start, _) in enumerate(cues)
    ]
    mix = "".join(f"[d{i}]" for i in range(len(cues)))
    chains.append(f"{mix}amix=inputs={len(cues)}:normalize=0,apad[out]")
    cmd += [
        "-filter_complex", ";".join(chains),
        "-map", "[out]", "-t", f"{total:.3f}",
        "-c:a", "libmp3lame", "-b:a", "192k", str(out),
    ]
    run(cmd)
    return out, warnings
