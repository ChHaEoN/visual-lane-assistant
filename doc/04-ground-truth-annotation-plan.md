# 04 — Ground-Truth Annotation Plan

狀態：規劃文件，尚未產生標註程式碼或標註資料。對應 doc/03 §1 MVP 0 輸出清單的最後一項。

## 1. 目的

為之後 MVP 1（lane detection、drivable-area segmentation、object detection）與 MVP 5（object tracking、risk-aware advisory）建立可離線驗證的標準答案，對應 doc/03 §6 Performance Metrics 中 Lane / Object 類別的 precision、recall、offset error 等指標。

MVP 0 本身不做任何辨識，這份計畫只處理「怎麼標、標什麼、存哪裡」，不涉及模型或演算法。

## 2. 前置依賴（已完成）

Ground truth 標註需要實際畫面，而非只有 metadata。`apps/sensor_recorder` 已新增 `--save-frames <dir>` 選項：

- 每個 `frame_validity=true` 的影格另存為 `<camera_id>_<frame_id 8 位補零>.jpg`
- CSV log 新增 `frame_file` 欄位，記錄對應檔名，讓標註可以透過 `frame_id` / `sensor_timestamp_utc` 與 log row 對回去
- 預設不開啟（需明確傳入 `--save-frames`），避免一般測試 timestamp 完整性時產生大量不必要的影像檔

## 3. 標註範圍（配合目前單相機 MVP 0 硬體）

現在只有一顆 C922、無 stereo、無 IMU、無手機，所以：

**現階段標：**
- Lane marking：車道線幾何（polyline），標記 solid / dashed、white / yellow
- Drivable area：目前行駛車道的可行駛區域（polygon）
- Object：前方車輛、行人、自行車、其他障礙物（bounding box）

**現階段不標（硬體或資料不支援，標了也無法驗證）：**
- 深度 / 3D 位置（需要 stereo，doc/03 MVP1 才有）
- Object-lane association、closing-distance（需要深度）
- 任何依賴 IMU 或 GNSS 的狀態（doc/03 MVP2、MVP3 才有這些 sensor）

這樣設計是為了讓現在錄的單相機素材，之後接上第二顆相機、IMU 時仍然可以重複利用（2D 標註不會因為之後加 sensor 而作廢）。

## 4. 影格取樣策略

不需要、也不應該標註每一幀。建議：

- 從 `sensor_recorder` log 中，依 `frame_validity=true` 的影格，每隔固定間隔取樣（例如每 10 幀取 1 幀，即約 3fps，可依實際 fps 調整）
- 額外手動挑選涵蓋 doc/03 §7 測試情境的片段（彎道、車道線不清楚、前車遮擋、逆光等），這些片段可以提高取樣密度
- 每次錄影先跑 `validate_timestamps.py` 確認 timestamp/frame 完整性，再從通過驗證的 log 中取樣，避免標到有 gap 或 invalid 的影格

## 5. 標註格式與 schema（草案）

每筆標註以 JSON 儲存，檔名與 frame 對應（例如 `cam0_00000120.json` 對應 `cam0_00000120.jpg`），內容：

```json
{
  "frame_id": 120,
  "camera_id": "cam0",
  "sensor_timestamp_utc": "2026-07-26T10:02:47.123Z",
  "image_file": "cam0_00000120.jpg",
  "image_width": 640,
  "image_height": 480,
  "lane_markings": [
    {"id": 0, "type": "solid", "color": "white", "points": [[x1, y1], [x2, y2], ...]}
  ],
  "drivable_area": {"points": [[x1, y1], ...]},
  "objects": [
    {"id": 0, "class": "vehicle", "bbox": [x, y, w, h], "occluded": false}
  ],
  "annotation_meta": {
    "annotator": "self",
    "annotated_at": "2026-07-27T...",
    "schema_version": "0.1"
  }
}
```

`frame_id` / `camera_id` / `sensor_timestamp_utc` 直接對回 sensor_recorder CSV log 的欄位，這是標註資料與原始 log 之間唯一的關聯鍵，不另外設計獨立的 ID 系統。

Class taxonomy 先給最小集合（lane: solid/dashed × white/yellow；object: vehicle/pedestrian/cyclist/unknown），之後 MVP1 實際選定模型後再擴充，避免現在假設不存在的類別。

## 6. 標註工具

個人 side project、單人標註，優先簡單、離線、免費：

- **推薦：[CVAT](https://github.com/opencv/cvat)（自架、開源）**— 支援 polyline（車道線）、polygon（drivable area）、bbox（object），可匯出成上述 schema 或標準格式（COCO / CVAT XML）再轉換。自架符合 doc/01 §5 IP 隔離原則（資料不上傳第三方雲端）。
- 備選：[labelme](https://github.com/wkentaro/labelme)，單機 Python 工具，無需架服務，但協作與批次管理較弱。個人單機標註量不大時可以先用這個，之後標註量變大或想要更好的 QA 流程再換 CVAT。

不在這個階段自己寫標註工具（doc/03 §4 偏好 9：不要過度工程化）。

## 7. 資料集存放

- 標註資料與原始影格**不進 git**（沿用 `apps/sensor_recorder/.gitignore` 對 `*.jpg` / `frames/` 的排除），只有這份 plan 文件與之後的 schema/工具程式碼進版控
- 本機目錄結構草案：
  ```
  datasets/
    <recording_id>/          # 例如 2026-07-26_office_test
      log.csv                 # sensor_recorder 輸出
      frames/                 # --save-frames 輸出
      annotations/             # 標註 JSON，檔名對應 frames/
  ```
- 不需要 DVC 或雲端資料集管理工具（現階段資料量小，且違反 doc/03 §4 偏好 9）。之後資料量變大再評估。

## 8. 驗收標準

- 每個標註 JSON 可用 schema 驗證通過（欄位齊全、bbox/point 座標落在影像範圍內）
- `frame_id` 在對應的 log.csv 中存在且 `frame_validity=true`
- 單人標註無 inter-annotator agreement 需求，但同一批次標註前後應對照 3~5 張抽查是否符合 taxonomy 定義（避免中途標準漂移）

## 9. 尚待使用者決定的事項

1. 標註工具：CVAT（自架）還是 labelme（單機）先開始？
2. 現在就用室內/測試素材開始標少量資料練流程，還是等之後有實際路測影片再標？
3. Class taxonomy 草案（§5）是否需要現在就擴充或調整？
