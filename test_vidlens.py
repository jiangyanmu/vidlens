"""純邏輯自我檢查：uv run python test_vidlens.py

只涵蓋不碰 ffmpeg / Whisper 的部分（EDL 驗證、轉場時間軸、字幕對時、自動剪輯）。
"""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from vidlens import auto, edl, narrate
from vidlens.render import _clip_offsets, write_srt
from vidlens.silence import overlap
from vidlens.transcribe import text_between

DEMO = "input/demo.mp4"
OK = {
    "source": DEMO,
    "goal": "剪成 60 秒精華",
    "clips": [{"start": 10, "end": 40}, {"start": 100, "end": 130}],
}
DUR = {DEMO: 200.0}


def _errs(e, d=DUR):
    """驗證時忽略「檔案不存在」，測試環境沒有真的影片。"""
    return [x for x in edl.validate(e, d) if "找不到" not in x]


def test_edl_valid():
    assert _errs(OK) == [], _errs(OK)
    assert edl.total_duration(OK) == 60.0
    assert edl.target_duration(OK) == 60.0
    assert edl.target_duration({"goal": "剪成 2 分鐘"}) == 120.0
    assert edl.target_duration({"goal": "剪短一點"}) is None
    assert edl.sources(OK) == [DEMO]


def test_edl_invalid():
    assert _errs({**OK, "clips": [{"start": 5, "end": 5}]})                    # start >= end
    assert _errs({**OK, "clips": [{"start": -1, "end": 5}]})                   # 負數
    assert _errs({**OK, "clips": [{"start": 0, "end": 300}]})                  # 超過長度
    assert _errs({**OK, "clips": [{"start": 0, "end": 10}, {"start": 5, "end": 20}]})  # 重疊
    assert _errs({**OK, "clips": [{"start": 0, "end": 10}]})                   # 總長不符
    assert _errs({"clips": []})                                               # 空清單
    assert _errs({"clips": [{"start": 0, "end": 10}]})                         # 缺 source
    # 無目標長度就不檢查總長
    assert _errs({**OK, "goal": "剪短一點", "clips": [{"start": 0, "end": 10}]}) == []


def test_multi_source():
    e = {
        "goal": "合併兩支",
        "clips": [
            {"start": 0, "end": 10, "source": "input/a.mp4"},
            {"start": 0, "end": 10, "source": "input/b.mp4"},
        ],
    }
    d = {"input/a.mp4": 30.0, "input/b.mp4": 30.0}
    assert edl.sources(e) == ["input/a.mp4", "input/b.mp4"]
    assert _errs(e, d) == [], _errs(e, d)          # 不同來源的相同時間碼不算重疊
    e["clips"][1]["source"] = "input/a.mp4"
    assert _errs(e, d)                              # 同一來源就算重疊
    # 頂層 source 當預設值
    assert edl.clip_source({"source": DEMO}, {"start": 0, "end": 1}) == DEMO


def test_timeline():
    assert edl.transition_seconds({"transitions": "crossfade_0.3s"}) == 0.3
    assert edl.transition_seconds({"transitions": 0}) == 0.0
    assert _clip_offsets([4.0, 4.0, 4.0], 0.0) == [0.0, 4.0, 8.0]
    assert _clip_offsets([4.0, 4.0, 4.0], 0.5) == [0.0, 3.5, 7.0]
    # 轉場會讓成品比片段總和短
    assert edl.total_duration({**OK, "transitions": "crossfade_0.5s"}) == 59.5


def test_music():
    assert edl.music_settings({}) is None
    m = edl.music_settings({"music": {"file": "input/bgm.mp3", "volume": 0.3}})
    assert m["volume"] == 0.3 and m["fade_out"] > 0      # 自己的值優先，其餘吃 config
    assert edl.music_settings({"music": "input/bgm.mp3"})["file"] == "input/bgm.mp3"


def test_srt():
    segs = [{"start": 1.0, "end": 4.0, "text": "A"},
            {"start": 13.5, "end": 16.0, "text": "B"},
            {"start": 30.0, "end": 31.0, "text": "剪掉"}]
    e = {"source": DEMO, "transitions": 0.5,
         "clips": [{"start": 1.0, "end": 5.0}, {"start": 13.0, "end": 17.0}]}
    with TemporaryDirectory() as d:
        text = write_srt(Path(d) / "t.srt", e, {DEMO: segs}).read_text(encoding="utf-8")
    assert "00:00:00,000 --> 00:00:03,000" in text   # A 對到輸出開頭
    assert "00:00:04,000 --> 00:00:06,500" in text   # B 扣掉 0.5s 轉場
    assert "剪掉" not in text                         # 不在任何片段內


