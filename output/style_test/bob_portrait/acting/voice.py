from pathlib import Path
import sys, os
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[3]))
os.environ["HF_HUB_OFFLINE"]="1"
from vidlens.narrate import synth, _duration
for role, voice, lines in [
    ("master","zm_yunyang",["阿衡，若只剩最后一剑，你要留给谁？"]),
    ("heng","zm_yunxi",["师父过世那年，院里的梅树也枯了。","十年了，我还是习惯多倒一杯。","那时我说，留给天下第一。","如今，剑气只够再出一剑。","师父。","弟子替您，借个春天。","您看，梅花开了。","茶还热着呢。"])
]:
    for path in synth(lines,voice,"-14%",here,"kokoro",role):
        print(path.name,_duration(path))
