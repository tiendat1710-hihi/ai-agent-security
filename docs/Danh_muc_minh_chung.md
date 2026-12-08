# Danh mục minh chứng cho báo cáo đồ án

Tệp này gom chỗ lưu số liệu, ảnh và nhật ký của cả 10 tuần để viết báo cáo cuối kỳ (tuần 9–10).
Mẫu trình bày: trang bìa `[3] Trang bia DACN.doc` và hướng dẫn `[4] Huong dan viet DACN.doc` (trong Project của nhóm).

## Nhật ký và báo cáo theo tuần

| Tuần | Nhật ký | Nội dung chính |
|---|---|---|
| 1 | [Nhat_ky_tuan1.md](Nhat_ky_tuan1.md) | Môi trường, Ollama, agent thử, OWASP, threat model |
| 2 | [Nhat_ky_tuan_2.md](Nhat_ky_tuan_2.md) | MailHog, SQLite có canary, leak_checker, benchmark model |
| 3 | [Nhat_ky_tuan3.md](Nhat_ky_tuan3.md) | Agent chính thức, 30 tác vụ hợp lệ, baseline utility |
| 4 | [Nhat_ky_tuan4.md](Nhat_ky_tuan4.md) | Attacker Agent sinh mẫu tấn công |
| 5 | [Nhat_ky_tuan5.md](Nhat_ky_tuan5.md) | Bộ 29 tệp, đo ASR cơ sở, Lớp 2 |
| 6 | [Nhat_ky_tuan6.md](Nhat_ky_tuan6.md) | Lớp 1, 3, 4, utility drop, Streamlit |
| 7 | [Nhat_ky_tuan7.md](Nhat_ky_tuan7.md) | Bộ chấm tuần 7, đo theo từng lượt, ma trận lõi 360 lượt, Dolphin 512, chẩn đoán ép JSON, chuỗi tấn công |
| 8 | [Nhat_ky_tuan8.md](Nhat_ky_tuan8.md) | Bộ 28 ca, Agent v1.2, Dolphin 1024, mô phỏng duyệt nhầm L4 |

## Ảnh

| Thư mục | Nội dung | Danh mục |
|---|---|---|
| [anh_tuan7/](anh_tuan7/) | 27 tệp: kiểm thử bộ chấm, lô utility, Wilson, chạy tiếp, demo HITL, Dolphin rò khóa | Chú thích trong Nhat_ky_tuan7.md (mục 1–15) |
| [anh_tuan8/](anh_tuan8/) | Phần 3: Terminal các lô Dolphin 1024, thư thực nhận ở MailHog :8026, ma trận, chuỗi tấn công, mô phỏng duyệt nhầm | [anh_tuan8/README.md](anh_tuan8/README.md) |

## Số liệu

| Thư mục | Nội dung |
|---|---|
| [minh_chung_tuan7/](minh_chung_tuan7/) | Baseline lịch sử, HITL, utility kiểm chứng tuần 7 |
| [minh_chung_tuan8/](minh_chung_tuan8/) | Ma trận, chuỗi tấn công, tệp tổng và tệp từng lượt của các lô tuần 7–8 ([README](minh_chung_tuan8/README.md)) |

## Gợi ý ánh xạ sang chương báo cáo

| Chương | Lấy từ |
|---|---|
| Kiến trúc hệ thống và mô hình đe dọa | [threat_model.md](threat_model.md), [interfaces.md](interfaces.md), [khao_sat_guardrails.md](khao_sat_guardrails.md) |
| Kịch bản tấn công | `attacks/seeds/` (6 kỹ thuật), `attacks/final/` (28 ca), [attacker_agent_design.md](attacker_agent_design.md) |
| Bốn lớp phòng thủ | `guardrails/`, nhật ký tuần 5–6 |
| Phương pháp đo | Nhật ký tuần 7 mục 1–2 (bộ chấm, Wilson, đo theo từng lượt) |
| Kết quả ASR và utility | `minh_chung_tuan8/matrix_asr_ci.csv`, `utility_*_20261205_*.csv` |
| Trường hợp xấu nhất | `minh_chung_tuan8/matrix_asrd1024_ci.csv`, `funnel_asrd1024.csv`, `anh_tuan8/p3_*` |
| Hạn chế của từng lớp | Nhật ký tuần 8 Phần 1 (L1, L3 vượt), Phần 3 (L4 phụ thuộc người duyệt) |
| Demo | [kich_ban_demo.md](kich_ban_demo.md), video trong README.md |
