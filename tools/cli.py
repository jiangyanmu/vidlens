"""動態漫畫 CLI：python -m tools.cli {doctor,validate,render,verify}"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from . import BUILD, ROOT
from .quality import inspect, sheet
from .render import NAMES, find, render
from .validate import load, validate


def doctor() -> int:
    ok = sys.version_info >= (3, 11)
    print(f"{'✓' if ok else '✗'} Python {sys.version.split()[0]}（需要 3.11+）")
    for var in NAMES:
        exe = find(var)
        if not exe:
            ok = False
            print(f"✗ {var}：找不到，請設定環境變數或加入 PATH")
            continue
        flag = "--version" if var == "GODOT_BIN" else "-version"
        lines = subprocess.run([exe, flag], capture_output=True, text=True, encoding="utf-8",
                               errors="replace").stdout.splitlines()
        ok &= bool(lines)
        print(f"{'✓' if lines else '✗'} {var}：{lines[0] if lines else '無法執行'}\n    {exe}")
        if var == "FFMPEG_BIN":
            enc = subprocess.run([exe, "-hide_banner", "-encoders"], capture_output=True, text=True,
                                 encoding="utf-8", errors="replace").stdout
            has = " libx264 " in enc
            ok &= has
            print(f"{'✓' if has else '✗'} libx264 編碼器")
    print(f"・磁碟剩餘 {shutil.disk_usage(ROOT).free / 1e9:.0f} GB")
    print("・渲染驅動 gl_compatibility（OpenGL 3.3），需要圖形桌面；實際顯示卡記在 build/<id>/*_godot.log")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    # Windows 主控台預設 cp950，印 ✓ 會直接炸掉
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="python -m tools.cli", description="動態漫畫製作工具")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor", help="檢查執行環境")
    p = sub.add_parser("validate", help="驗證 spec 與素材")
    p.add_argument("spec", type=Path)
    p = sub.add_parser("render", help="渲染成 MP4")
    p.add_argument("spec", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--frame-numbers", action="store_true", help="疊上幀號，檢查首尾偏移用")
    p = sub.add_parser("verify", help="檢驗成片並輸出接觸表")
    p.add_argument("video", type=Path)
    p.add_argument("--spec", type=Path, required=True)
    p.add_argument("--sample", help="接觸表抽哪些幀，如 0,35,45,89；預設每秒兩幀")
    a = ap.parse_args(argv)
    if a.cmd == "doctor":
        return doctor()

    try:
        spec = load(a.spec)
    except (OSError, ValueError) as e:
        print(f"✗ 讀不到 {a.spec}：{e}", file=sys.stderr)
        return 1
    if errs := validate(spec):
        print("\n".join(f"✗ {e}" for e in errs), file=sys.stderr)
        return 1
    total = sum(s["frames"] for s in spec["shots"])
    if a.cmd == "validate":
        print(f"✓ {a.spec}：{len(spec['shots'])} 個鏡頭、{total} 幀")
        return 0

    try:
        if a.cmd == "render":
            r = render(spec, a.spec, a.out.resolve(), a.frame_numbers)
            print(f"✓ {a.out}：{total} 幀，耗時 {r['total_s']} 秒")
            return 0
        picks = [int(n) for n in a.sample.split(",")] if a.sample else list(range(0, total, max(1, spec["fps"] // 2)))
        if any(not 0 <= n < total for n in picks):
            raise RuntimeError(f"抽幀必須在 0 到 {total - 1} 之間")
        if errs := inspect(a.video, spec):
            raise RuntimeError("\n".join(errs))
        out = BUILD / f"{a.video.stem}_sheet.png"
        sheet(a.video, out, picks)
        print(f"✓ {a.video} 通過檢驗\n接觸表：{out}")
        return 0
    except (OSError, RuntimeError, ValueError) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
