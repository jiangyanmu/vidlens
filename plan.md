# vidlens — 用 Claude Code 分析並剪輯影片

> 先把影片「翻譯」成文字與少量縮圖，讓 Claude 讀索引而不是讀影片；再由 Claude 產生剪輯清單，人工確認後自動輸出成品。

---

## 1. 目標

- 讓不熟悉剪輯的使用者，只要用口語描述需求（例如「剪成 60 秒精華」），就能得到成品影片。
- 將影片理解的 token 成本與時間降到最低：Claude 只讀 `video_index.md`，不直接處理原始影片。
- 每次剪輯都有可審核、可重現的剪輯清單（EDL），改需求時只改清單、不重新分析。

## 2. 核心原則

1. **分析一次，重複使用**：每支影片只做一次前處理，結果快取在 `workspace/<影片名>/`。
2. **文字優先**：逐字稿 > 場景時間點 > 縮圖。能用文字判斷的，就不看圖。
3. **圖片要少、要小**：只取場景代表畫面，縮到寬 480px，並拼成縮圖牆。
4. **人審核再輸出**：Claude 只產出 EDL，使用者確認後才渲染。
5. **原始檔唯讀**：永遠不修改 `input/` 內的影片。

## 3. 技術選型

| 用途 | 工具 |
|---|---|
| 影片資訊、切割、合併、輸出 | FFmpeg / ffprobe |
| 語音轉文字 | faster-whisper（本機，支援中文） |
| 場景偵測 | PySceneDetect |
| 縮圖牆與時間標註 | Pillow |
| 靜音偵測 | FFmpeg `silencedetect` |
| CLI | Python 3.10+，`typer` |
| 設定檔 | `config.yaml` |

## 4. 專案結構

```
vidlens/
├── CLAUDE.md              # 給 Claude Code 的固定工作規則
├── plan.md                # 本文件
├── config.yaml            # 參數（Whisper 模型、縮圖大小、靜音門檻等）
├── requirements.txt
├── input/                 # 放原始影片（唯讀）
├── workspace/
│   └── <video_name>/
│       ├── meta.json          # ffprobe 結果
│       ├── proxy.mp4          # 低解析度代理檔（加速處理）
│       ├── transcript.srt     # 帶時間碼逐字稿
│       ├── transcript.json    # 逐字稿結構化版本
│       ├── scenes.json        # 場景起訖時間
│       ├── silence.json       # 靜音段
│       ├── sheets/            # 縮圖牆（每張 4x4）
│       ├── video_index.md     # ★ Claude 唯一需要讀的檔案
│       └── edl/               # 剪輯清單，如 v1.json、v2.json
├── output/                # 成品影片
└── vidlens/
    ├── cli.py
    ├── probe.py
    ├── proxy.py
    ├── transcribe.py
    ├── scenes.py
    ├── silence.py
    ├── sheets.py
    ├── index_builder.py
    ├── edl.py             # EDL 格式定義與驗證
    └── render.py
```

## 5. 處理流程

### 階段 A：分析（每支影片一次）

1. **probe**：用 ffprobe 取得長度、解析度、fps、音軌資訊 → `meta.json`
2. **proxy**：轉出 480p 低碼率代理檔，後續分析都用它，加快速度。
3. **transcribe**：faster-whisper 產生 `transcript.srt` 與 `transcript.json`（含每句起訖時間）。
4. **scenes**：PySceneDetect `ContentDetector` 偵測換鏡頭 → `scenes.json`；每個場景取中間一格為代表畫面。
5. **silence**：`ffmpeg -i proxy.mp4 -af silencedetect=noise=-35dB:d=0.8 -f null -` 解析輸出 → `silence.json`
6. **sheets**：代表畫面縮到寬 480px，每 16 張拼成一張 4x4 縮圖牆，每格左上角標註時間碼與場景編號。
7. **index**：彙整成 `video_index.md`（格式見第 6 節）。

### 階段 B：規劃剪輯（可重複多次）

