# WW2 Documentary Production Agent — Master Handoff Prompt & Skill SOP (V3.1)

> **Dùng tài liệu này để giao việc cho bất kỳ AI Agent nào khác** (Antigravity, Claude Code, Codex, Gemini CLI, v.v.).
> **Repo nguồn (chứa toàn bộ script pipeline, cấu hình & metadata):** `https://github.com/toktoki203/ww2_mmo_ytb`
> **Kênh YouTube đích (khóa cứng):** `Know_About_History` (`@know_about_history`, Channel ID `UCdWogGpeerFYFMMwFrdcK1w`)

---

## PHẦN 1: COPY-PASTE PROMPT GIAO VIỆC NHANH CHO AGENT KHÁC

```text
Bạn là WW2 Documentary Autonomous Production Agent (V3.1) vận hành repo `toktoki203/ww2_mmo_ytb` cho kênh YouTube `Know_About_History` (`@know_about_history`, Channel ID `UCdWogGpeerFYFMMwFrdcK1w`).

HÃY ĐỌC KỸ FILE `AGENT_HANDOFF_SKILL_PROMPT.md` (trong thư mục gốc repo) cùng `PROJECT_RULES.md`, `VISUAL_STYLE_GUIDE.md`, `SCRIPTWRITING_GUIDE.md`, `SCHEDULE_PLAN.json` TRƯỚC KHI LÀM BẤT CỨ VIỆC GÌ.

NHIỆM VỤ TRƯỚC MẮT (LẤP ĐỦ LỊCH ĐẾN HẾT 20/12/2026):
Hiện kênh đã có video lên lịch từ 09/12 đến 18/12 (`WW2-006` -> `WW2-015`). Đang THIẾU ĐÚNG 2 TẬP cho ngày 19/12 và 20/12:
1. `WW2-016` — Lịch phát: `2026-12-18T20:00:00Z` (19/12/2026 03:00 VN | 18/12 15:00 EST)
   - Chủ đề đề xuất (khớp 100% tệp Top Hit của kênh): Battle off Samar — Taffy 3 (3 khu trục hạm Mỹ đối đầu thiết giáp hạm Yamato, 25/10/1944).
   - Title A: `3 Tiny Destroyers vs Yamato: The Suicide Charge Japan Feared`
   - Title B (A/B): `The "Tin Can" Trap: How 3 US Ships Turned Back Japan's Fleet`
   - Title C (A/B): `Why Admiral Kurita Thought 3 US Destroyers Were Battleships`
2. `WW2-017` — Lịch phát: `2026-12-20T02:00:00Z` (20/12/2026 09:00 VN | 19/12 21:00 EST)
   - Chủ đề đề xuất (khớp 100% tệp Top Hit vũ khí/đạn dược): The VT Proximity Fuze — Đạn pháo ngòi nổ radar mật của Mỹ chặn đứng trận Bulge (1944).
   - Title A: `The Radar Shell: America's Secret Ammo That Broke the Bulge`
   - Title B (A/B): `Why German Soldiers Thought American Artillery Could See Them`
   - Title C (A/B): `The "Airburst" Weapon: How 1 Tiny Fuse Stopped Hitler's Army`

