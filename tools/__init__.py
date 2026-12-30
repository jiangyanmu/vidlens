"""動態漫畫製作工具。只用標準庫，不依賴 vidlens 套件。"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENGINE = ROOT / "engine"
ASSETS = ENGINE / "assets"
BUILD = ROOT / "build"
