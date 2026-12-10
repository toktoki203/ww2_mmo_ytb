# Hướng dẫn gộp dữ liệu Impressions, CTR % & A/B Testing từ YouTube Studio (10 giây/tuần)

Google không mở `Impressions`, `Impressions click-through rate (%)` và kết quả *Test & Compare* qua API công khai. Để báo cáo sáng Chủ Nhật có **100% chỉ số phễu (Hiển thị → CTR → 30s Hook → AVP → Đề xuất)**:

1. Tối Thứ 7 (hoặc sáng Chủ Nhật trước 08:00 VN), mở **YouTube Studio → Analytics → Advanced Mode (Chế độ nâng cao)**.
2. Chọn mốc thời gian **Last 28 days** (hoặc 7 days) → nhấn nút **Export current view (↓) → Comma-separated values (.csv)**.
3. Giải nén lấy file `Table data.csv`, đặt vào thư mục `analytics/studio_exports/` này (hoặc kéo thả trực tiếp vào chat với Antigravity).
4. *(Tùy chọn)* Ghi tỷ lệ % Watch Time Share của các bài test A/B vào `ab_results.json` theo mẫu `ab_results_template.json`.

Hệ thống `pipeline/youtube_weekly_audit.py` (và GitHub Actions lúc **08:00 sáng Chủ Nhật VN**) sẽ tự động đọc file `.csv` mới nhất (hỗ trợ cả tiếng Anh & tiếng Việt) và gộp với dữ liệu **Retention Curve + Traffic Source + AVD/AVP** từ YouTube Analytics API!