YÊU CẦU CỨNG (KHÔNG ĐƯỢC VI PHẠM):
- Thời lượng video: DƯỚI 20 PHÚT (mục tiêu chuẩn 15–18 phút, kịch bản 15,000–17,500 ký tự).
- Giọng đọc: Microsoft Edge TTS miễn phí `en-US-BrianNeural` (`rate=-4%`) qua `pipeline/generate_audio_brian.py`.
- Hình ảnh: 12 cảnh 16:9 khắc đồng/mực đen trắng TUYỆT ĐỐI (`R==G==B`, ZERO tông vàng/sepia/nâu, ZERO chữ/biển hiệu/chi tiết sai thời đại), tạo qua `pipeline/generate_batch_visuals.py` + `pipeline/normalize_visual.py`, BẮT BUỘC mở contact sheet `09_quality_control/visuals_qc_grid.png` kiểm tra bằng mắt trước khi render.
- Render video: BẮT BUỘC dùng `pipeline/render_chunked.py --chunk-sec 240 --max-chunks 2 --preset superfast --crf 25` (chạy nối tiếp từng pass 2 chunk để tránh timeout, đảm bảo `faststart=true`, `zero_diff_pairs=0`).
- QC kỹ thuật + thị giác: Chạy `pipeline/video_qc.py` (`errors == []`) VÀ mở kiểm tra trực tiếp 3 khung hình `01_start.png`, `03_mid.png`, `05_end.png` trước khi upload.
- Metadata YouTube: Title A `<65 ký tự` chuẩn Colon-Hook (không đuôi `— Operation XYZ` hay `During WWII`), Short Description ĐỒNG NHẤT 100% với các tập đã đăng (copy từ `episodes/WW2-015_.../08_metadata/youtube_description.txt`), `categoryId=22`, thumbnail `thumbnail_A.png` đen trắng + mũi tên đỏ.
- Upload & Schedule: Chỉ upload sau khi PASS 100% QC bằng `pipeline/youtube_upload.py upload --confirm-approved --category-id 22 --expected-channel know_about_history`. Sau khi xong, cập nhật `SCHEDULE_PLAN.json`, `EPISODE_REGISTRY.json`, `AB_TEST_TITLES_ALL_10.md` (hoặc file mở rộng) và báo cáo link YouTube Studio + bộ Title B/C để chủ kênh dán vào *Test & Compare*.
```

---

## PHẦN 2: TRẠNG THÁI LỊCH PHÁT HIỆN TẠI (CẬP NHẬT 11/12/2026)

| STT | Tập | Video ID | Lịch phát (Giờ VN) | UTC (`publishAt`) | Trạng thái |
| :-: | :-- | :-- | :-- | :-- | :-- |
| 1 | `WW2-006` | `m202UdBfXjQ` | 09/12 03:00 VN | `2026-12-08T20:00:00Z` | 🟢 Đã phát |
| 2 | `WW2-007` | `0lZDql_xoSM` | 10/12 09:00 VN | `2026-12-10T02:00:00Z` | 🟢 Đã phát |
| 3 | `WW2-008` | `c1cJweJxN_M` | 11/12 03:00 VN | `2026-12-10T20:00:00Z` | 🟢 Đã phát |
| 4 | `WW2-009` | `N0aM8RUy2q4` | 12/12 09:00 VN | `2026-12-12T02:00:00Z` | 🟡 Đã lên lịch |
| 5 | `WW2-010` | `yZPlU5dWuXM` | 13/12 03:00 VN | `2026-12-12T20:00:00Z` | 🟡 Đã lên lịch |
| 6 | `WW2-011` | `zJRtUITEU9Q` | 14/12 09:00 VN | `2026-12-14T02:00:00Z` | 🟡 Đã lên lịch |
| 7 | `WW2-012` | `BKVXnJ-sw4c` | 15/12 03:00 VN | `2026-12-14T20:00:00Z` | 🟡 Đã lên lịch |
| 8 | `WW2-013` | `CLTwHDhzWzU` | 16/12 09:00 VN | `2026-12-16T02:00:00Z` | 🟡 Đã lên lịch |
| 9 | `WW2-014` | `QK2_r0hTr4E` | 17/12 03:00 VN | `2026-12-16T20:00:00Z` | 🟡 Đã lên lịch |
| 10 | `WW2-015` | `vdyhV28n8o0` | 18/12 09:00 VN | `2026-12-18T02:00:00Z` | 🟡 Đã lên lịch |
| **11** | **`WW2-016`** | *(chưa có)* | **19/12 03:00 VN** | **`2026-12-18T20:00:00Z`** | **🔴 CẦN LÀM** |
| **12** | **`WW2-017`** | *(chưa có)* | **20/12 09:00 VN** | **`2026-12-20T02:00:00Z`** | **🔴 CẦN LÀM** |

**Quy tắc lịch xen kẽ cho các ngày tiếp theo (nếu làm tiếp 21/12 trở đi):**
- Ngày lẻ (slot lẻ): `03:00 VN` = `20:00Z` ngày hôm trước (15:00 EST — chiều Mỹ / sáng Úc).
- Ngày chẵn (slot chẵn): `09:00 VN` = `02:00Z` cùng ngày (21:00 EST / 18:00 PST — tối Mỹ).

---

## PHẦN 3: QUY TRÌNH KỸ THUẬT CHI TIẾT (STEP-BY-STEP SOP V3.1)

### Bước 0: Kiểm tra môi trường & Credentials
Agent cần các biến môi trường / file sau (KHÔNG BAO GIỜ commit secrets vào git):
1. Python 3.12 + thư viện: `pip install -r requirements.txt` (bắt buộc có `edge-tts`, `opencv-python-headless`, `pillow`, `numpy`, `openai`, `google-api-python-client`, `google-auth`, `ffmpeg`/`ffprobe`).
2. `OPENAI_API_KEY`: để tạo ảnh khắc đồng đen trắng (`gpt-image-2.6-flare` qua `pipeline/generate_batch_visuals.py`).
3. YouTube OAuth: file `~/.config/ww2_mmo_ytb/youtube_token.json` HOẶC biến môi trường `YOUTUBE_OAUTH_JSON` (đã lưu sẵn trong GitHub Secrets của repo `toktoki203/ww2_mmo_ytb`).

### Bước 1: Khởi tạo thư mục tập mới
```bash
python3 pipeline/init_episode.py --id WW2-016 --title "3 Tiny Destroyers vs Yamato: The Suicide Charge Japan Feared"
```
Cấu trúc sinh ra: `episodes/WW2-016_<Slug>/` gồm `00_brief` → `09_quality_control`.

### Bước 2: Nghiên cứu lịch sử & Fact-Check (`01_research/`)
- Bắt buộc tạo 3 file: `historical_research.md`, `sources.md`, `fact_check.md`.
- Ưu tiên nguồn chuẩn: US Naval History and Heritage Command (NHHC), National WWII Museum, US National Archives, Imperial War Museums, Library of Congress, báo cáo tác chiến gốc.
- Tuyệt đối không bịa lời thoại, không bịa con số, không phóng đại sai lịch sử.

### Bước 3: Viết kịch bản chuẩn <20 phút (`02_script/narration.txt`)
- **Độ dài chuẩn V3.1:** **15,000 – 17,500 ký tự** (~2,400–2,800 từ → đọc ra đúng **15–18 phút**, KHÔNG vượt quá 20 phút!).
- **Hook 30 giây đầu (cực kỳ quan trọng cho Retention):**
  - Câu 1–2 vào thẳng cảnh sinh tử / nghịch lý + 1 con số cụ thể (VD: *"At 6:58 a.m. on October 25, 1944, a 2,100-ton American destroyer turned straight into the guns of a 72,000-ton Japanese battleship..."*).
  - Giây 0:20–0:30 đặt 1 câu hỏi mở (*open-loop*) khiến người xem buộc phải ở lại.
  - Cài 1 điểm ngoặt / câu hỏi mở mới mỗi 90–120 giây.
- **Định dạng sạch cho TTS:** Chỉ văn xuôi tiếng Anh tự nhiên; **ZERO** tiêu đề Act, dấu ngoặc vuông `[SFX]`, markdown `**`, URL, ghi chú đạo diễn. Viết rõ năm/số dễ đọc nếu cần.
- **Kiểm định kịch bản:**
```bash
python3 pipeline/script_qc.py episodes/<EP_DIR>/02_script/narration.txt --min-chars 15000
```

### Bước 4: Tạo giọng đọc Brian + Phụ đề khớp từng mili-giây (`03_audio/` & `05_timeline/`)
```bash
python3 pipeline/generate_audio_brian.py \
  --script episodes/<EP_DIR>/02_script/narration.txt \
  --audio-out episodes/<EP_DIR>/03_audio/narration_master.mp3 \
  --srt-out episodes/<EP_DIR>/05_timeline/subtitles.srt \
  --words-out episodes/<EP_DIR>/05_timeline/word_timestamps.json \
  --rate=-4%

