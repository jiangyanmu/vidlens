"""階段 A-6：把場景代表畫面拼成 4x4 縮圖牆，每格標註場景編號與時間碼。"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .common import load_config, tc

_LABEL_H = 22


def _font(size: int):
    try:  # ponytail: 有中文字型更好看，但標籤只有數字，載不到就用內建
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default(size)


def build_sheets(ws: Path, scenes: list[dict], force: bool = False) -> list[dict]:
    cfg = load_config()["sheets"]
    cols, rows = cfg["grid"]
    per_sheet = cols * rows
    frames_dir, sheets_dir = ws / "frames", ws / "sheets"
    sheets_dir.mkdir(exist_ok=True)

    font = _font(14)
    result = []

    for n, i in enumerate(range(0, len(scenes), per_sheet), 1):
        chunk = scenes[i : i + per_sheet]
        out = sheets_dir / f"sheet_{n:02d}.jpg"
        result.append({
            "file": f"sheets/{out.name}",
            "first_scene": chunk[0]["id"],
            "last_scene": chunk[-1]["id"],
        })
        if out.exists() and not force:
            continue

        tiles = []
        for sc in chunk:
            p = frames_dir / f"scene_{sc['id']:04d}.jpg"
            if p.exists():
                tiles.append((sc, Image.open(p).convert("RGB")))
        if not tiles:
            result.pop()
            continue

        tw = max(im.width for _, im in tiles)
        th = max(im.height for _, im in tiles)
        # 最後一張通常不滿格，畫布只開實際用到的大小（省 token）
        used_cols = min(len(tiles), cols)
        used_rows = -(-len(tiles) // cols)
        sheet = Image.new("RGB", (used_cols * tw, used_rows * (th + _LABEL_H)), "black")
        draw = ImageDraw.Draw(sheet)

        for k, (sc, im) in enumerate(tiles):
            x, y = (k % cols) * tw, (k // cols) * (th + _LABEL_H)
            sheet.paste(im, (x, y))
            label = f"#{sc['id']}  {tc(sc['start'])}-{tc(sc['end'])}"
            draw.text((x + 4, y + th + 3), label, fill="white", font=font)

        sheet.save(out, quality=cfg["jpeg_quality"])

    return result
