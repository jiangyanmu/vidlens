"""階段 C：依 EDL 從原始檔輸出成品（重新編碼，確保切點準確）。

支援多支來源影片合併與背景音樂；所有片段會先正規化成同一組寬高／fps，
否則 concat 與 xfade 會拒絕接不同規格的串流。
"""
from __future__ import annotations

from pathlib import Path

from .common import ROOT, load_config, read_json, run, srt_time, workspace_for
from .edl import clip_source, resolve, sources, track_settings, transition_seconds
from .probe import dimensions_of, has_audio

_SR, _LAYOUT = 44100, "stereo"
_AFMT = f"aformat=sample_rates={_SR}:channel_layouts={_LAYOUT}"


def _even(n: float) -> int:
    return max(2, int(round(n / 2)) * 2)


def _clip_offsets(durations: list[float], xfade: float) -> list[float]:
    """每個片段在輸出時間軸上的起點（交叉淡入會讓後面的片段往前疊）。"""
    offsets, acc = [0.0], 0.0
    for d in durations[:-1]:
        acc += d - xfade
        offsets.append(acc)
    return offsets


def _target_spec(edl: dict, srcs: list[str], preview: bool) -> tuple[int, int, float]:
    """輸出的寬、高、fps。沒指定就沿用第一支來源。"""
    cfg = load_config()
    out_cfg = {**{k: cfg["render"].get(k) for k in ("resolution", "fps")},
               **(edl.get("output") or {})}
    w, h, fps = dimensions_of(resolve(srcs[0]))
    if res := out_cfg.get("resolution"):
        ws_, _, hs = res.partition("x")
        w, h = int(ws_), int(hs)
    if out_fps := out_cfg.get("fps"):
        fps = float(out_fps)
    if preview:  # 預覽只縮小，保持比例
        ph = load_config()["preview"]["height"]
        if h > ph:
            w, h = _even(w * ph / h), _even(ph)
    return _even(w), _even(h), fps


def _clip_chains(edl: dict, index_of: dict[str, int], w: int, h: int, fps: float) -> list[str]:
    """每個片段各自切出、縮放到目標規格，音訊缺軌的補靜音。"""
    parts = []
    for i, c in enumerate(edl["clips"]):
        src = clip_source(edl, c)
        n = index_of[src]
        parts.append(
            f"[{n}:v]trim=start={c['start']}:end={c['end']},setpts=PTS-STARTPTS,"
            f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
            f"setsar=1,fps={fps},format=yuv420p[v{i}]"
        )
        if has_audio(resolve(src)):
            parts.append(
                f"[{n}:a]atrim=start={c['start']}:end={c['end']},"
                f"asetpts=PTS-STARTPTS,{_AFMT}[a{i}]"
            )
        else:  # 無聲來源補等長靜音，否則 concat 會少一條音軌
            parts.append(
                f"anullsrc=r={_SR}:cl={_LAYOUT},atrim=duration={c['end'] - c['start']},"
                f"asetpts=PTS-STARTPTS,{_AFMT}[a{i}]"
            )
    return parts


def _join(parts: list[str], n: int, xfade: float, durations: list[float]) -> tuple[str, str]:
    """把各片段接起來，回傳 (video label, audio label)。"""
    if n == 1:
        return "[v0]", "[a0]"

    if xfade > 0:
        offsets = _clip_offsets(durations, xfade)
        cur_v, cur_a = "[v0]", "[a0]"
        for i in range(1, n):
            parts.append(
                f"{cur_v}[v{i}]xfade=transition=fade:duration={xfade}:"
                f"offset={offsets[i]:.3f}[vx{i}]"
            )
            parts.append(f"{cur_a}[a{i}]acrossfade=d={xfade}[ax{i}]")
            cur_v, cur_a = f"[vx{i}]", f"[ax{i}]"
        return cur_v, cur_a

    streams = "".join(f"[v{i}][a{i}]" for i in range(n))
    parts.append(f"{streams}concat=n={n}:v=1:a=1[vc][ac]")
    return "[vc]", "[ac]"


def _mix_tracks(parts: list[str], alabel: str, extras: list[tuple[int, dict, str]],
                total: float) -> str:
    """把旁白／背景音樂疊到原聲上。

    每軌各自截到成品長度、調音量、淡入淡出；amix 一定要 normalize=0，
    否則兩軌混音會把每軌音量砍半。
    """
    labels = [alabel]
    for idx, t, name in extras:
        fin, fout = float(t.get("fade_in", 0) or 0), float(t.get("fade_out", 0) or 0)
        chain = [f"[{idx}:a]atrim=duration={total:.3f}", "asetpts=PTS-STARTPTS",
                 f"volume={float(t.get('volume', 1.0))}"]
        if fin > 0:
            chain.append(f"afade=t=in:st=0:d={fin}")
        if fout > 0:
            chain.append(f"afade=t=out:st={max(0.0, total - fout):.3f}:d={fout}")
        chain.append("apad")          # 音軌比成品短時補靜音，amix 才不會提早收掉
        chain.append(_AFMT)
        parts.append(",".join(chain) + f"[{name}]")
        labels.append(f"[{name}]")

    # ponytail: 固定音量，沒做 sidechain ducking；旁白被蓋過就調低 music.volume
    parts.append(
        "".join(labels) + f"amix=inputs={len(labels)}:duration=first:normalize=0[amix]"
    )
    return "[amix]"


