"""渲染前驗證 spec 與它引用的素材。回傳錯誤字串清單，空清單代表通過。"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import ASSETS

ID = re.compile(r"[a-z0-9_]+\Z")
LAYERS = ("body", "arm", "face")
MARKERS = ("palm_r", "palm_l", "sole_r", "sole_l", "eye", "hit")
FACINGS = ("left", "right")

NUM, POS, NAT, STR = "數字", "正整數", "非負整數", "字串 ID"
POINT, OBJ, LIST = "[x, y]", "物件", "非空陣列"

SPEC = {"schema_version": POS, "id": STR, "seed": NAT, "width": POS, "height": POS,
        "fps": POS, "actors": OBJ, "shots": LIST}
ACTOR = {"skin": STR, "rig": STR, "view": STR, "facing": STR}
SHOT = {"id": STR, "frames": POS, "background": STR, "camera": OBJ, "positions": OBJ, "tracks": LIST}
CAMERA = {"center": POINT, "zoom": NUM}
TRACK = {"actor": STR, "layer": STR, "clip": STR, "start": NAT, "end": POS}


class DuplicateKey(ValueError):
    pass


def _no_dup(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise DuplicateKey(f"JSON 內重複的欄位或 ID：{k}")
        out[k] = v
    return out


def _bad_const(name):
    raise ValueError(f"不接受 {name}")


def load(path: Path):
    """讀 JSON；重複的 key、NaN、Infinity 視為錯誤，而不是默默接受。"""
    return json.loads(Path(path).read_text(encoding="utf-8"),
                      object_pairs_hook=_no_dup, parse_constant=_bad_const)


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


CHECKS = {
    NUM: _num,
    POS: lambda v: _int(v) and v > 0,
    NAT: lambda v: _int(v) and v >= 0,
    STR: lambda v: isinstance(v, str) and bool(ID.match(v)),
    POINT: lambda v: isinstance(v, list) and len(v) == 2 and all(map(_num, v)),
    OBJ: lambda v: isinstance(v, dict),
    LIST: lambda v: isinstance(v, list) and bool(v),
}


def _shape(obj, schema: dict, where: str, errs: list[str]) -> bool:
    """檢查缺欄位、未知欄位與型別。ID 只收小寫英數底線，所以不可能帶路徑。"""
    before = len(errs)
    if not isinstance(obj, dict):
        errs.append(f"{where}：必須是物件")
        return False
    errs += [f"{where}.{k}：未知欄位" for k in obj if k not in schema]
    for k, kind in schema.items():
        if k not in obj:
            errs.append(f"{where}.{k}：缺少欄位")
        elif not CHECKS[kind](obj[k]):
            errs.append(f"{where}.{k}：必須是{kind}，收到 {obj[k]!r}")
    return len(errs) == before


def _asset(path: Path, where: str, errs: list[str]):
    if not path.is_file():
        errs.append(f"{where}：找不到素材 {path.name if path.stem != 'manifest' else path.parent.name}")
        return None
    try:
        return load(path)
    except ValueError as e:
        errs.append(f"{where}：{path.name} 不是合法 JSON：{e}")
        return None


def _art_file(folder: Path, name, where: str, errs: list[str]) -> None:
    f = folder / str(name)
    if f.resolve().parent != folder.resolve() or f.suffix not in (".svg", ".png"):
        errs.append(f"{where}：不允許的圖檔路徑 {name}")
    elif not f.is_file():
        errs.append(f"{where}：缺少圖檔 {name}")


def _license(m: dict, where: str, errs: list[str]) -> None:
    errs += [f"{where}：素材清單缺少 {k}" for k in ("author", "source", "license") if not m.get(k)]


def _actor(a: dict, where: str, assets: Path, errs: list[str]):
    """回傳 (rig, skin)，任一有問題就回傳 None。"""
    rig = _asset(assets / "rigs" / f"{a['rig']}.json", f"{where}.rig", errs)
    folder = assets / "characters" / a["skin"]
    skin = _asset(folder / "manifest.json", f"{where}.skin", errs)
    if rig is None or skin is None:
        return None
    before = len(errs)
    if a["rig"] not in skin["rigs"]:
        errs.append(f"{where}.rig：外觀 {a['skin']} 不相容骨架 {a['rig']}，只支援 {skin['rigs']}")
    for name, m in (("骨架", rig), ("外觀", skin)):
        if a["view"] not in m["views"]:
            errs.append(f"{where}.view：{name}沒有 {a['view']} 視角，只支援 {m['views']}")
    if a["facing"] not in FACINGS:
        errs.append(f"{where}.facing：必須是 {FACINGS} 之一")
    elif a["facing"] not in skin["facings"]:
        errs.append(f"{where}.facing：外觀 {a['skin']} 沒有朝 {a['facing']} 的圖層，不自動鏡像")

    seen = set()
    for b, d in rig["bones"].items():
        if d["parent"] is not None and d["parent"] not in seen:
            errs.append(f"{where}.rig：骨骼 {b} 的父骨骼 {d['parent']} 不存在或排在後面")
        seen.add(b)
    for m in MARKERS:
        if m not in rig["markers"]:
            errs.append(f"{where}.rig：骨架缺少定位點 {m}")
        elif rig["markers"][m]["bone"] not in rig["bones"]:
            errs.append(f"{where}.rig：定位點 {m} 掛在不存在的骨骼")

    _license(skin, f"{where}.skin", errs)
    for p in skin["parts"]:
        if p["bone"] not in rig["bones"]:
            errs.append(f"{where}.skin：分件 {p['file']} 掛在不存在的骨骼 {p['bone']}")
        _art_file(folder, p["file"], f"{where}.skin", errs)
    variants = slots(skin)
    for s, vs in variants.items():
        if skin["defaults"].get(s) not in vs:
            errs.append(f"{where}.skin：slot {s} 沒有有效的預設值")
    return (rig, skin) if len(errs) == before else None


def slots(skin: dict) -> dict[str, set]:
    out: dict[str, set] = {}
    for p in skin["parts"]:
        if "slot" in p:
            out.setdefault(p["slot"], set()).add(p["variant"])
    return out


def _track(t: dict, shot: dict, spec: dict, rigs: dict, where: str, assets: Path, errs: list[str]) -> None:
    clip = _asset(assets / "actions" / f"{t['clip']}.json", f"{where}.clip", errs)
    if t["start"] >= t["end"]:
        errs.append(f"{where}：start {t['start']} 必須小於 end {t['end']}")
    if t["end"] > shot["frames"]:
        errs.append(f"{where}.end：{t['end']} 超過鏡頭長度 {shot['frames']}")
    if t["layer"] not in LAYERS:
        errs.append(f"{where}.layer：必須是 {LAYERS} 之一")
    if clip is None:
        return
    if clip["layer"] != t["layer"]:
        errs.append(f"{where}.layer：動作 {t['clip']} 屬於 {clip['layer']} 層，不是 {t['layer']}")
    if not clip["loop"] and t["end"] - t["start"] != clip["length"]:
        errs.append(f"{where}：動作 {t['clip']} 長 {clip['length']} 幀，區間卻是 {t['end'] - t['start']} 幀")
    a = spec["actors"][t["actor"]]
    if a["rig"] not in clip["rigs"]:
        errs.append(f"{where}.clip：動作 {t['clip']} 不相容骨架 {a['rig']}")
    if a["view"] not in clip["views"]:
        errs.append(f"{where}.clip：動作 {t['clip']} 沒有測過 {a['view']} 視角")
    if rigs.get(t["actor"]):
        rig, skin = rigs[t["actor"]]
        for b in {**clip.get("rotation", {}), **clip.get("position", {})}:
            if b not in rig["bones"]:
                errs.append(f"{where}.clip：動作 {t['clip']} 用到不存在的骨骼 {b}")
        have = slots(skin)
        for s, keys in clip.get("swap", {}).items():
            for _, v in keys:
                if v not in have.get(s, ()):
                    errs.append(f"{where}.clip：外觀 {a['skin']} 缺少 {s}={v} 的圖")


def validate(spec, assets: Path = ASSETS) -> list[str]:
    errs: list[str] = []
    if not _shape(spec, SPEC, "spec", errs):
        return errs
    if spec["schema_version"] != 1:
        errs.append(f"spec.schema_version：只支援 1，收到 {spec['schema_version']}")
    if spec["width"] * 9 != spec["height"] * 16 or spec["width"] % 2 or spec["height"] % 2:
        errs.append("spec.width/height：目前只支援偶數的 16:9 解析度")

    rigs, bad_actor = {}, False
    for aid, a in spec["actors"].items():
        where = f"人物 {aid}"
        if not ID.match(aid):
            errs.append(f"{where}：ID 只能用小寫英數與底線")
        if _shape(a, ACTOR, where, errs):
            rigs[aid] = _actor(a, where, assets, errs)
        else:
            bad_actor = True
    if bad_actor:
        return errs

    ids = set()
    for i, shot in enumerate(spec["shots"]):
        where = f"鏡頭 {shot.get('id', i) if isinstance(shot, dict) else i}"
        if not _shape(shot, SHOT, where, errs):
            continue
        if shot["id"] in ids:
            errs.append(f"{where}：重複的鏡頭 ID")
        ids.add(shot["id"])

        if _shape(shot["camera"], CAMERA, f"{where}.camera", errs) and shot["camera"]["zoom"] <= 0:
            errs.append(f"{where}.camera.zoom：必須大於 0")
        folder = assets / "backgrounds" / shot["background"]
        bg = _asset(folder / "manifest.json", f"{where}.background", errs)
        if bg:
            _license(bg, f"{where}.background", errs)
            _art_file(folder, bg["file"], f"{where}.background", errs)
        for aid, p in shot["positions"].items():
            if aid not in spec["actors"]:
                errs.append(f"{where}.positions.{aid}：未定義的人物")
            if not CHECKS[POINT](p):
                errs.append(f"{where}.positions.{aid}：必須是{POINT}")

        good = []
        for j, t in enumerate(shot["tracks"]):
            tw = f"{where} 軌道 {j}"
            if not _shape(t, TRACK, tw, errs):
                continue
            tw += f"（人物 {t['actor']}、{t['clip']}）"
            if t["actor"] not in shot["positions"] or t["actor"] not in spec["actors"]:
                errs.append(f"{tw}.actor：人物沒有出現在這個鏡頭的 positions")
                continue
            _track(t, shot, spec, rigs, tw, assets, errs)
            # ponytail: 同層重疊一律拒絕；需要左右手同時各演一段時再改成比對部位
            for k, u in good:
                if (u["actor"], u["layer"]) == (t["actor"], t["layer"]) and \
                        t["start"] < u["end"] and u["start"] < t["end"]:
                    errs.append(f"{tw}：與軌道 {k}（{u['clip']}）在 {t['layer']} 層時間重疊")
            good.append((j, t))
    return errs
