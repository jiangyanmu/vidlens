"""vidlens"""
import os
from pathlib import Path

__version__ = "0.1.0"

# 模型下載到專案內的 models/，不要散進全域的 ~/.cache/huggingface。
# 必須在任何 huggingface_hub / kokoro / faster-whisper 匯入之前設定，
# 所以放在套件的 __init__ 而不是 common.py。
os.environ.setdefault("HF_HOME", str(Path(__file__).resolve().parent.parent / "models"))