def write_srt(path: Path, edl: dict, segments_by_source: dict[str, list[dict]]) -> Path:
    """把各來源的逐字稿重新對時到輸出時間軸。"""
    clips = edl["clips"]
    xfade = transition_seconds(edl)
    offsets = _clip_offsets([c["end"] - c["start"] for c in clips], xfade)
    lines, n = [], 0
    for c, off in zip(clips, offsets):
        for s in segments_by_source.get(clip_source(edl, c), []):
            start, end = max(s["start"], c["start"]), min(s["end"], c["end"])
            if end - start <= 0.1:
                continue
            n += 1
            lines.append(
                f"{n}\n{srt_time(off + start - c['start'])} --> "
                f"{srt_time(off + end - c['start'])}\n{s['text']}\n"
            )
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _segments_by_source(srcs: list[str]) -> dict[str, list[dict]]:
    out = {}
    for s in srcs:
        t = workspace_for(resolve(s)) / "transcript.json"
        out[s] = read_json(t)["segments"] if t.exists() else []
    return out


def render(edl_path: Path, preview: bool = False, out_path: Path | None = None) -> Path:
    edl = read_json(edl_path)
    clips = edl["clips"]
    srcs = sources(edl)
    if not clips or not srcs:
        raise ValueError(f"{edl_path.name} 沒有可輸出的片段")
    for s in srcs:
        if not resolve(s).exists():
            raise FileNotFoundError(f"找不到原始檔：{resolve(s)}")

    cfg = load_config()
    rcfg, pcfg = cfg["render"], cfg["preview"]
    xfade = transition_seconds(edl)
    durations = [c["end"] - c["start"] for c in clips]
    total = sum(durations) - xfade * (len(clips) - 1)
    w, h, fps = _target_spec(edl, srcs, preview)

    index_of = {s: i for i, s in enumerate(srcs)}
    # ponytail: 全解碼 trim，切點最準；輸入變很長再改成 per-clip -ss 抽片段後 concat
    parts = _clip_chains(edl, index_of, w, h, fps)
    vlabel, alabel = _join(parts, len(clips), xfade, durations)

    out_cfg = edl.get("output") or {}
    # 先修補、再調音量。反過來的話 audio_filter 裡的 loudnorm 會把
    # source_volume 正規化掉，那個旋鈕就等於沒作用。
    # ponytail: 直接吃 ffmpeg 濾鏡字串，不另外包一層參數；寫錯 ffmpeg 會報錯
    if af := out_cfg.get("audio_filter"):
        parts.append(f"{alabel}{af}[afx]")
        alabel = "[afx]"
    src_vol = out_cfg.get("source_volume", 1.0)
    if src_vol != 1.0:  # 0 = 靜音原聲，環境雜音太吵時很常用
        parts.append(f"{alabel}volume={src_vol}[asrc]")
        alabel = "[asrc]"

    cmd = ["ffmpeg", "-y", "-v", "error"]
    for s in srcs:
        cmd += ["-i", str(resolve(s))]

    extras = []
    if not preview:   # 預覽只確認剪點，不花時間混音
        for key, name in (("voice", "vo"), ("music", "bgm")):
            if t := track_settings(edl, key):
                if t.get("loop"):
                    cmd += ["-stream_loop", "-1"]
                cmd += ["-i", str(resolve(t["file"]))]
                extras.append((len(srcs) + len(extras), t, name))
    if extras:
        alabel = _mix_tracks(parts, alabel, extras, total)

    out_dir = ROOT / "output"
    out_dir.mkdir(exist_ok=True)
    if out_path is None:
        stem = resolve(srcs[0]).stem if len(srcs) == 1 else "merged"
        out_path = out_dir / f"{stem}_{edl_path.stem}{'_preview' if preview else ''}.mp4"

    srt = write_srt(out_path.with_suffix(".srt"), edl, _segments_by_source(srcs))
    if (subs := out_cfg.get("subtitles")) and not preview:
        # subtitles: true = 燒自動產生的逐字稿；給字串 = 燒那個字幕／字卡檔（.srt/.ass）
        path = srt if subs is True else resolve(subs)
        if not path.exists():
            raise FileNotFoundError(f"找不到字幕檔：{path}")
        escaped = str(path).replace("\\", "/").replace(":", r"\:")
        parts.append(f"{vlabel}subtitles='{escaped}'[vsub]")
        vlabel = "[vsub]"

    cmd += [
        "-filter_complex", ";".join(parts),
        "-map", vlabel, "-map", alabel,
        "-c:v", "libx264",
        "-crf", str(pcfg["crf"] if preview else rcfg["crf"]),
        "-preset", "veryfast" if preview else rcfg["preset"],
        "-c:a", "aac", "-b:a", rcfg["audio_bitrate"],
        "-movflags", "+faststart", str(out_path),
    ]
    run(cmd)
    return out_path
