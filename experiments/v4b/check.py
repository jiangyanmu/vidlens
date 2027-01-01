import json
import subprocess as sp
from pathlib import Path
import cv2 as cv
import numpy as np

out=Path("output/v4b2")
cfg=json.loads(Path(__file__).with_name("timing.json").read_text(encoding="utf-8-sig"))
for f in sorted(out.glob("*.mp4")):
    streams=json.loads(sp.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(f)]))["streams"]
    assert len(streams)==1
    v=streams[0]
    assert (v["width"],v["height"],v["avg_frame_rate"])==(1280,720,"30/1")
    assert int(v["nb_frames"])==(412 if "slow" in f.name else 103)
    sp.run(["ffmpeg","-v","error","-xerror","-i",str(f),"-f","null","-"],check=True)
    print(f.name,v["nb_frames"])
data={}
for k in cfg["extended"]:
    a=cv.imread(str((Path("output/v4b") if k in cfg["base"] else out)/(k+".png")))
    assert a.shape==(1080,1920,3)
    data[k]=a
for key in ("base","extended"):
    ids=cfg[key]
    for i,j in zip(ids,ids[1:]):
        diff=cv.absdiff(data[i],data[j])
        assert not np.any(diff[:40]) and not np.any(diff[:,1800:])
        print(i,j,round(100*np.mean(diff.max(axis=2)>30),2))
