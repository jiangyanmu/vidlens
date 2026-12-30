# 工作規則

這個 repo 有兩套獨立工具。做動態漫畫（`tools/`、`engine/`、`episodes/`、`tests/`）時看下一節；其餘章節只適用於 vidlens 影片剪輯。回覆使用繁體中文與 Commit 規範兩邊都適用。

## 動態漫畫

- 先讀 `PROGRESS.md`，從第一個未通過的驗收項目繼續；規格在 `plan.md`。每完成一階段就更新 `PROGRESS.md`。
- `tools/` 只用標準庫，不 import `vidlens`。
- 改動後跑 `python -m unittest discover -s tests`，並實際看 `verify` 產生的接觸表。
- 動作只寫在 `engine/assets/actions/*.json`，不為個別人物寫程式或複製動作。
- `engine/assets/` 有 `.gdignore`：素材在執行期直接讀檔，不經 Godot 匯入。

## vidlens 影片剪輯

- 分析影片前，先確認 `workspace/<影片名>/video_index.md` 是否存在；不存在就執行 `uv run vidlens analyze <影片路徑>`。
- 只讀 `video_index.md` 理解內容。只有在逐字稿無法判斷畫面時，才開啟特定縮圖牆（`workspace/<影片名>/sheets/sheet_NN.jpg`），且一次最多一張。
- 不要直接讀取影片檔、`proxy.mp4`、`frames/` 或逐張截圖。
- 剪輯需求一律先產出 `workspace/<影片名>/edl/vN.json`，並用白話說明每段內容與理由，等使用者確認後才執行 render。
- 產出 EDL 後先跑 `uv run vidlens validate <EDL路徑>` 確認合法。
- 修改需求時建立新版本 EDL（v2、v3…），不覆蓋舊版。
- 不修改 `input/` 內任何檔案。
- 回覆使用繁體中文。

## 指令

```bash
uv run vidlens analyze input/demo.mp4           # 階段 A，已存在的結果會跳過
uv run vidlens analyze input/demo.mp4 --force   # 強制重跑
uv run vidlens validate workspace/demo/edl/v1.json
uv run vidlens preview  workspace/demo/edl/v1.json   # 低解析度預覽，不含背景音樂
uv run vidlens render   workspace/demo/edl/v1.json   # 正式輸出到 output/

# 自動產生 EDL 草稿（仍需人工／Claude 檢視調整）
uv run vidlens tighten    input/demo.mp4          # 去掉靜音與口頭禪
uv run vidlens highlights input/demo.mp4 -d 60    # 挑 60 秒精華候選

# TTS 旁白（edge-tts，需連網、免金鑰）
uv run vidlens narrate input/demo.mp4             # 首次會從 captions.ass 產生 narration.txt 草稿
uv run vidlens narrate input/demo.mp4 --force     # 改完 narration.txt 後重新合成
```

`tighten` / `highlights` 產出的是候選草稿，存成新版本 EDL。要調整就讀 `video_index.md` 後改成下一個版本，不要直接改草稿。

## EDL 格式

```json
{
  "source": "input/demo.mp4",
  "version": 1,
  "goal": "剪成 60 秒精華，保留產品介紹與價格",
  "output": { "resolution": "1080x1920", "fps": 30, "subtitles": true },
  "clips": [
    { "start": 12.4, "end": 25.0, "reason": "開場介紹產品" },
    { "start": 180.2, "end": 196.8, "reason": "說明價格" }
  ],
  "transitions": "crossfade_0.3s",
  "music": { "file": "input/bgm.mp3", "volume": 0.15, "fade_in": 0.5, "fade_out": 2.0 }
}
```

- `output`、`transitions`、`music` 全部可省略（省略則沿用原始解析度、不燒字幕、硬切、無配樂）。
- **多支影片合併**：在片段裡寫自己的 `"source"`，未寫的吃頂層 `source`。不同解析度／fps／取樣率會自動正規化成第一支來源（或 `output.resolution`）的規格，直橫轉換用 cover + crop 不變形。
- **背景音樂**：音樂短於成品會自動循環，長則截斷。`volume` 是相對原聲的倍率。
- `target_duration` 明寫成 `null` 代表「沒有目標長度」，驗證就不會去猜 `goal` 裡的秒數。
- 驗證規則：`start < end`、不超過該來源影片長度、同一來源的片段不重疊、來源與音樂檔存在、總長符合 `goal` 或 `target_duration`（±5%）。
- 不論是否燒字幕，都會另外輸出對時好的 `.srt`（多來源會各自取用對應影片的逐字稿）。

### `output` 的音訊與字幕欄位

| 欄位 | 說明 |
|---|---|
| `subtitles` | `true` = 燒自動逐字稿；給路徑 = 燒那個 `.srt` / `.ass` 字卡檔 |
| `audio_filter` | 直接傳給 ffmpeg 的原聲濾鏡字串，如 `highpass=f=80,afftdn=nr=12,loudnorm=I=-20` |
| `source_volume` | 原聲音量倍率，`0` = 全靜音。**套在 `audio_filter` 之後**，所以是最後說了算 |
| `voice` | 旁白音軌 `{file, volume}`，不循環、音量為主 |
| `music` | 背景音樂 `{file, volume, fade_in, fade_out}`，短於成品會循環 |

沒有對白的影片（空間巡禮、開箱）要的是**字卡**不是逐句字幕，用 `.ass` 才能控位置與淡入；`.srt` 只能給置底白字。搭配 `narrate` 就能把字卡念成旁白。

**字卡樣式不要用 `BorderStyle=3`（色塊）。** ASS 的色塊是逐行畫的，用 `\N` 換行且兩行寬度不同時會疊成階梯狀，半透明的話重疊處還會變更深。改用底部漸層壓暗（多層遞減透明度的矩形，邊界要整數精準接合）＋ Noto Sans TC 的字重對比。

**`Style:` 行的欄位順序很容易數錯**，寫完一定要驗：

```
Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, Italic,
BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
```

共 16 欄。少一欄就會整排位移，把 `MarginL=64` 餵進 `Outline`，畫面上會冒出巨大黑團塊、文字也跑掉。檢查 `Outline`/`Shadow` 該是個位數、`Alignment` 該是 1-9。

`workspace/<影片名>/` 底下只有 `captions.ass`、`narration.txt`、`edl/` 進版控（這些是手寫的），其餘分析結果都可以重跑。

## 模型位置

Whisper 與 Kokoro 的模型都下載到專案內的 `models/`（`vidlens/__init__.py` 把 `HF_HOME` 指過去），不會散進 `~/.cache/huggingface`。`models/` 不進版控。

## 參數

`config.yaml`：Whisper 模型與裝置、縮圖大小、靜音門檻、背景音樂預設、`auto`（口頭禪清單、padding、精華候選長度上下限）。

## Commit 規範

使用 Conventional Commits，subject 用英文，body 用英文條列說明「為什麼這樣改」而非「改了哪些檔案」。

```
<type>: <祈使句、小寫開頭、不加句號>

- 條列重點
- 條列重點

Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>
```

常用 type：`feat`（新功能）、`fix`（修 bug）、`refactor`（不改行為的重構）、`docs`、`test`、`chore`。

- 只有使用者明確要求時才 commit 或 push。
- 不要 `--no-verify`，也不要略過簽章。
