"""Run from repository root. Writes only to output/v4b2."""
import json
import subprocess as sp
from time import perf_counter
from pathlib import Path
import cv2 as cv
import numpy as np

base = Path(__file__).parent
out = Path("output/v4b2")
out.mkdir(exist_ok=True)
config = json.loads((base/"timing.json").read_text(encoding="utf-8-sig"))
cost = {}
cv.setNumThreads(4)
def ff(*args):
    sp.run(["ffmpeg","-v","error","-y",*map(str,args)],check=True)

t = perf_counter()
for key,(w,x,y) in config["layout"].items():
    ff("-i","output/v4/plate.png","-i",base/"assets"/(key+".png"),
       "-filter_complex",f"[0:v]scale=1920:1080:flags=lanczos,format=rgb24[bg];[1:v]scale={w}:-1:flags=lanczos,format=rgba[fg];[bg][fg]overlay=x={x}:y={y}:format=rgb,format=rgb24",
       "-frames:v",1,out/(key+".png"))
cost["layout"]=perf_counter()-t
art={}
for key in config["extended"]:
    src=out if key in config["layout"] else Path("output/v4b")
    art[key]=cv.resize(cv.imread(str(src/(key+".png"))),(1280,720),interpolation=cv.INTER_AREA)

def label(img,title):
    img=img.copy()
    cv.rectangle(img,(0,0),(89,33),(28,22,17),-1)
    cv.putText(img,title,(6,24),cv.FONT_HERSHEY_SIMPLEX,.65,(255,255,255),1,cv.LINE_AA)
    return img

def sheet(name,items):
    panels=[label(cv.resize(a,(480,270),interpolation=cv.INTER_AREA),k) for k,a in items]
    cv.imwrite(str(out/(name+".png")),np.vstack([np.hstack(panels[i:i+4]) for i in range(0,len(panels),4)]))

def flow(a,b,n):
    gray=[cv.cvtColor(x,cv.COLOR_BGR2GRAY) for x in (a,b)]
    def field(i,j):
        return cv.calcOpticalFlowFarneback(gray[i],gray[j],None,.5,6,35,5,7,1.5,0)
    ab,ba=field(0,1),field(1,0)
    grid=np.indices(a.shape[:2],dtype=np.float32)[::-1].transpose(1,2,0)
    # Deliberately retain disocclusion failures for inspection.
    for i in range(1,n+1):
        u=i/(n+1)
        x=cv.remap(a,grid-u*ab,None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
        y=cv.remap(b,grid-(1-u)*ba,None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
        yield cv.addWeighted(x,1-u,y,u,0)

def encode(name,frames):
    assert len(frames)==103
    start=perf_counter()
    path=out/(name+".mp4")
    cmd=["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","bgr24","-s","1280x720","-r","30","-i","-",
         "-an","-c:v","libx264","-crf","15","-pix_fmt","yuv420p","-movflags","+faststart",str(path)]
    with sp.Popen(cmd,stdin=sp.PIPE) as proc:
        for im in frames:
            proc.stdin.write(im.tobytes())
    if proc.returncode: raise RuntimeError(name)
    cost[name]=perf_counter()-start
    start=perf_counter()
    ff("-i",path,"-vf","setpts=4*PTS,fps=30,tpad=stop_mode=clone:stop_duration=1","-frames:v",412,"-an","-crf",15,out/(name+"-slow.mp4"))
    cost[name+"-slow"]=perf_counter()-start

versions=[]
for i in range(1,5):
    name=f"B{i}"
    keys=config["extended" if i==4 else "base"]
    counts=config["B2" if i==3 else name]
    assert len(keys)==len(counts)
    frames=[]
    for j,(k,count) in enumerate(zip(keys,counts)):
        n=config["B3_transition"][j] if i==3 and j<len(keys)-1 else 0
        assert 0<=n<count
        frames.extend([art[k]]*(count-n))
        if n:
            start=perf_counter()
            frames.extend(flow(art[k],art[keys[j+1]],n))
            cost["flow"]=cost.get("flow",0)+perf_counter()-start
    encode("V4-"+name,frames)
    if i==3:
        sheet(name,[(str(f),frames[f]) for f in [6,19,38,39,45,50,53,69,70,71,72,73]])
    else:
        sheet(name,[(k+" x"+str(c),art[k]) for k,c in zip(keys,counts)])
    versions.append(frames)
def panel(images):
    a=[label(cv.resize(im,(640,360),interpolation=cv.INTER_AREA),"B"+str(i+1)) for i,im in enumerate(images)]
    return np.vstack([np.hstack(a[:2]),np.hstack(a[2:])])
encode("compare",[panel(x) for x in zip(*versions)])
(out/"seconds.json").write_text(json.dumps(cost,indent=2))
print(cost)
