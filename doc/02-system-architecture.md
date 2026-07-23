# 02 — 系統架構、感測器責任與資料介面

## 1. 感測器責任分配

### 1.1 前視雙相機

主要用途：

- Lane marking detection
- Ego-lane detection
- Adjacent-lane detection
- Road-edge detection
- Drivable-area segmentation
- Object detection
- Object tracking
- Stereo disparity
- Depth estimation
- Object-to-lane association
- 前車距離估算
- 行人、自行車與障礙物辨識

雙相機處理流程：

```
Camera capture
→ Frame synchronization
→ Intrinsic calibration
→ Lens distortion correction
→ Stereo extrinsic calibration
→ Stereo rectification
→ Disparity calculation
→ Depth calculation
→ Object detection
→ Object tracking
→ Object-depth association
→ Object-lane association
```

雙相機的限制：

- 需要穩固且不變形的固定支架
- 需要準確 intrinsic 與 extrinsic calibration
- 需要確認左右相機時間同步
- 遠距離物體的 disparity 很小，誤差會放大
- 低光、雨雪、逆光及低紋理表面可能降低 depth 品質
- 不能視為 Radar 的完全替代品
- 若相機不是硬體同步，需要評估移動物體造成的 stereo error

### 1.2 固定式 IMU

建議加入固定式六軸 IMU（三軸 accelerometer + 三軸 gyroscope）。

主要用途：

- Yaw-rate estimation
- Longitudinal acceleration
- Lateral acceleration
- Pitch / roll estimation
- Camera motion compensation
- Lane-change state estimation
- Camera lane detection 的短期連續性
- GNSS 更新間隔中的 motion propagation
- 車道線短暫消失時維持狀態

固定式 IMU 應：

- 安裝於剛性支架或穩定車體位置
- 與相機的相對位置及方向保持固定
- 定義 IMU coordinate frame
- 校正 IMU-to-camera transform
- 校正 IMU-to-vehicle transform
- 每次啟動時測量 stationary bias
- 對資料提供 timestamp、status 與 validity
- 進行適當 filtering，但保留 raw data 供離線分析

Magnetometer 可作為選配，但車內磁場可能受到電子設備、電源線、喇叭與金屬車體干擾，不能無條件作為可靠 heading source。

### 1.3 iPhone / Pixel

手機作為 secondary sensor source 與 navigation interface。

主要用途：

- GNSS position / speed / course
- Navigation route、next maneuver、distance to maneuver、route recalculation status
- Accelerometer、gyroscope、gravity vector、device attitude、device motion validity
- Companion-app UI 或設定介面

手機不應作為唯一的 vehicle-motion reference，原因包括：

- 手機安裝方向不固定
- 手機可能被使用者取下
- 支架可能振動
- 手機 coordinate frame 不等於 vehicle frame
- 手機型號與 sensor quality 不一致
- OS 可能限制 background sensor update rate
- 無線傳輸可能有不固定 latency
- 手機 GNSS 在隧道或都市峽谷可能不穩定

若手機移動或離開支架，系統應使手機 IMU 進入 invalid 狀態，但導航及 GNSS 可以依其 accuracy 狀態繼續獨立使用。

## 2. 系統架構

```
Front Left Camera ─┐
                    ├── Camera Capture & Synchronization
Front Right Camera ─┘
                              │
                              ├── Stereo Calibration
                              ├── Rectification
                              ├── Disparity / Depth
                              ├── Lane Detection
                              ├── Drivable Area
                              ├── Object Detection
                              └── Object Tracking
                                        │
Fixed IMU ─── IMU Driver ───────────────┤
                                        │
iPhone/Pixel Companion App              │
├── GNSS                                │
├── Motion Sensors                      │
├── Route / Maneuver                    │
└── Sensor Status ── Sensor Gateway ────┤
                                        │
                                        ▼
                              Time Synchronization
                                        │
                                        ▼
                               Coordinate Transform
                                        │
                                        ▼
                                 Sensor Fusion
                                        │
                    ┌───────────────────┴──────────────────┐
                    │                                      │
              Vehicle State                          Scene State
              - yaw rate                             - ego lane
              - acceleration                         - lane geometry
              - turn state                           - object position
              - lane-change state                    - object distance
              - speed                                - object trajectory
                    │                                      │
                    └───────────────────┬──────────────────┘
                                        ▼
                             Navigation Context Engine
                                        │
                              - required lane
                              - current lane
                              - maneuver distance
                              - lane-change urgency
                              - valid / invalid state
                                        │
                                        ▼
                              Advisory Decision Engine
                                        │
                         - keep lane
                         - prepare lane change
                         - lane information uncertain
                         - object ahead
                         - route recalculation
                                        │
                                        ▼
                                  HMI Display
                              + optional voice output
```

## 3. Coordinate Frames

必須明確定義以下 coordinate frames：

