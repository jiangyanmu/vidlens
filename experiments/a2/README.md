# 《借春》A2 素材驗證

在儲存庫根目錄執行。沿用 V4-A 的本機工具、output/v4/plate.png、clean.mp4、fx.mp4、clean.csv 和 output/borrowed_spring_v3.mp4。首次執行僅看靜態檢查時，可在 render.ps1 後加 static，無需比較影片。腳本只重寫 output/a2 的檢查與渲染結果。

```powershell
powershell -NoProfile -File experiments/a2/render.ps1
python experiments/a2/verify.py
```

## 資料

assets/ref4.png 是新生成的三視圖。三張 RGBA 圖集收錄拆開補畫的服裝、身體、臉部、武器等，並未使用 V3 全身貼圖。atlas.png 左上整頭只供比對。actor.json 以 page、region 指定圖集及像素矩形，sourceSize 是原圖集大小。pivot 以圖集左上為原點，canvas 是骨架靜止時的樞紐座標，offset 是相對骨頭的位移。scale 和 angle 是貼圖初始縮放與角度，z 為疊放順序。view 45 表示這次的目標視角，其他視角未綁定。左右同款肢體重用貼圖，各自獨立控制。眼、眉各為一對，未增加表情演出。

每個 Sprite2D 四角都跟隨同一根骨頭，weights 為單骨權重 1，deform 為零。沒有多骨混合變形。A 原本是 Polygon2D 漸變權重，改用剛性分件以保留刺繡與劍的形狀，因此這不是只改美術的嚴格單變數實驗。原有 16 根骨頭不變，後臂補兩個定位骨以掛接前臂和手。站姿檢查後腿尺度補償 1.28 倍，極限圖縮小取景，這些設定均不進入正式揮劍。

## 審查

先看 parts、pose、bind、limit，再看 sheet。pair 左 A 右 A2，均為無特效。trio 由左至右為 V3、A、A2 的演出版。全部靜音。檢查程式驗證設定、影片解碼、每幀髖部和兩個腳部定位點，以及握點至劍尖距離。無法用這些數字評估膝蓋輪廓、手指接觸或表情自然度。
