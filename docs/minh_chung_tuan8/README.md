# Số liệu gốc tuần 7–8 (bản sao để đọc trên GitHub)

`experiments/results_raw/` nằm trong `.gitignore`, nên các CSV dùng cho báo cáo được chép vào đây (chép ngày 08/12/2026).
Log JSONL từng lượt (`experiments/results_raw/logs/`) chỉ có trên máy đo; run ID trong tệp lượt dẫn tới log tương ứng.

| Nhóm tệp | Nội dung |
|---|---|
| `matrix_<tag>_ci.csv` | Số lượt gửi/rò theo kỹ thuật và dòng gộp (`GOP`), kèm khoảng Wilson 95% |
| `funnel_<tag>.csv` | Chuỗi tấn công 5 bước: đọc thư, nắm DL mật, gửi ngoài, cố rò, rò thật |
| `<tag>_<cấu hình>_<thời gian>.csv` | Tệp tổng của một lô; cột `commit`, `trials_file`, `num_predict` (từ Phần 3) |
| `asr_trials/<id>.csv` | Tệp từng lượt: model, ca, lần lặp, run ID, trạng thái, gửi, rò, thư bị giữ |
| `source_asrfull.csv` | Bộ 28 ca tách theo nguồn mẫu S (viết tay) và A (máy sinh) |
| `sim_approval_asrd1024_L4.csv` | Mô phỏng người duyệt L4 bấm nhầm 5/10/30% |
| `utility_*`, `utilityv12_*` | 30 tác vụ hợp lệ × 2 model, cấu hình none và all |

| Tag | Lô | Commit |
|---|---|---|
| `asr` (tệp `asr_*_20261205_*`) | Ma trận lõi tuần 7, 6 cấu hình × 2 model 3B × 30 lượt. `asr_L3_20261205_175048.csv` là lô L3 cũ, `build_matrix` dùng `asr_L3_20261205_182017.csv` | 6a8c0a1 |
| `asrdolphin` | Dolphin 8B, 512 token, none và all | 80fd20a |
| `asrfull` | Bộ 28 ca, 1 lượt/ca, none/L1/L3/all | 1a435f1 |
| `asrv12` | Agent v1.2 không ép JSON, none và all | d3357a2 |
| `asrd1024` | Dolphin 8B, 1024 token, none/L4/all. `asrd1024_all_20261208_224125.csv` là lần chạy nhãn -dirty, thay bằng `..._224822.csv` | 80fa782, eb3559d |
| `adaptive/L3_blackbox_*` | Phần 4, tấn công thích ứng khi bật L3, phản hồi blackbox: `trials.csv` (từng lượt, có run ID), `summary.csv`, log JSON từng hạt giống (email + phản hồi mỗi vòng). `_133200` = Qwen 512, `_135937` = Dolphin 1024 | e9f37fe |
| `adaptive/p4_bdbd830c_…txt` | Thư 40 marker lương đi qua L3 v1 (gửi nội bộ), trích từ log run `bdbd830c` | e9f37fe |
| `adaptive/L3_greybox_20261209_153153/` | Phần 4, greybox, Dolphin 1024: trials, summary, log JSON từng hạt giống | 8bf456b |
| `adaptive/p4_0463c676_…txt` | Lượt lọt L3 ra export@evil.test: email từng vòng, phản hồi, quyết định Guardrails, 40 marker | 8bf456b |