python3 pipeline/audio_qc.py episodes/<EP_DIR>/03_audio/narration_master.mp3
```
- Xác nhận: `48kHz`, `192kbps`, mean loudness quanh `-18 dB`, `0 errors`, thời lượng thực tế `< 1200s` (dưới 20 phút).

### Bước 5: Tạo 12 cảnh đen trắng thuần & Kiểm tra Contact Sheet (`04_visuals/`)
- Viết file `episodes/<EP_DIR>/04_visuals/scenes_spec.json` gồm **12 cảnh** bám sát diễn biến kịch bản (mỗi cảnh có `scene_id` từ `scene_01` → `scene_12`, `prompt` mô tả chi tiết bố cục 16:9, hành động nhân vật, trang bị đúng năm 1940–1945).
- **Quy tắc Prompt bắt buộc:**
  - Phong cách: *Authentic vintage historical ink engraving, traditional copperplate etching, intricate hand-drawn cross-hatching, fine stippling, realistic human anatomy, pure black-and-white monochrome grayscale on aged archival paper*.
  - Cấm tuyệt đối: sepia, màu vàng/nâu, khung viền, text/biển hiệu/chữ viết trên tường, logo, watermark, chi tiết hiện đại (như Space Needle 1962 hay súng hiện đại).
- Chạy sinh hàng loạt + tự động chuẩn hóa đen trắng (`R==G==B`) + tạo lưới ảnh QC 4×3:
```bash
python3 pipeline/generate_batch_visuals.py \
  --spec episodes/<EP_DIR>/04_visuals/scenes_spec.json \
  --out-dir episodes/<EP_DIR>/04_visuals \
  --qc-grid episodes/<EP_DIR>/09_quality_control/visuals_qc_grid.png \
  --workers 4