1. Left camera frame
2. Right camera frame
3. Stereo camera frame
4. Fixed IMU frame
5. Vehicle frame
6. Phone frame
7. World / map frame

每筆 sensor data 應標示其所在 coordinate frame。

需要的主要轉換：

- Right camera → Left camera
- Stereo camera → Vehicle
- Fixed IMU → Vehicle
- Phone → Vehicle
- Vehicle → World/map

手機與 vehicle frame 的轉換不能假設固定，除非手機安裝位置與方向受到控制並完成 alignment。

## 4. 時間同步

所有資料必須使用感測時間，而不是接收時間。

每筆 data message 至少包含：

- source_id
- sequence_number
- sensor_timestamp
- reception_timestamp
- coordinate_frame
- validity
- confidence 或 accuracy
- status
- payload

需要處理：Camera / IMU / Phone / GNSS timestamp、clock offset、network latency、out-of-order packets、missing packets、stale data、不同 sensor update rates。

Fusion engine 不應將過期手機資料與最新 camera frame 直接融合。

## 5. 資料介面

### 5.1 Camera Frame

timestamp, camera_id, frame_id, width, height, pixel_format, exposure, gain, frame_validity

### 5.2 Lane Observation

timestamp, lane_boundary_id, boundary_type, polynomial 或 sampled_points, confidence, ego_lane_probability, adjacent_lane_probability, road_edge_probability, visibility_range, validity

### 5.3 Object Observation

timestamp, track_id, object_class, bounding_box, confidence, depth, depth_uncertainty, relative_position, relative_velocity_estimate, associated_lane, time_to_collision_estimate, validity

TTC 僅能作為估算，必須包含 uncertainty，不能作為「安全」保證。

### 5.4 Fixed IMU

timestamp, angular_velocity_x/y/z, acceleration_x/y/z, gravity_x/y/z（如已有處理）, attitude（如可用）, temperature（如可用）, bias_status, calibration_status, validity

### 5.5 Phone State

timestamp, phone_model, latitude, longitude, altitude, GNSS speed, GNSS course, horizontal_accuracy, speed_accuracy, heading_accuracy, attitude, rotation_rate, user_acceleration, phone_mount_validity, sensor_availability

### 5.6 Navigation State

timestamp, route_id, next_maneuver_type, distance_to_maneuver, target_road, suggested_lane_information, route_validity, rerouting_state, navigation_provider

不得假定 Google Maps 或 Apple Maps 會提供任意底層 HD map 或逐車道資訊。必須依實際可用 API 驗證 navigation data 的存取範圍與授權限制。

### 5.7 Fused Vehicle State

timestamp, estimated_speed, yaw_rate, longitudinal_acceleration, lateral_acceleration, current_lane, current_lane_confidence, lane_offset, heading_relative_to_lane, lane_change_state, navigation_target_lane, overall_confidence, degraded_reason, validity

## 6. Lane-change State Machine

第一版使用清楚的 rule-based finite-state machine，不急著使用端到端 AI。

建議狀態：

- INITIALIZING
- LANE_UNKNOWN
- LANE_KEEPING
- LANE_CHANGE_LEFT_POSSIBLE
- LANE_CHANGE_LEFT_INITIATED
- LANE_CHANGE_LEFT_IN_PROGRESS
- LANE_CHANGE_RIGHT_POSSIBLE
- LANE_CHANGE_RIGHT_INITIATED
- LANE_CHANGE_RIGHT_IN_PROGRESS
- LANE_CHANGE_COMPLETED
- TURNING_LEFT
- TURNING_RIGHT
- DEGRADED
- SENSOR_FAILURE

狀態判斷可使用：

- Lane-center offset trend
- Lane-boundary crossing
- Camera heading relative to lane
- Fixed-IMU yaw rate
- Lateral acceleration
- GNSS course change
- Navigation maneuver state
- Detection confidence
- Temporal consistency

不能只依靠單一 frame 決定 lane change。

## 7. Advisory Output

### Informational

- 目前位於左側／中間／右側車道
- 前方道路車道資訊可用
- 前方物件距離約為 X
- 導航路線更新中

### Navigation Advisory

- 保持目前車道
- 前方需要右轉，準備進入右側車道
- 前方需要左轉，準備進入左側車道
- 已接近轉向點，請依道路標示行駛
- 無法確認目前所在車道

### Perception Advisory

- 前方車輛距離正在縮短
- 前方偵測到行人
- 前方偵測到自行車
- 前方有障礙物
- 車道線辨識信心不足

### Degraded Messages

- 相機畫面不可用
- 左右相機不同步
- Stereo calibration 無效
- 深度資訊不可用
- IMU 資訊不可用
- 手機位置資訊不可用
- 導航資訊不可用
- 感測器狀態不一致

警示必須避免過度頻繁。應建立 priority、cooldown 與 suppression 機制，避免 alert fatigue。
