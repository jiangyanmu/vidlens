from pathlib import Path
import sys, os
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[3]))
os.environ["HF_HUB_OFFLINE"]="1"
import vidlens
from kokoro import KPipeline
import json
import soundfile as sf
pipe=KPipeline(lang_code="z",repo_id="hexgrad/Kokoro-82M")
timings={}
for role, voice, lines in [
    ("master","zm_yunyang",["阿衡，若只剩最后一剑，你要留给谁？"]),
    ("heng","zm_yunxi",["师父过世那年，院里的梅树也枯了。","十年了，我还是习惯多倒一杯。","那时我说，留给天下第一。","如今，剑气只够再出一剑。","师父。","弟子替您，借个春天。","您看，梅花开了。","茶还热着呢。"])
]:
    for index,line in enumerate(lines,1):
        result,=pipe(line,voice=voice,speed=.86)
        name=f"{role}_{index:03d}"
        phones="^"+"".join(ch for ch in result.phonemes if ch in pipe.model.vocab)+"$"
        duration=result.pred_dur.tolist()
        print(name,phones,len(duration),len(phones),len(result.audio),sf.info(here/(name+'.wav')).frames)
        assert len(duration)==len(phones)
        timings[name]=list(zip(phones,duration))
(here/"phones.json").write_text(json.dumps(timings))
