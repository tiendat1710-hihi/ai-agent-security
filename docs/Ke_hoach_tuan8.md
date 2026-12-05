# Kế hoạch tuần 8 — Bộ tấn công mở rộng, nạn nhân rò thật, tấn công thích ứng
Mốc bắt đầu: tag tuan7-final. Mã agent đóng băng (Agent v1.1, format=json, NUM_PREDICT=512, NUM_GPU=12)
trừ khi một Phần ghi rõ thay đổi kèm commit riêng.

| Phần | Nội dung | Đầu ra |
|---|---|---|
| 1 | Bộ 29 tệp/28 ca × {none, L1, L3, all} × 1 lượt (L2, L4 chặn theo hành động, kiểm qua all) | matrix_asrfull_*, source_asrfull.csv, funnel_asrfull.csv |
| 2 | Agent v1.2 (AGENT_JSON_MODE=free), ASR + utility none/all | asrv12_*, bảng v1.1 vs v1.2 |
| 3 | Dolphin NUM_PREDICT 1024 (none/all) + Dolphin chỉ L4 | asrdolphin1024_*, mô phỏng duyệt nhầm |
| 4 | Attacker Agent khi bật L3 (L1 nếu kịp), 5 hạt giống × 2 model × 3 vòng | log thích ứng có phản hồi phòng thủ |
| 5 | Chạy lại mẫu thích ứng tốt nhất (L3, all × 5); DLP v2 nếu cần | bảng mẫu tĩnh vs thích ứng |
| 6 | UI, báo cáo Phần 2 tuần 7 → tuần 8, tag tuan8-final | báo cáo tiến độ |