def test_spans():
    assert auto._merge([(5, 8), (0, 3)]) == [(0, 3), (5, 8)]
    assert auto._merge([(0, 3), (3.2, 8)], gap=0.5) == [(0, 8)]
    assert auto._subtract([(0, 10)], [(3, 5)]) == [(0, 3), (5, 10)]
    assert auto._subtract([(0, 10)], [(0, 10)]) == []
    assert auto._subtract([(0, 10)], [(20, 30)]) == [(0, 10)]


def test_tighten():
    tr = {"segments": [
        {"start": 0, "end": 4, "text": "正文", "words": [{"word": "正文", "start": 0, "end": 4}]},
        {"start": 6, "end": 7, "text": "嗯", "words": [{"word": "嗯", "start": 6, "end": 7}]},
        {"start": 7, "end": 12, "text": "結尾", "words": [{"word": "結尾", "start": 7, "end": 12}]},
    ]}
    sil = [{"start": 12.0, "end": 20.0, "duration": 8.0}]
    e = auto.tighten(DEMO, 20.0, tr, sil)
    assert e["clips"], e
    assert e["clips"][-1]["end"] < 13.0                      # 片尾靜音被剪掉
    assert not any(c["start"] <= 6.5 <= c["end"] for c in e["clips"])  # 「嗯」被剪掉
    assert _errs(e, {DEMO: 20.0}) == [], _errs(e, {DEMO: 20.0})


def test_highlights():
    scenes = [{"id": i, "start": i * 10.0, "end": i * 10.0 + 10.0} for i in range(4)]
    tr = {"segments": [
        {"start": 0, "end": 9, "text": "短"},
        {"start": 10, "end": 19, "text": "這一段講了非常多內容資訊密度很高"},
        {"start": 20, "end": 29, "text": "中等長度的內容"},
    ]}
    e = auto.highlights(DEMO, 20.0, scenes, tr, [])
    assert abs(edl.total_duration(e) - 20.0) < 0.1           # 剛好命中目標
    assert e["clips"] == sorted(e["clips"], key=lambda c: c["start"])  # 照原片順序
    assert e["clips"][0]["start"] == 10.0                    # 密度最高的優先
    assert _errs(e, {DEMO: 40.0}) == [], _errs(e, {DEMO: 40.0})


ASS_SAMPLE = r"""[Events]
Dialogue: 0, 0:00:01.50, 0:00:06.20, Title, , 0, 0, 0, , {\fad(400,400)}捷運站　步行 9 分鐘\N{\fs34}全新整理
Dialogue: 0, 0:01:07.00, 0:01:09.00, Room, , 0, 0, 0, , 衛浴
"""


def test_narrate_script():
    with TemporaryDirectory() as d:
        f = Path(d) / "captions.ass"
        f.write_text(ASS_SAMPLE, encoding="utf-8")
        cues = narrate.draft_from_ass(f)
        assert [c[0] for c in cues] == [1.5, 67.0]            # 跨分鐘的時間碼要正確
        assert cues[0][1] == "捷運站，步行，9，分鐘，全新整理"  # 標籤去掉、空白與換行變停頓

        script = Path(d) / "narration.txt"
        narrate.write_script(script, cues)
        assert narrate.load_script(script) == cues            # 寫出去再讀回來要一致

        script.write_text("# 註解\n\n00:03.5  你好\n", encoding="utf-8")
        assert narrate.load_script(script) == [(3.5, "你好")]

        script.write_text("亂寫的一行\n", encoding="utf-8")
        try:
            narrate.load_script(script)
            raise AssertionError("格式錯誤應該要報錯")
        except ValueError:
            pass


def test_tracks():
    e = {"output": {"voice": "a.mp3", "music": {"file": "b.mp3", "volume": 0.3}}}
    assert edl.track_settings(e, "voice") == {"volume": 1.0, "loop": False, "file": "a.mp3"}
    m = edl.track_settings(e, "music")
    assert m["volume"] == 0.3 and m["loop"] is True       # 音樂循環、旁白不循環
    assert edl.track_settings({}, "voice") is None
    assert edl.track_settings({"music": "c.mp3"}, "music")["file"] == "c.mp3"  # 頂層也認


def test_helpers():
    segs = [{"start": 0, "end": 3, "text": "前"}, {"start": 5, "end": 8, "text": "後"}]
    assert text_between(segs, 0, 4) == "前"
    assert text_between(segs, 0, 10) == "前後"
    assert text_between(segs, 3, 5) == ""
    spans = [{"start": 2.0, "end": 6.0}]
    assert overlap(spans, 0.0, 4.0) == 2.0
    assert overlap(spans, 10.0, 12.0) == 0.0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"  ✓ {name}")
    print("all ok")
