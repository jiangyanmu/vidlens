# 動態漫畫進度

規格見 [plan.md](plan.md)。最後更新：2027-01-01。

[《借春》第三版原始碼與技術說明](output/style_test/bob_portrait/acting/README.md) 記錄另一套獨立的 Godot 2.5D 實驗。它沒有使用 `engine/` 的骨架與動作規格，下表仍以原動態漫畫管線的驗收結果為準。

| 階段 | 狀態 |
|---|---|
| M0 環境 | 通過 |
| M1 最小影片 | 通過（工程樣片） |
| M2 美術與重用 | 未開始 |
| M3 完整樣片 | 未開始 |
| M4 批量測試 | 未開始 |

## 已驗證

- `validate` 會在渲染前擋下缺圖、錯骨架、時間越界、軌道衝突、未知欄位、重複 ID、缺定位點。
- `output/smoke.mp4`：1280 × 720、30 fps、90 幀、3 秒、H.264、無聲。
- 用 `--frame-numbers` 看過第 0、35、45、89 幀，幀號一致，沒有首尾偏移。
- 自動測試以像素差確認：眨眼時眼睛獨立變化，抬手時手臂大動而背景不動。
- 測試 20 項通過，舊的 `test_vidlens.py` 也通過。

耗時：渲染約 6 秒、編碼約 1 秒、總計約 7 秒。環境：Ryzen 7 7735HS、Radeon RX 7600S、Windows 11、Godot 4.8 stable、OpenGL Compatibility。

## 決定

- 與 vidlens 並存，兩邊互不依賴。
- 美術全程用程式繪製的 SVG。目前的人物與背景在 manifest 標為 `engineering_sample`。M2 看過角色圖再決定畫風是否過關。
- 動作存成 JSON 關鍵幀並逐幀取樣，沒有用計畫寫的 AnimationPlayer。Python 才能在渲染前驗證，也不會有自動播放與手動推進並存的問題。
- 素材在執行期讀檔，因此省略計畫裡的 `--import` 步驟。

## 尚未做

- 只有斜側面、面向右、一名人物；動作只有待機、抬手、眨眼。
- 沒有鏡頭快取、鏡頭關鍵幀、位置曲線、事件與特效（M3、M4）。
- 多鏡頭合併已寫好，但還沒用真正的多鏡頭 spec 測過。
- 1080p 尚未測試；視窗可能受螢幕大小限制，M3 開始前先確認。

## 下一步

M2：精修人物、做第二套外觀、新增側面行走與揮劍，並排輸出角色圖給使用者確認畫風。

## 借春 V4 獨立實驗
Phase 1 完成。分支 experiment/borrowed-spring-v4。V3 第 984–1086 幀僅肩腕有順序旋轉，髖膝無骨鏈。劍身大部採同一變換，不能據此認定已彎曲。engine 的 Skeleton2D 目前以 Sprite2D 掛點播放 JSON，無此鏡頭的權重與足部約束。A 測試分件蒙皮及雙段腿 IK，B 預計測十張姿勢原畫，C 預計投影 Skeleton3D。比較固定 103 幀、720p30，先看接地與握劍，再評估遮擋及素材成本。參考 https://docs.godotengine.org/en/stable/tutorials/animation/2d_skeletons.html 與 https://github.com/godotengine/godot/blob/master/scene/2d/polygon_2d.cpp 。

### Phase 2 ｜V4-A 首輪實測，尚未通過美術驗收

從 repo 根目錄執行 powershell -NoProfile -File experiments/v4/render.ps1。需要本機 Godot 4.8、FFmpeg、原 cast.png 與 output/v4/plate.png（請保留，output 未版控）。輸出同目錄 clean、fx、rig、compare MP4、sheet.png、關節 CSV。三版各 103 幀 720p30，對照左 V3 右 A，1920×540。整批含編碼 22.57 秒。沙箱有 Godot 日誌、憑證及快取權限提示，輸出幀數已核對。

actor.json 定義 836×470 座標、16 骨與輪廓，分件前四欄為主骨、次骨、混合中心、半寬。strike.json 分軌以幀號與角度取樣，hip 為位移和角度，step 為足部偏移。main.gd 使用雙段腿 IK、肘部限制、Polygon2D 權重、持劍手剛體與分軌衣髮。粒子按固定 302 偏移生成。CSV 量測全程後腳誤差小於 0.001 設計單位，前腳第 35 幀起同樣小於 0.001，握點至劍尖長度極差 0.000183。這些量測只驗證骨架位置。

沿用一張角色原圖，生成空景一張，工具呼叫約 31 秒，人工描點及調整未獨立計時。面貌一致，跨步可見，但原畫已為弓步，蓄力仍偏平。髮尾切邊、袖底與腰部缺圖，暫用深色襯底與重疊分件補縫。手與劍仍共用紋理，後臂簡化，身體旋轉只是平面角度，沒有完整遮擋重繪。簡化劍光與粒子未移植 V3 全部光影。現階段必須逐圖描點，尚無第二人物換皮測試，不適合直接量產。下一步補分層衣料、獨立手指與劍、驗證不同體型及足底像素。B、C 尚未執行。

### Phase 2.5 ｜A2 素材及靜態驗證

V4-A 已先推送 788e412。A2 保留舊檔，使用 experiments/a2/assets 下的新三視圖與三張透明圖集，未以 V3 人物作為貼圖。ImageGen 共 4 次參照圖生成（均為帶圖編輯，無另外的局部修圖呼叫）。生成工具合計約 153 秒。共 33 個圖層，單骨剛性權重。手工調整肩口、肘部搭接、腰封、腿長與層次。站立檢查單獨補償後腿透視，無法當作等比例對照。極限抬臂時衣袖翻折，手腕角度仍需調整。靜態圖見 output/a2 下 parts、pose、bind、limit。
