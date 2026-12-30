# vidlens

這個 repo 有兩套互相獨立的工具：

- **vidlens**（`vidlens/`）：分析與剪輯既有影片，說明如下。
- **動態漫畫**（`tools/`、`engine/`、`episodes/`）：用 JSON 控制骨架人物，從零產生動畫，見[文末](#動態漫畫)。

把影片「翻譯」成文字與少量縮圖，讓 Claude 讀索引而不是讀影片；再由 Claude 產生剪輯清單（EDL），人工確認後自動輸出成品。

## 前置需求

- [uv](https://docs.astral.sh/uv/)
- FFmpeg / ffprobe 在 PATH 上

## 安裝

```bash
uv sync
```

第一次執行會自動下載模型到專案內的 `models/`（不進全域的 `~/.cache/huggingface`）：

| 模型 | 大小 | 用途 |
|---|---|---|
| faster-whisper small | 約 460 MB | 逐字稿 |
| Kokoro-82M | 約 315 MB | TTS 旁白 |

`models/` 已在 `.gitignore`；要換位置就自己設 `HF_HOME` 環境變數，程式只在沒設定時才指向專案內。

## 使用

```bash
# 1. 把影片放進 input/，然後分析（已存在的結果會跳過，--force 可強制重跑）
uv run vidlens analyze input/demo.mp4

# 2. 在 Claude Code 裡說需求，例如「剪成 60 秒精華」
#    Claude 會讀 workspace/demo/video_index.md 並產出 workspace/demo/edl/v1.json

# 3. 檢查與預覽
uv run vidlens validate workspace/demo/edl/v1.json
uv run vidlens preview  workspace/demo/edl/v1.json

# 4. 正式輸出到 output/
uv run vidlens render   workspace/demo/edl/v1.json
```

### 自動產生 EDL 草稿

```bash
uv run vidlens tighten    input/demo.mp4        # 去掉靜音與口頭禪
uv run vidlens highlights input/demo.mp4 -d 60  # 挑 60 秒精華候選
```

兩者都只是先幫你挑一輪，產出的是普通 EDL，再交給 Claude 或自己調整。

### TTS 旁白

```bash
uv run vidlens narrate input/demo.mp4          # 從 captions.ass 產生 narration.txt 草稿並合成
uv run vidlens narrate input/demo.mp4 --force  # 改完台詞後重新合成
```

用 edge-tts（免金鑰，需連網），語音與語速在 `config.yaml` 的 `narrate` 區塊。
台詞念太長蓋到下一句時會列出警告，調 `--rate +15%` 或把台詞縮短。

### 進階

- **多支影片合併**：在片段裡各自指定 `"source"`，不同解析度／fps／取樣率會自動正規化。
- **背景音樂**：EDL 加 `"music": {"file": "input/bgm.mp3", "volume": 0.15}`，短於成品會自動循環。
- **直式輸出**：`"output": {"resolution": "1080x1920"}`，用 cover + crop 不變形。
- **燒字幕／字卡**：`"output": {"subtitles": true}` 燒自動逐字稿，或給 `.ass` 路徑燒自製字卡。不燒也一定會輸出對時好的 `.srt`。
- **旁白**：`"output": {"voice": {"file": "workspace/demo/narration.mp3"}}`。
- **原聲處理**：`"output": {"audio_filter": "highpass=f=80,afftdn=nr=12,loudnorm=I=-20", "source_volume": 0.15}`。

EDL 格式與工作規則見 [CLAUDE.md](CLAUDE.md)；參數（Whisper 模型、縮圖大小、靜音門檻等）見 `config.yaml`。

## 測試

```bash
uv run python test_vidlens.py
```

## 動態漫畫

規格見 [plan.md](plan.md)，目前進度見 [PROGRESS.md](PROGRESS.md)。只用 Python 3.11+ 標準庫，不需要 `uv sync`。

需要 FFmpeg（含 libx264）和 [Godot 4.8 標準版](https://godotengine.org/download/)。Godot 依序從環境變數 `GODOT_BIN`、PATH、`.tools/godot/*console.exe` 尋找；最簡單的做法是把官方 zip 解壓到 `.tools/godot/`。

```bash
python -m tools.cli doctor
python -m unittest discover -s tests
python -m tools.cli validate episodes/smoke.json
python -m tools.cli render episodes/smoke.json --out output/smoke.mp4
python -m tools.cli verify output/smoke.mp4 --spec episodes/smoke.json --sample 0,35,45,89
```

- `render --frame-numbers` 會疊上幀號，用來檢查首尾有沒有偏移。
- 渲染時會短暫跳出 Godot 視窗，不要關掉它。
- 紀錄與耗時在 `build/<id>/`，接觸表在 `build/<影片名>_sheet.png`。

### 換圖

人物分件在 `engine/assets/characters/<id>/`，一個部件一個 SVG 或 PNG。`manifest.json` 的 `parts` 由後往前排列圖層。
所有分件共用同一張畫布（`canvas`：左上角 x、y、寬、高，原點是雙腳中點），照原位置畫就會自動對齊骨架，不必填樞紐點。PNG 請以畫布的 1 倍尺寸輸出。
