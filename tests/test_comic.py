"""python -m unittest discover -s tests"""
import copy
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools import ASSETS, ROOT
from tools.quality import inspect
from tools.render import NAMES, find, render
from tools.validate import load, validate

SMOKE = ROOT / "episodes" / "smoke.json"


class Validate(unittest.TestCase):
    def setUp(self):
        self.spec = load(SMOKE)
        self.shot = self.spec["shots"][0]
        self.tracks = self.shot["tracks"]

    def rejects(self, text, assets=ASSETS):
        errs = validate(self.spec, assets)
        self.assertTrue(any(text in e for e in errs), errs)

    def test_smoke_ok(self):
        self.assertEqual(validate(self.spec), [])

    def test_unknown_field(self):
        self.shot["script"] = "x"
        self.rejects("鏡頭 s01.script：未知欄位")

    def test_missing_field(self):
        del self.shot["camera"]
        self.rejects("缺少欄位")

    def test_bool_is_not_a_number(self):
        self.shot["frames"] = True
        self.rejects("正整數")

    def test_path_traversal_id(self):
        self.shot["background"] = "../../secret"
        self.rejects("字串 ID")

    def test_missing_asset(self):
        self.shot["background"] = "nowhere"
        self.rejects("找不到素材 nowhere")

    def test_wrong_rig(self):
        self.spec["actors"]["a"]["rig"] = "horse_v1"
        self.rejects("horse_v1")

    def test_untested_view_and_facing(self):
        self.spec["actors"]["a"].update(view="front", facing="left")
        self.rejects("沒有 front 視角")
        self.rejects("不自動鏡像")

    def test_time_out_of_range(self):
        self.tracks[0]["end"] = 91
        self.rejects("超過鏡頭長度 90")

    def test_empty_interval(self):
        self.tracks[2].update(start=40, end=40)
        self.rejects("必須小於")

    def test_track_overlap(self):
        self.tracks.append({**self.tracks[1], "start": 30, "end": 90})
        self.rejects("時間重疊")

    def test_adjacent_tracks_ok(self):
        self.tracks.append({**self.tracks[2], "start": 40, "end": 46})
        self.assertEqual(validate(self.spec), [])

    def test_wrong_layer(self):
        self.tracks[2]["layer"] = "arm"
        self.rejects("屬於 face 層")

    def test_duplicate_shot(self):
        self.spec["shots"].append(copy.deepcopy(self.shot))
        self.rejects("重複的鏡頭 ID")

    def test_undefined_actor(self):
        self.tracks[0]["actor"] = "b"
        self.rejects("人物 b")

    def test_duplicate_json_key(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.json"
            p.write_text('{"a": 1, "a": 2}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "重複"):
                load(p)

    def test_broken_assets(self):
        """缺圖、缺定位點、不相容骨架、缺授權。"""
        with tempfile.TemporaryDirectory() as d:
            assets = Path(d) / "assets"
            shutil.copytree(ASSETS, assets)
            skin = assets / "characters" / "scholar_01"
            (skin / "face.svg").unlink()
            m = load(skin / "manifest.json")
            m["rigs"], m["license"] = ["other"], ""
            (skin / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
            r = load(assets / "rigs" / "adult_v1.json")
            del r["markers"]["palm_r"]
            (assets / "rigs" / "adult_v1.json").write_text(json.dumps(r), encoding="utf-8")
            for text in ("缺少圖檔 face.svg", "缺少定位點 palm_r", "不相容骨架", "缺少 license"):
                self.rejects(text, assets)


@unittest.skipUnless(all(map(find, NAMES)), "缺少 Godot 或 FFmpeg，跳過渲染測試")
class Render(unittest.TestCase):
    """真的渲染 smoke，確認規格，以及眼睛與手臂各自獨立移動。"""

    @classmethod
    def setUpClass(cls):
        # 路徑刻意含空格與中文
        cls.tmp = tempfile.TemporaryDirectory(prefix="動態 漫 ")
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.spec = load(SMOKE)
        cls.spec["id"] = "unittest"
        path = Path(cls.tmp.name) / "測試 spec.json"
        path.write_text(json.dumps(cls.spec), encoding="utf-8")
        cls.mp4 = Path(cls.tmp.name) / "成片 a.mp4"
        render(cls.spec, path, cls.mp4)

    def diff(self, f1, f2, box):
        """兩幀在 (x, y, w, h) 區域的平均灰階差。"""
        x, y, w, h = box
        raw = [subprocess.run([find("FFMPEG_BIN"), "-v", "error", "-i", str(self.mp4), "-vf",
                               f"select=eq(n\\,{f}),crop={w}:{h}:{x}:{y},format=gray", "-frames:v", "1",
                               "-f", "rawvideo", "-"], capture_output=True, check=True).stdout for f in (f1, f2)]
        self.assertEqual(len(raw[0]), w * h)
        return sum(abs(a - b) for a, b in zip(*raw)) / (w * h)

    EYES, ARM = (560, 134, 40, 14), (610, 160, 70, 80)
    SKIRT, WALL = (520, 340, 90, 150), (1000, 60, 200, 80)

    def test_format(self):
        self.assertEqual(inspect(self.mp4, self.spec), [])

    def test_wrong_frame_count_detected(self):
        self.assertTrue(inspect(self.mp4, self.spec, 91))

    def test_eyes_and_arm_move_independently(self):
        # 眨眼造成的變化要遠大於同樣 3 幀、沒有眨眼時的待機晃動
        blink, idle = self.diff(33, 36, self.EYES), self.diff(42, 45, self.EYES)
        self.assertGreater(blink, 5)
        self.assertGreater(blink, idle * 3)
        # 抬手 0→45 只有手臂大動；衣襬微動，背景不動，證明不是推鏡或整張平移
        arm = self.diff(0, 45, self.ARM)
        self.assertGreater(arm, 10)
        self.assertLess(self.diff(0, 45, self.SKIRT), arm / 2)
        self.assertLess(self.diff(0, 45, self.WALL), 1)


if __name__ == "__main__":
    unittest.main()
