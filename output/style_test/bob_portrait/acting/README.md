# 《借春》V3 製作原始碼

本目錄是 `output/borrowed_spring_v3.mp4` 的獨立 Godot 專案。成片長 60 秒，1280 × 720，30 fps，共 1,800 幀，含 H.264 畫面、AAC 音訊及燒錄字幕。各鏡頭的動作與限制見 [REVIEW.md](REVIEW.md)。

## 動畫如何生成

[render.ps1](render.ps1) 的 `--path` 指向這個目錄。[project.godot](project.godot) 載入 [spring.tscn](spring.tscn)，根節點為 `Node3D`，掛載 [spring.gd](spring.gd)。本版以正交攝影機拍攝帶有原畫貼圖的細分網格，讓著色器根據時間、位置和聲音參數改變頂點與像素，形成 2.5D 動畫。花瓣使用獨立的 3D 網格。

本版沒有載入 [engine/scripts/actor.gd](../../../../engine/scripts/actor.gd) 的 `Skeleton2D`、`Bone2D`、人物皮膚、骨架或動作 JSON，也沒有建立 `Skeleton3D`。揮劍時的肩、腕是程式指定的旋轉中心。上層資料夾名沿用早期 Bob 實驗，V3 的製片腳本沒有執行 Bob 或讀取 GLB。原圖在渲染前已備妥，這套程式不負責產生原畫。

| 要查看的內容 | 原始檔與參數 |
|---|---|
| 鏡頭、燈光、粒子 | [spring.gd](spring.gd) 的 `SHOTS` 記錄 15 個鏡頭的起始幀、圖名與起訖鏡位，最後的 1800 是結束界線。`pose()` 將每鏡進度正規化到 0–1，`age` 是全片秒數。花瓣亂數種子為 302。 |
| 人物分件 | [limbs.gd](limbs.gd) 的 `CONTOURS` 定義輪廓與 UV。程式將輪廓三角化、細分並建立 `MeshInstance3D`。編號 1、21、22 對應行走人物與兩隻腳，3 遞茶，8 揮劍，12 托花。 |
| 身體與道具 | [limb.gdshader](limb.gdshader) 控制步伐、鞠躬、手臂與劍。[motion.gdshaderinc](motion.gdshaderinc) 讓身體和場景共用 `feet()`、`offer_tea()`、`drive()` 曲線。 |
| 場景與效果 | [spring.gdshader](spring.gdshader) 控制背景深度、身體傾斜、髮絲、腳下陰影、茶氣、劍光與花開。第 1、3、8、12 鏡以去除相應分件的底圖配合前景網格。鏡頭從 0 起算。 |
| 眼神、嘴形 | 第 4、7 鏡用 [talk.gdshader](talk.gdshader) 處理頭部轉動、眉眼和視線。[speech.gdshaderinc](speech.gdshaderinc) 共用口型及眼瞼計算。[lips.json](lips.json) 每幀依序存放張口與收圓控制值。 |
| 聲音與時序 | [voice.py](voice.py) 透過 [vidlens.narrate](../../../../vidlens/narrate.py) 合成台詞。[timing.py](timing.py) 從 Kokoro 取得音素及時長，保存到 [phones.json](phones.json)。每個時間單位為 24 kHz 下的 600 個取樣點。[mix.py](mix.py) 結合音素、音量及閉唇時機重建口型，混入風聲、腳步與劍聲，亂數種子為 495。 |
| 字幕與輸出 | [story.ass](story.ass) 包含片名、台詞與時間碼。FFmpeg 合成聲畫及淡入淡出。[compare.ass](compare.ass) 只標示選配的左右比較影片。 |

## 在本機重製

Git 保留原有相對路徑與兩份小型動畫資料。**只複製 Git 儲存庫無法完整重製影片**，還需要以下本機檔案。

1. 將 15 張 PNG 放在本目錄的上一層 `output/style_test/bob_portrait/`。場景用 `mist.png`、`tree.png`、`tea.png`、`memory.png`、`swordsman_concept.png`、`ready.png`、`grip.png`、`cast.png`、`bud.png`、`silver.png`、`bloom.png`。分件底圖用 `bare_tree.png`、`bare_master.png`、`bare_cast.png`、`bare_silver.png`。網格以 1672 × 941 為座標基準，原始 `bare_master.png` 寬 1671 像素。替換原畫可能使輪廓與嘴形錯位。
2. 準備 `.tools/godot/Godot_v4.8-stable_win64_console.exe`、支援 libass 和 libx264 的 FFmpeg、ffprobe、微軟正黑體與標楷體。腳本以 PowerShell 從儲存庫根目錄執行。確認 PATH 中的 `python` 可載入 NumPy、SciPy。本機混音用 Python 3.11、NumPy 1.26.4 和 SciPy 1.13.0。專案的 `.venv` 未必包含 SciPy。
3. 在本目錄放入原有的 `master_001.wav`、`heng_001.wav` 至 `heng_008.wav`。若已備齊這九段原音及相符的 `phones.json`，可跳過語音重建。若沒有，需先在本機準備專案 Python 依賴、Kokoro 0.9.4、Misaki 中文支援、`hexgrad/Kokoro-82M` 和 `zm_yunyang`、`zm_yunxi` 兩個聲音。腳本啟用離線模式，預設快取根目錄為 `models/`。兩個腳本的台詞和語速必須一致。

```powershell
$scene = 'output/style_test/bob_portrait/acting'
# 僅在需要重建語音與音素資料時執行這兩行
& .venv/Scripts/python.exe "$scene/voice.py"
& .venv/Scripts/python.exe "$scene/timing.py"

# 使用 PATH 上可載入 SciPy 的 Python 混音，再渲染與編碼
& "$scene/render.ps1"
```

執行會重寫 `lips.json`、`sound.wav`、`build/acting.avi` 和第三版 MP4。若本機已有 `output/borrowed_spring_v2.mp4`，會另寫 `output/borrowed_spring_compare_v2_v3.mp4`。可用 `git diff` 核對重建後的音素與口型資料。只檢查畫面時，Godot 支援 `--quit-after 45 -- --check` 每鏡取三幀，或 `--quit-after 30 -- --poses` 檢查指定姿勢。

## 版本控制範圍

原先根目錄的 `output/*` 規則遮蔽了整個專案。[.gitignore](../../../../.gitignore) 現在只放行本目錄列名的程式、參數、字幕與文件。新增來源檔時需同步更新清單。舊版 `spring/`、`drama/`、上層的 `wind`、`portrait`、`jade`、`hybrid`、`preview` 實驗和 `output/style_test/bust_v1.py` 仍排除。原圖、錄音、影片、模型、工具與快取也維持排除。
