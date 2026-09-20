"""vidlens CLI"""
from __future__ import annotations

import sys
from pathlib import Path

import typer

# Windows 主控台預設 cp950，輸出繁中與 ✓/✗ 會直接炸掉
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from . import auto as auto_mod  # noqa: E402
from . import edl as edl_mod  # noqa: E402
from . import narrate as narrate_mod  # noqa: E402
from .common import ROOT, read_json, tc, workspace_for  # noqa: E402
from .index_builder import build_index  # noqa: E402
from .probe import duration_of, probe  # noqa: E402
from .proxy import make_proxy  # noqa: E402
from .render import render  # noqa: E402
from .scenes import detect_scenes  # noqa: E402
from .sheets import build_sheets  # noqa: E402
from .silence import detect_silence  # noqa: E402
from .transcribe import transcribe  # noqa: E402

app = typer.Typer(help="用 Claude Code 分析並剪輯影片", no_args_is_help=True)


def _echo(msg: str) -> None:
    typer.echo(msg)


def _resolve_video(video: Path) -> Path:
    video = video if video.is_absolute() else ROOT / video
    if not video.exists():
        raise typer.BadParameter(f"找不到影片：{video}")
    return video


def _analyzed(video: Path) -> tuple[Path, dict]:
    """取得已分析過的 workspace；沒分析過就擋下來。"""
    ws = workspace_for(video)
    if not (ws / "video_index.md").exists():
        raise typer.BadParameter(f"{video.name} 還沒分析過，請先執行：vidlens analyze {video}")
    return ws, read_json(ws / "meta.json")


def _resolve_edl(edl_file: Path) -> Path:
    path = edl_file if edl_file.is_absolute() else ROOT / edl_file
    if not path.exists():
        raise typer.BadParameter(f"找不到 EDL：{path}")
    return path


def _durations(edl: dict) -> dict[str, float]:
    """每個來源影片的長度，供驗證用。"""
    out = {}
    for s in edl_mod.sources(edl):
        p = edl_mod.resolve(s)
        if p.exists():
            out[s] = duration_of(p)
    return out


def _check(edl: dict) -> None:
    errors = edl_mod.validate(edl, _durations(edl))
    if errors:
        for e in errors:
            _echo(f"  ✗ {e}")
        raise typer.Exit(1)


@app.command()
def analyze(
    video: Path = typer.Argument(..., help="原始影片路徑"),
    force: bool = typer.Option(False, "--force", help="忽略既有結果，全部重跑"),
):
    """階段 A：分析影片並產生 video_index.md（已存在的結果會跳過）。"""
    video = _resolve_video(video)
    ws = workspace_for(video)

    _echo(f"[1/7] probe  {video.name}")
    meta = probe(video, ws, force)
    _echo(f"      長度 {tc(meta['duration'], ms=False)}｜{meta['width']}x{meta['height']}"
          f"｜{meta['fps']}fps｜音訊 {'有' if meta['has_audio'] else '無'}")

    _echo("[2/7] proxy")
    make_proxy(video, ws, force)

    _echo("[3/7] transcribe（第一次會下載 Whisper 模型，請耐心等）")
    transcript = transcribe(ws, force) if meta["has_audio"] else {"language": "n/a", "segments": []}

    _echo("[4/7] scenes")
    scenes = detect_scenes(ws, meta["duration"], force)
    _echo(f"      {len(scenes)} 個場景")

    _echo("[5/7] silence")
    silence = detect_silence(ws, meta["duration"], meta["has_audio"], force)

    _echo("[6/7] sheets")
    sheets = build_sheets(ws, scenes, force)
    _echo(f"      {len(sheets)} 張縮圖牆")

    _echo("[7/7] index")
    index = build_index(ws, video.stem, meta, transcript, scenes, silence, sheets)
    _echo(f"\n完成 → {index.relative_to(ROOT)}")


@app.command()
def validate(edl_file: Path = typer.Argument(..., help="EDL 路徑，如 workspace/demo/edl/v1.json")):
    """檢查 EDL 是否合法。"""
    data = edl_mod.load(_resolve_edl(edl_file))
    srcs = edl_mod.sources(data)
    total, target = edl_mod.total_duration(data), edl_mod.target_duration(data)
    _echo(f"{len(data.get('clips', []))} 段，{len(srcs)} 個來源，總長 {total}s"
          + (f"（目標 {target}s）" if target else ""))
    _check(data)
    _echo("  ✓ 通過")


@app.command("render")
def render_cmd(
    edl_file: Path = typer.Argument(..., help="EDL 路徑"),
    skip_validate: bool = typer.Option(False, "--skip-validate", help="略過驗證直接輸出"),
):
    """階段 C：依 EDL 輸出成品影片。"""
    path = _resolve_edl(edl_file)
    if not skip_validate:
        _check(edl_mod.load(path))
    _echo("輸出中…")
    out = render(path)
    _echo(f"完成 → {out.relative_to(ROOT)}（字幕：{out.with_suffix('.srt').name}）")