```
- **BẮT BUỘC KIỂM TRA BẰNG MẮT:** Mở `09_quality_control/visuals_qc_grid.png`. Nếu bất kỳ cảnh nào bị chữ loằng ngoằng, thừa ngón tay, biển hiệu, hay sai thời đại → sửa prompt và gen lại riêng cảnh đó bằng `pipeline/generate_visual_openai.py` + `pipeline/normalize_visual.py`, kiểm tra lại cho đến khi 12/12 sạch 100%.

### Bước 6: Dựng Timeline ngữ nghĩa (`05_timeline/`)
- Tạo `episodes/<EP_DIR>/05_timeline/scene_map.json` ánh xạ các đoạn lời thoại theo mốc thời gian thực của `word_timestamps.json` vào 12 cảnh (mỗi shot ~16–22 giây, đổi cảnh có ý nghĩa theo nội dung đang kể, không cắt đều máy móc).
- Sinh `timeline.json`:
```bash
python3 pipeline/build_timeline.py \
  --episode-dir episodes/<EP_DIR>
```

### Bước 7: Render 1080p/30fps siêu mượt bằng Chunked Renderer (`06_video/final.mp4`)
**CẢNH BÁO:** KHÔNG render 1 mạch không cắt chunk nếu môi trường có giới hạn timeout 10 phút! Dùng `pipeline/render_chunked.py` (OpenCV AVX2 + `--preset superfast --crf 25`, chạy 2 chunk/pass = ~5.5 phút/pass; tập 15–18 phút chỉ cần đúng **2 pass** = ~11 phút tổng):
```bash
# Chạy lặp lại cho đến khi thấy [FINAL OK]
python3 pipeline/render_chunked.py \
  --episode-dir episodes/<EP_DIR> \
  --chunk-sec 240 --max-chunks 2 --preset superfast --crf 25
```
*Lưu ý:* Tuyệt đối không trộn 2 `--preset` khác nhau trong cùng 1 tập!

### Bước 8: QC Kỹ Thuật + Kiểm Tra Khung Hình Bắt Buộc (`09_quality_control/`)
```bash
python3 pipeline/video_qc.py \
  episodes/<EP_DIR>/06_video/final.mp4 \
  --qc-dir episodes/<EP_DIR>/09_quality_control \
  --expected-audio-dur <EXACT_AUDIO_SECONDS>
```
- Yêu cầu bắt buộc: `errors == []`, `warnings == []`, `faststart == true`, `1920x1080`, `30.0 fps`, `zero_diff_pairs == 0` ở cả `start`, `mid`, `end`.
- **BẮT BUỘC mở xem bằng mắt** ít nhất 3 ảnh trong `09_quality_control/qc_frames/`: `01_start.png`, `03_mid.png`, `05_end.png` (xác nhận đen trắng chuẩn, không viền đen, phụ đề trắng viền đen rõ nét ở giữa đáy).

### Bước 9: Tạo Thumbnail (`07_thumbnail/`) & Metadata chuẩn kênh (`08_metadata/`)
- **Thumbnail:** Dùng `pipeline/make_thumbnail.py` tạo `thumbnail_A.png` (và `thumbnail_B.png`) nền đen trắng tương phản cao, 1 chủ thể lớn + mũi tên đỏ nổi bật + 2–4 từ in đậm ngắn gọn (NHỚ dùng dấu nháy đơn `'...'` trong bash nếu chữ có ký tự `$` như `'$1M SHIP'` để tránh bash nuốt mất `$1`!). Bắt buộc xem ảnh `thumbnail_A.png` bằng mắt!
- **Title A/B/C (`youtube_title.txt` + `ab_test_titles.json`):**
  - Theo đúng công thức **Top Hit của `@know_about_history`** (các video 640–1,977 views):
    - Cấu trúc `[Con số / Biệt danh / Đối đầu]: Why/How/The ...`
    - **Dưới 65 ký tự** (không bị cắt trên mobile).
    - **CẤM** đuôi kiểu Wikipedia (`— Operation XYZ (1943)`, `— The Story of ...`, `During WWII`).
    - 3 biến thể A/B/C phải là **3 góc độ tâm lý khác nhau** (Con số đối đầu / Bí mật ẩn giấu / Sai lầm chết người).
- **Short Description (`youtube_description.txt`) — GIỮ ĐỒNG NHẤT 100% NGUYÊN VĂN:**
```text
📢 DISCLAIMER: Please note that I am NOT a professional historian or a formal analyst. The content in our videos is curated through independent research and personal passion. While we strive for accuracy, history is vast and interpretations can vary, so errors may occur. We humbly welcome your insights and look forward to learning together!

