# Visual Lane Guidance Assistant — 私人 side project

私人 side project，與雇主無關。只用公開資料、開源軟體、自購硬體、自行開發程式碼。

目前階段：MVP 0（單相機版）— Sensor Recorder + Replay
- 只有 1 顆 USB camera，尚無 stereo、IMU、手機
- 不做 lane detection / depth / 任何駕駛提示
- 每幀需有 sensor_timestamp、frame_id、frame_validity
- 沒有硬體同步時間戳，明確標記為系統時間
- 每次只完成一個可驗證任務，不要一次產生大量未測試程式碼

詳細規格見 docs/01-03。