@app.command("preview")
def preview_cmd(edl_file: Path = typer.Argument(..., help="EDL 路徑")):
    """輸出低解析度預覽，快速確認剪點（不含背景音樂）。"""
    _echo("預覽輸出中…")
    out = render(_resolve_edl(edl_file), preview=True)
    _echo(f"完成 → {out.relative_to(ROOT)}")


@app.command()
def tighten(video: Path = typer.Argument(..., help="已分析過的影片")):
    """M5：自動產生去除靜音與口頭禪的 EDL。"""
    video = _resolve_video(video)
    ws, meta = _analyzed(video)
    edl = auto_mod.tighten(
        _rel(video),
        meta["duration"],
        read_json(ws / "transcript.json") if meta["has_audio"] else {"segments": []},
        read_json(ws / "silence.json"),
    )
    out = edl_mod.save(ws, edl)
    _echo(f"{edl['goal']}\n{len(edl['clips'])} 段 → {out.relative_to(ROOT)}")


@app.command()
def voices(
    engine: str = typer.Option("kokoro", "--engine", help="kokoro（本機）或 edge（雲端）"),
    text: str = typer.Option(None, "--text", help="試聽用的句子，預設是房屋物件範例"),
    rate: str = typer.Option("+0%", "--rate", help="語速，如 +15%"),
):
    """把候選 TTS 聲線串成一個試聽檔，聽完再決定用哪個。"""
    if engine not in narrate_mod.DEMO_VOICES:
        raise typer.BadParameter(f"engine 只能是 {'/'.join(narrate_mod.DEMO_VOICES)}")
    out = ROOT / "output" / f"voice_demo_{engine}.mp3"
    out.parent.mkdir(exist_ok=True)
    marks = narrate_mod.demo(out, text or narrate_mod.DEMO_TEXT,
                             narrate_mod.DEMO_VOICES[engine], engine, rate)
    for i, (voice, start, dur) in enumerate(marks, 1):
        _echo(f"  {i}號  {tc(start)}  {voice}（{dur}s）")
    _echo(f"完成 → {out.relative_to(ROOT)}")


@app.command()
def narrate(
    video: Path = typer.Argument(..., help="已分析過的影片"),
    voice: str = typer.Option(None, "--voice", help="TTS 語音，預設讀 config"),
    rate: str = typer.Option(None, "--rate", help="語速，如 +15%（念太慢蓋到下一句時調）"),
    engine: str = typer.Option(None, "--engine", help="kokoro（本機）或 edge（雲端）"),
    force: bool = typer.Option(False, "--force", help="重新合成"),
):
    """把字卡念成旁白音軌（edge-tts，需連網）。"""
    video = _resolve_video(video)
    ws, meta = _analyzed(video)
    script = ws / "narration.txt"
    existed = script.exists()

    out, warnings = narrate_mod.build(ws, meta["duration"], voice, rate, force, engine)
    if not existed:
        _echo(f"已從 captions.ass 產生草稿 → {script.relative_to(ROOT)}")
        _echo("改成順口的說法後再跑一次 narrate --force 效果會更好")
    for w in warnings:
        _echo(f"  ! {w}")
    if warnings:
        _echo("  → 調 --rate +15% 或把台詞縮短")
    _echo(f"完成 → {out.relative_to(ROOT)}")


@app.command()
def highlights(
    video: Path = typer.Argument(..., help="已分析過的影片"),
    duration: float = typer.Option(60.0, "--duration", "-d", help="目標長度（秒）"),
):
    """M5：自動挑出精華候選並產生 EDL。"""
    video = _resolve_video(video)
    ws, meta = _analyzed(video)
    edl = auto_mod.highlights(
        _rel(video),
        duration,
        read_json(ws / "scenes.json"),
        read_json(ws / "transcript.json") if meta["has_audio"] else {"segments": []},
        read_json(ws / "silence.json"),
    )
    if not edl["clips"]:
        _echo("挑不出候選：這支影片幾乎整段靜音，或場景都短於 config 的 min_highlight")
        raise typer.Exit(1)
    out = edl_mod.save(ws, edl)
    _echo(f"{len(edl['clips'])} 段，總長 {edl_mod.total_duration(edl)}s → {out.relative_to(ROOT)}")
    _echo("這只是候選，請讀 video_index.md 後再調整")


def _rel(p: Path) -> str:
    """寫進 EDL 的路徑盡量用相對專案根目錄的形式。"""
    try:
        return p.relative_to(ROOT).as_posix()
    except ValueError:
        return str(p)


if __name__ == "__main__":
    app()
