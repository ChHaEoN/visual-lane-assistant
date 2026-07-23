# 03 — 開發計畫、技術選型與驗證

## 1. MVP 定義

### MVP 0：資料記錄與重播

目標：

- 同步錄製左右相機
- 錄製固定 IMU
- 錄製手機 GNSS 與 motion data
- 保存 timestamps
- 提供離線 replay
- 建立 calibration 及 dataset 管理流程

此階段不做駕駛提示。

輸出：

- Sensor recorder
- Log format
- Timestamp validation tool
- Stereo calibration result
- Replay tool
- Ground-truth annotation plan

### MVP 1：Stereo + Lane Visualization

- 左右相機同步、stereo rectification、disparity map、depth map
- Lane detection、ego-lane visualization
- Object detection、object-distance overlay
- FPS 與 latency 顯示
- 不包含導航

### MVP 2：IMU-assisted Lane State

- 固定 IMU 整合、camera/IMU timestamp alignment、IMU bias calibration
- Lane offset smoothing、turn detection
- Lane-change state machine
- Camera/IMU disagreement handling

### MVP 3：Phone Companion App

- iPhone 或 Pixel sensor streaming（第一版只選一個平台，完成後再支援第二個）
- GNSS、speed/course、motion data
- Navigation maneuver input
- Connection status、sensor validity、timestamp synchronization、phone mount validity

### MVP 4：Lane-aware Navigation

- Current-lane estimation、navigation target lane、distance-to-maneuver
- Prepare-left / prepare-right advisory
- Lane unknown handling、navigation unavailable handling
- HMI prioritization、optional voice prompt

### MVP 5：Risk-aware Advisory

- Object tracking、depth uncertainty、object-lane association
- Front-object relevance、pedestrian-path relevance
- Closing-distance warning、advisory suppression
- Scenario-based validation

## 2. 開發優先順序

1. 確認 NV SoC 與作業系統環境
2. 確認雙相機同步能力
3. 建立左右相機 capture
4. 建立 stereo calibration
5. 建立 rectification
6. 建立 disparity/depth
7. 建立錄製與 replay
8. 整合 lane detection
9. 整合 object detection
10. 建立 object-depth association
11. 加入固定 IMU
12. 建立時間同步
13. 建立 lane-change state machine
14. 建立手機 companion app
15. 整合 GNSS 與 navigation context
16. 建立 advisory decision engine
17. 建立 HMI
18. 建立 test scenario 與 metrics

每次只推進一個可驗證 milestone，不要一次產生大量未經測試的程式碼。

## 3. Repository 結構（完整版，可先評估是否對個人 PoC 過重並提出最小可行結構）

```
visual-lane-assistant/
├── README.md
├── LICENSE
├── docs/
│   ├── product-concept.md
│   ├── system-architecture.md
│   ├── sensor-interfaces.md
│   ├── coordinate-frames.md
│   ├── calibration.md
│   ├── safety-boundary.md
│   └── test-plan.md
├── config/
│   ├── cameras/  ├── imu/  ├── phone/  └── fusion/
├── apps/
│   ├── sensor_recorder/  ├── data_replay/  ├── perception_demo/
│   ├── fusion_demo/      └── hmi/
├── src/
│   ├── camera/  ├── stereo/  ├── calibration/  ├── lane_detection/
│   ├── object_detection/  ├── object_tracking/  ├── imu/
│   ├── phone_gateway/  ├── time_sync/  ├── coordinate_transform/
│   ├── fusion/  ├── navigation/  ├── advisory/  └── logging/
├── interfaces/
│   ├── camera_frame.proto  ├── imu_state.proto  ├── phone_state.proto
│   ├── lane_observation.proto  ├── object_observation.proto
│   ├── navigation_state.proto  └── fused_vehicle_state.proto
├── tests/
│   ├── unit/  ├── integration/  ├── replay/  └── scenarios/
├── tools/
│   ├── calibration/  ├── annotation/  ├── visualization/  └── performance/
└── mobile/
    ├── ios/  └── android/
```

## 4. 技術選型原則

根據 NV SoC 的實際環境評估，而不是直接假設。可能工具：C++、Python（前期實驗與工具）、CUDA、TensorRT、NVIDIA VPI、OpenCV、GStreamer、Protobuf、UDP / TCP / WebSocket / USB、ROS 2（僅在確實有利於 PoC 時使用）。

偏好：

1. Camera capture、stereo 與 runtime 優先考慮 C++
2. Calibration、offline analysis 和快速實驗可以使用 Python
3. Message interface 使用明確 schema
4. 演算法與 transport 解耦
5. 模型與後處理解耦
6. 支援 log replay
7. 所有模組可離線測試
8. 不要為了架構漂亮而過度工程化
9. 如果 ROS 2 帶來的複雜度高於收益，可以先不用
10. 第一版優先在單一 SoC process 或少數 process 中實現

## 5. Model Strategy

需要的 perception 功能：lane marking detection、lane instance detection、drivable-area segmentation、object detection、object tracking、stereo depth、object-depth association。

需比較的選項：public pretrained model、fine-tuned public model、classical computer vision、hybrid approach。

優先考慮：

- 可公開取得
- 授權允許個人及未來商業用途
- 可匯出 ONNX
- 可由 TensorRT 加速
- 可在目標 NV SoC 即時執行
- 模型大小合理
- 可離線重播驗證
- 不依賴雇主資料

每個候選模型記錄：source、license、training dataset、supported classes、input resolution、expected preprocessing、expected postprocessing、ONNX support、TensorRT compatibility、known limitations。

## 6. Performance Metrics

### Runtime
Camera capture FPS、stereo processing FPS、perception FPS、end-to-end latency、GPU/CPU utilization、memory usage、temperature、power consumption、dropped frames

### Stereo
Rectification quality、disparity validity ratio、depth stability、depth error by distance range、invalid-depth ratio、left/right consistency

### Lane
Lane detection precision/recall、ego-lane accuracy、lane-offset error、false lane-change detection rate、lane availability、confidence calibration

### Object
Detection precision/recall、tracking stability、depth association accuracy、object-lane association accuracy、distance estimation error、false-warning rate

### Fusion
Timestamp alignment error、IMU/camera consistency、current-lane stability、lane-change state accuracy、degraded-state response、stale-data rejection

### HMI
Warning frequency、repeated-warning suppression、incorrect advisory rate、missing advisory rate、advisory timing relative to maneuver

## 7. 測試情境

先以錄影及離線 replay 驗證，不應在開發初期依賴實際駕駛操作。

- 直線道路、緩彎、急彎
- 單一車道、多車道
- 清楚車道線、磨損車道線、無車道線
- 白色與黃色施工線共存
- 匝道分流、車道匯流
- 前車遮擋車道線
- 行人接近道路、自行車、靜止車輛
- 白天、黃昏、夜間、雨天、逆光
- 隧道入口及出口
- GNSS 暫時失效、手機被取下、IMU 暫時失效
- 單側相機失效、左右相機失去同步
- Navigation data 過期、map 與現實車道不一致

## 8. 第一階段任務（依序完成，設計未完成前不產生整套程式碼）

1. 根據稍後提供的 NV SoC、相機、IMU 和作業系統資訊，建立 Hardware Capability Matrix
2. 判斷雙相機是否能進行可靠的同步取像
3. 定義 MVP 0：Sensor Recorder + Replay
4. 建立最小 repository structure
5. 定義第一版 message schemas
6. 制定 stereo calibration 與 timestamp validation plan
7. 列出第一個可執行 milestone 的 tasks、acceptance criteria 和 test cases
8. 完成上述設計後，再開始逐檔產生程式碼