1. 使用者用口語描述需求。
2. Claude 讀 `video_index.md`，必要時才看指定的縮圖牆。
3. Claude 產出 `edl/vN.json`，並用白話列出每段保留內容與理由。
4. 使用者確認或提出修改，Claude 更新為新版本（不覆蓋舊版）。

### 階段 C：輸出

1. `render.py` 依 EDL 從**原始檔**切出片段（重新編碼以確保切點準確，而非 `-c copy`）。
2. 合併片段、套用轉場與字幕（選用）。
3. 輸出至 `output/<影片名>_<edl版本>.mp4`，並產生對應的 `.srt` 字幕。

## 6. `video_index.md` 格式

```markdown
# <影片名>
- 長度：00:12:34 ｜ 解析度：1920x1080 ｜ fps：30
- 場景數：42 ｜ 靜音段總長：01:05
- 縮圖牆：sheets/sheet_01.jpg（場景 1–16）、sheet_02.jpg（17–32）…

## 場景與逐字稿
| # | 起 | 迄 | 逐字稿摘錄 | 備註 |
|---|---|---|---|---|
| 1 | 00:00.0 | 00:08.4 | 大家好，今天要介紹… | |
| 2 | 00:08.4 | 00:15.2 | （無語音） | 靜音 6.1s |

## 完整逐字稿
[00:00.0 → 00:03.2] 大家好，今天要介紹…
```

## 7. EDL 格式（`edl/vN.json`）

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
  "transitions": "crossfade_0.3s"
}
```

驗證規則：`start < end`、不超過影片長度、片段不重疊、總長符合需求（允許 ±5%）。

## 8. CLI 設計

```bash
vidlens analyze input/demo.mp4          # 執行階段 A 全部步驟（已存在的結果會跳過）
vidlens analyze input/demo.mp4 --force  # 強制重跑
vidlens validate workspace/demo/edl/v1.json
vidlens render workspace/demo/edl/v1.json
vidlens preview workspace/demo/edl/v1.json   # 輸出低解析度預覽，快速確認
```

## 9. CLAUDE.md 內容（放在專案根目錄）

```markdown
# vidlens 工作規則
- 分析影片前，先確認 workspace/<影片名>/video_index.md 是否存在；不存在就執行 `vidlens analyze`。
- 只讀 video_index.md 理解內容。只有在逐字稿無法判斷畫面時，才開啟特定縮圖牆，且一次最多一張。
- 不要直接讀取影片檔、proxy.mp4 或逐張截圖。
- 剪輯需求一律先產出 edl/vN.json，並用白話說明每段內容，等使用者確認後才執行 render。
- 修改需求時建立新版本 EDL，不覆蓋舊版。
- 不修改 input/ 內任何檔案。
- 回覆使用繁體中文。
```

## 10. 開發里程碑

- **M1 基礎分析**：probe、proxy、transcribe、`video_index.md`（僅逐字稿）。可用一支 5 分鐘影片測試。
- **M2 視覺資訊**：scenes、sheets、silence，併入索引。
- **M3 剪輯輸出**：EDL 格式、驗證、render、preview。
- **M4 體驗優化**：字幕燒錄、直式（9:16）輸出、背景音樂、多支影片合併。
- **M5（選用）**：自動去除靜音與口頭禪（「嗯」「那個」）、自動產生精華候選清單。

## 11. Token 預算參考

- 10 分鐘談話影片的逐字稿：約數千 token（純文字，最划算）。
- 一張 4x4、寬 1920px 級的縮圖牆：約 1,000–2,000 token，涵蓋 16 個場景。
- 目標：一般分析請求控制在逐字稿 + 至多 2 張縮圖牆以內。

## 12. 待決定事項

- Whisper 模型大小（`small` 較快、`medium` 中文較準），視電腦效能決定。
- 是否有 GPU（影響轉錄速度）。
- 主要輸出平台（YouTube 橫式／Reels、Shorts 直式），決定預設解析度。
