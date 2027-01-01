"""Run from the repo root after rendering both experiments."""
import csv
import json
import subprocess
from pathlib import Path

scene = Path(__file__).resolve().parent
baseline = scene.parent / "v4"
assert (scene / "strike.json").read_bytes() == (baseline / "strike.json").read_bytes()
actor = json.loads((scene / "actor.json").read_text())
bones = json.loads((baseline / "actor.json").read_text())["bones"]
assert all(actor["bones"][k] == v for k, v in bones.items())
assert len(set(p["id"] for p in actor["parts"])) == len(actor["parts"])
for part in actor["parts"]:
    assert part["weights"] == {part["bone"]: 1}
    assert part["parent"] == actor["bones"][part["bone"]][0]
    x, y, w, h = part["region"]
    width, height = part["sourceSize"]
    assert 0 <= x < x+w <= width and 0 <= y < y+h <= height

def values(path):
    with path.open() as f:
        rows = list(csv.DictReader(f))
    assert [int(row["frame"]) for row in rows] == list(range(103))
    return rows

out = Path("output/a2")
ref = values(Path("output/v4/clean.csv"))
for name in ["clean", "fx", "rig", "pair", "trio"]:
    path = out / (name + ".mp4")
    info = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)
    ]))["streams"][0]
    assert int(info["nb_frames"]) == 103 and info["avg_frame_rate"] == "30/1"
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(path),"-f","null","-"],check=True)
    print(name, info["width"], info["height"])
    if name in ("pair","trio"):
        continue
    rows = values(path.with_suffix(".csv"))
    delta = max(abs(float(x[k])-float(y[k])) for x,y in zip(ref,rows)
                for k in x if k not in ("length","frame"))
    length = [float(x["length"]) for x in rows]
    print("max joint difference",delta,"sword length variation",max(length)-min(length))
    assert delta < 0.001 and max(length)-min(length) < 0.001