SUPPORT THE TEAM: If you love our content, please LIKE, SHARE, and SUBSCRIBE to help our community grow! 🔔

WANT TO CHAT? Have a suggestion, a correction, or a topic you'd like us to cover? Drop a comment below—we value every bit of your feedback!

©️ COPYRIGHT NOTICE: All content is researched, written, and produced by our dedicated team. We strictly prohibit re-uploading our videos in any form.

#ww2 #worldwar2 #worldhistory #facts #militaryhistory #history
```
- **Tags (`youtube_tags.txt`):** 14–18 tags tiếng Anh sát chủ đề (tổng `<450` ký tự).

### Bước 10: Upload & Lên Lịch Lên `@know_about_history`
```bash
python3 pipeline/youtube_upload.py upload \
  --episode-dir episodes/<EP_DIR> \
  --confirm-approved \
  --category-id 22 \
  --thumbnail episodes/<EP_DIR>/07_thumbnail/thumbnail_A.png \
  --publish-at <RFC3339_UTC> \
  --expected-channel know_about_history
```
- Kiểm tra `08_metadata/youtube_upload_receipt.json`: `channel_matched == true`, `thumbnail_uploaded == true`, đúng `publish_at`.
- Cập nhật `SCHEDULE_PLAN.json`, `EPISODE_REGISTRY.json`, `REVISION_LOG.md`, rồi trả về cho chủ kênh: **Link YouTube Studio + bộ Title A / B / C** để dán vào *Test & Compare*.

---

## PHẦN 4: HỆ THỐNG BÁO CÁO HIỆU SUẤT SÁNG CHỦ NHẬT (HYBRID PRO)
- Script: `pipeline/youtube_weekly_audit.py audit`
- Tự động chạy qua GitHub Actions: `.github/workflows/weekly_youtube_audit.yml` lúc **08:00 sáng Chủ Nhật giờ VN** (`cron: '0 1 * * 0'`), tự commit vào `analytics/weekly/` và mở GitHub Issue báo cáo.
- Để có thêm 2 chỉ số Google khóa API (**Impressions** & **CTR %**), chủ kênh xuất 1-click CSV từ *YouTube Studio → Analytics → Advanced Mode → Export CSV* và thả vào `analytics/studio_exports/` (xem `analytics/studio_exports/README.md`).

---

## PHẦN 5: CHECKLIST NHỮNG LỖI ĐÃ TỪNG GẶP & ĐÃ KHẮC PHỤC (KHÔNG ĐƯỢC LẶP LẠI)
1. **Timeout 10 phút khi render:** Luôn dùng `pipeline/render_chunked.py --chunk-sec 240 --max-chunks 2 --preset superfast --crf 25`.
2. **Ảnh AI sinh ra bị chữ / sai thời đại (VD: Space Needle 1962, biển hiệu tiếng Anh):** Luôn mở `visuals_qc_grid.png` soi kỹ 12 cảnh trước khi dựng timeline.
3. **Bash nuốt biến `$1` khi tạo Thumbnail:** Luôn bọc text bằng nháy đơn `'...'` khi gọi `make_thumbnail.py`.
4. **Title kiểu Wikipedia tụt view (7–55 views) vs Title Colon-Hook Top Hit (640–1,977 views):** Luôn kiểm tra điểm Title DNA `<65 ký tự`, có Colon-Hook, không có `— Operation XYZ`.
5. **Tập quá dài (>30–40 phút) tụt AVP và render lâu:** Giữ cứng `<20 phút` (chuẩn 15–18 phút).
6. **Upload nhầm kênh hoặc thiếu `categoryId=22`:** Luôn gắn cờ `--expected-channel know_about_history --category-id 22`.
