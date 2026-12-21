# Báo Cáo Kiểm Toán Kênh `@know_about_history` & Chẩn Đoán Tỷ Lệ Đề Xuất Màn Hình Nhỏ (21/12/2026)

## 1. Tổng Quan Kênh & Cảnh Báo Kỹ Thuật Tuần Qua (13/12 → 21/12/2026)

- **Kênh:** `Know_About_History` (`@know_about_history` · `UCdWogGpeerFYFMMwFrdcK1w`)
- **Tổng lượt xem toàn kênh:** **18,604 views** (`+87 views` sau 8 ngày so với mốc `18,517` ngày 13/12)
  - **118 video dài (Long-form):** **11,518 views** (trung bình ~97.6 views/video; nhóm Top 6 gánh 5,979 views)
  - **9 video dọc (Shorts — đăng từ 01/2026):** **7,086 views** (chiếm **38.1%** tổng view toàn kênh, trung bình **787 views/Short**, cao nhất `1,343 views`, nhưng đã **ngừng đăng suốt 11 tháng**)
- **Subscribers:** **42** (`+0` so với tuần trước)
- **Hàng đợi phát sóng:** Toàn bộ lô `WW2-006` → `WW2-016` đã public hết (tập gần nhất `WW2-015` lên sóng 18/12). Hiện **không còn video nào đang chờ lịch (`0 scheduled`)**; `WW2-017` đang dừng ở bước review render trong repo, chưa đẩy lên YouTube.

> [!WARNING]
> **Lỗi Cron Báo Cáo Chủ Nhật (20/12/2026):** Workflow tự động `Weekly YouTube Studio Audit` (Run `50588560088`) bị fail với lỗi `invalid_grant: Token has been expired or revoked`. Nguyên nhân do OAuth Consent Screen trong Google Cloud Project `450293372399` đang để ở chế độ **Testing** (khiến refresh token tự hết hạn sau đúng 7 ngày) và `YouTube Analytics API` chưa được bật trên project này.

---

## 2. Hiệu Suất Thực Tế Lô Video Gần Đây (`WW2-006` → `WW2-016`)

| Tập | Video ID | Ngày phát | Thời lượng | Views (21/12) | Delta vs 13/12 | Chapters | Chẩn đoán trạng thái |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **WW2-015** | `vdyhV28n8o0` | 18/12 | 15:23 | **18** | *Mới* | 7 mục (Auto) | 🔴 Nghẽn đề xuất đầu phễu |
| **WW2-014** | `QK2_r0hTr4E` | 16/12 | 21:23 | **9** | *Mới* | — | 🔴 Nghẽn đề xuất + dài >20p |
| **WW2-013** | `CLTwHDhzWzU` | 16/12 | 20:02 | **7** | *Mới* | — | 🔴 Nghẽn đề xuất (thumbnail xám bệt) |
| **WW2-016** | `MjVFf1Ht04Q` | 15/12 | 17:41 | **6** | *Mới* | Không có | 🔴 Chủ đề mạnh nhưng kẹt hiển thị |
| **WW2-012** | `BKVXnJ-sw4c` | 14/12 | 20:45 | **18** | *Mới* | — | 🔴 Nghẽn đề xuất |
| **WW2-011** | `zJRtUITEU9Q` | 14/12 | 20:32 | **6** | *Mới* | — | 🔴 Nghẽn đề xuất |
| **WW2-010** | `yZPlU5dWuXM` | 12/12 | 20:33 | **9** | `+4` | — | 🔴 Cứu hộ 7 ngày (`REPACKAGE_CTR`) |
| **WW2-009** | `N0aM8RUy2q4` | 12/12 | 23:08 | **5** | `+2` | — | 🔴 Cứu hộ 7 ngày (`REPACKAGE_CTR`) |
| **WW2-008** | `c1cJweJxN_M` | 10/12 | 24:36 | **5** | `+0` | — | 🔴 Đóng băng hiển thị |
| **WW2-007** | `0lZDql_xoSM` | 10/12 | 20:39 | **646** | `+1` | 9 mục (Auto) | 🟢 Ăn đề xuất đợt đầu, đang chững |
| **WW2-006** | `m202UdBfXjQ` | 08/12 | 41:06 | **30** | `+0` | — | 🔴 Quá dài (41p), tụt AVP |

---

## 3. Giải Mã Nguyên Nhân: Vì Sao Tỷ Lệ Đề Xuất Lên "Màn Hình Nhỏ" Thấp?

Trong hệ thống phân phối của YouTube, **"màn hình nhỏ"** bao gồm 3 bề mặt hiển thị trực tiếp quyết định tốc độ cắn đề xuất của kênh nhỏ: **(1) Thiết bị điện thoại di động (Mobile Home/Browse)**, **(2) Ô đề xuất thu nhỏ dưới/cạnh video đang phát (Suggested Compact Card `168×94 px`)**, và **(3) Kệ video dọc (Shorts Feed 9:16)**. Hiện kênh đang dính đồng thời **5 nút thắt kỹ thuật & thị giác** trên cả 3 bề mặt này:

### Nguyên nhân #1 (Nặng nhất): Hiệu ứng "Bệt Xám Trung Tính" khi thu nhỏ Thumbnail xuống `168×94 px`
Khi đo kiểm định lượng pixel toàn bộ 6 Thumbnail thắng lớn nhất kênh (`640–1,977 views`) so với 6 Thumbnail mới nhất (`WW2-011`..`WW2-016`, `6–18 views`) ở đúng kích thước ô đề xuất nhỏ **`168×94 px`**:

| Chỉ số thị giác ở kích thước `168×94 px` | Nhóm Top 6 Winners (`640–1,977 views`) | Lô 6 Tập Mới (`6–18 views`) | Chênh lệch |
| :--- | :---: | :---: | :---: |
| **Độ tương phản tổng thể (`Luminance StdDev`)** | **74.3** *(đỉnh: `99.5`)* | **48.4** | **-34.9% (Mất tương phản)** |
| **Tỷ lệ mảng Đen Sâu (`pixel < 35`)** | **21.9%** | **4.7%** | **Giảm 4.7 lần** |
| **Tỷ lệ mảng Trắng Sáng (`pixel > 220`)** | **15.1%** | **3.1%** | **Giảm 4.9 lần** |
| **Tỷ lệ Xám Lưng Chừng (`pixel 60–190`)** | **45.7%** | **76.8%** *(đỉnh: `86.3%`)* | **+31.1% (Bệt xám toàn khung)** |


**Lý do kỹ thuật trong code hiện tại:**
1. File [normalize_visual.py](file:///home/antigravity/toktoki203/ww2_mmo_ytb/pipeline/normalize_visual.py#L59-L61) đang ép dải màu theo công thức `10 + (arr / 255) * (236 - 10)` (nâng đen lên xám mờ, hạ trắng xuống xám đục) phù hợp cho cảnh bên trong video, nhưng lại được lấy nguyên sang làm nền Thumbnail.
2. Nét khắc đồng (*copperplate cross-hatching*) quá dày trên toàn cảnh rộng (núi, biển, cảng, nhà xưởng) khi bị YouTube nén xuống ô nhỏ `168×94 px` (khung viền vàng góc dưới bên phải mỗi ảnh trên) bị trộn lẫn thành **một mảng xám phẳng 77%–86%**.
3. File [make_thumbnail.py](file:///home/antigravity/toktoki203/ww2_mmo_ytb/pipeline/make_thumbnail.py#L135-L146) lại phủ thêm một lớp gradient đen mờ `260px` đè lên 1/3 khung hình và chỉ tăng contrast `1.22`, làm bầu trời trắng biến thành màu xám chì. Trong khi đó, các bài Top Hit (`Real Demons` 1,977 views, `Impossible Odds` 640 views, `Hive Mind` 670 views) dùng **nền trắng gắt / đen tuyền kiểu khắc gỗ (woodcut/comic ink), cận cảnh 1–2 chủ thể chiếm 75% khung hình + nhãn chữ nền Đỏ Đậm (`#CC1818`)** nên nổi bật ngay tức thì trên điện thoại.

### Nguyên nhân #2: Description rỗng từ khóa ở 2 dòng đầu + Sai Category (`People & Blogs` thay vì `Education`)
- **100% video mới (`WW2-006` → `WW2-016`)** đều mở đầu phần mô tả bằng đúng 1 đoạn rập khuôn: `📢 DISCLAIMER: Please note that I am NOT a professional historian...` và **không chứa bất kỳ một từ khóa chủ đề nào** (như *Yamato, Taffy 3, USS Johnston, Battle off Samar, D-Day, Panther*) trong toàn bộ Description, cộng thêm `categoryId = 22` (*People & Blogs*).
- Trên **cột Suggested màn hình nhỏ** (đề xuất ngay bên dưới video lịch sử của các kênh lớn như *The Operations Room, Yarnhub, Imperial War Museums*), thuật toán ghép cặp (*co-visitation & semantic matching*) cho kênh mới (42 subs, chưa có dữ liệu hành vi dày) dựa rất mạnh vào **Title + 2 dòng đầu Description + Chapters + Category `27` (Education)**. Khi Description của 11 tập giống hệt nhau 100% tới từng byte, YouTube thiếu ngữ cảnh thực thể để ghép video của bạn vào luồng Suggested của các video WWII lớn cùng chủ đề.

### Nguyên nhân #3: Nhịp dựng 12 ảnh tĩnh (~17 giây/cảnh) làm rớt giữ chân 30 giây đầu trên Điện thoại
- Khán giả lịch sử WWII tại Mỹ/Anh mặc định thiên về **TV & Desktop** (xem thụ động như nghe podcast). Ngược lại, khán giả cầm **điện thoại (màn hình nhỏ)** cách mắt 25–30cm có phản xạ vuốt bỏ trong **3–8 giây đầu** (đặc biệt khi YouTube Mobile tự động phát không tiếng — *Muted Autoplay* trên trang chủ).
- Với 12 ảnh cho video 18 phút (trung bình ~17–20 giây mới sang ảnh mới, dù chia 63 shot pan/zoom nhẹ), người xem điện thoại nhìn thấy khung hình khắc chì ít chuyển động ngay 15 giây đầu sẽ thoát sớm → kéo tụt `Mobile 30s Retention` → thuật toán lập tức thu hẹp phân phối trên Mobile Browse và chỉ còn rải nhỏ giọt trên Desktop/TV.

### Nguyên nhân #4: Đứt hoàn toàn phễu YouTube Shorts (Màn hình dọc) suốt 11 tháng
- Dữ liệu thực tế của chính kênh chứng minh Shorts cắn đề xuất màn hình nhỏ cực tốt: chỉ **9 Shorts hồi tháng 01/2026 đã mang về 7,086 views** (riêng Short *Mulberry Harbor* `vuzeVxmw07w` đạt **1,343 views, 28 likes**).
- Tuy nhiên cả 11 tập mới (`WW2-006`..`WW2-016`) có **0 Shorts vệ tinh**, bỏ trống hoàn toàn tính năng **`Related Video` (nút bấm chuyển thẳng từ màn hình dọc Shorts sang tập dài 18 phút trên điện thoại)**.

### Nguyên nhân #5: Lịch xả 11 tập/10 ngày làm loãng cụm khán giả "Chiến đấu / Vũ khí"
- 5/6 video Top Hit của kênh (`640–1,977 views`) đều là **đấu vũ khí / đụng độ sinh tử trực diện** (*US Marines "Real Demons", Imperial Navy Trap, 3,400 FPS HVAP vs Panther, Sherman "Hive Mind", 246 Marines vs 2,000*).
- Trong 10 ngày qua, kênh đăng dồn dập nhiều chủ đề hậu cần/nghệ thuật (*tiền giả, tàu bê tông làm kem, đường ống ngầm, mỏ muối giấu tranh*). Khi `WW2-016` (*3 Tiny Destroyers vs Yamato* — đúng chuẩn chiến trận đinh!) lên sóng xen giữa vào tối 15/12, tệp seed ban đầu đã bị phân mảnh và mệt thông báo.

---

## 4. Cảnh Báo Pre-Flight Khẩn Cấp Cho Tập Tiếp Theo (`WW2-017`)


Tập **`WW2-017` (VT Proximity Fuze — Đạn pháo gắn radar nổ trên không bẻ gãy trận Bulge)** hiện đang stage trong repo nhưng **chưa publish lên YouTube** — đây là cơ hội vàng để chặn lỗi trước khi lên sóng:
1. **Thumbnail đang stage (`production_inputs/WW2-017/thumbnail_A.png` ở trên) vi phạm nặng nguyên tắc màn hình nhỏ:** Khung cảnh dân thường đi bộ trong làng tuyết xám đều, mũi tên đỏ chỉ vào... bụi cây/tường nhà, dòng chữ chung chung `A WARTIME SECRET`. Thu nhỏ xuống điện thoại sẽ không ai hiểu video nói về vũ khí gì.
2. **Title đang stage bị hiền hóa:** `Secret Radio Fuze: How WWII Air Defense Changed` (mất hẳn lực hút so với bản gốc trong kế hoạch `The Radar Shell: America's Secret Ammo That Broke the Bulge`).

---

## 5. Đề Xuất Cải Thiện Cụ Thể Để Bật Lại Đề Xuất Màn Hình Nhỏ

```mermaid
flowchart LR
    A["1. Sửa công thức Thumbnail S-Curve + Cận cảnh 70% + Pill Đỏ"] --> B["Tăng CTR Mobile/Suggested 168x94px từ <3% lên >6%"]
    C["2. Thêm 2 dòng Hook SEO + Auto Chapters + Category 27"] --> D["Ghép cặp Suggested dưới video kênh WWII lớn"]
    E["3. Cắt 1 Short 40s/tập + gắn Related Video"] --> F["Bơm 500-1,500 views màn hình nhỏ đẩy mồi tập dài"]
    B --> G["Thuật toán mở khóa Mobile Browse & Suggested"]
    D --> G
    F --> G
```

### Giải pháp 1: Nâng cấp `make_thumbnail.py` sang chuẩn "Mobile High-Contrast Woodcut" (Áp dụng ngay từ `WW2-017` & cứu hộ `WW2-016`, `WW2-010`)
- **Tách riêng đường cong màu của Thumbnail khỏi ảnh trong video:** Không dùng dải xám mờ `10..236` cho Thumbnail. Áp dụng **S-Curve gắt** để đảm bảo ở kích thước `168×94 px` đạt **`Luminance StdDev ≥ 70`**, mảng đen sâu `≥ 20%`, mảng trắng sáng `≥ 15%`, đẩy xám trung tính xuống `< 50%`.
- **Quy tắc bố cục "1 Chủ Thể Khổng Lồ — 3 Giây Điện Thoại":** Tuyệt đối không lấy cảnh toàn (wide landscape) làm Thumbnail. Luôn chọn hoặc crop cận cảnh **1 vũ khí / cuộc đối đầu chiếm 65–75% diện tích** (ví dụ `WW2-017`: cận cảnh đầu đạn pháo cắt bổ phát sóng radar đỏ kích nổ ngay trên đầu xe tăng/máy bay Đức + nhãn nền Đỏ Đậm chữ trắng **`RADAR SHELL`**).
- **Đổi kiểu chữ sang Red Pill Badge (`#CC1818`):** Giống hệt công thức đã giúp `REAL DEMON ?` đạt `1,977 views` và `IMPOSSIBLE ODDS` đạt `640 views`, bỏ lớp phủ gradient xám đen `260px` đang làm xỉn ảnh.

### Giải pháp 2: Thêm "2 Dòng SEO Thực Thể + Chapters `0:00`" ở đầu Description & chuyển `categoryId` sang `27` (Education)
- Giữ nguyên khối Disclaimer/Copyright chuẩn của kênh ở bên dưới, nhưng **thêm đúng 2 câu tóm tắt chứa thực thể lịch sử + danh sách Chapters `00:00`** ở ngay trên cùng. Điều này vừa giúp người xem điện thoại thấy thanh chia chương (*Key Moments* trên Google/YouTube Mobile), vừa cấp dữ liệu thực thể cho thuật toán Suggested ghép video vào đuôi các kênh WWII lớn.
- Đổi mặc định `--category-id` từ `22` (*People & Blogs*) sang **`27` (*Education*)** cho các tập lịch sử mới.

### Giải pháp 3: Tăng tốc nhịp hình 45 giây đầu tiên cho người xem Điện thoại
- Trong **0:00 – 0:45** đầu video: rút thời lượng mỗi shot xuống **4–6 giây/cảnh** (thay vì 16–20 giây/cảnh) kèm cú zoom/pan rõ hơn (`1.00x → 1.12x`) và chữ tiêu đề/số liệu in lớn giữa khung hình ở 5 giây đầu để giữ chân người xem Mobile đang bật *Muted Autoplay*. Sau mốc 0:45 mới trả về nhịp phim tài liệu trầm tĩnh 14–18 giây/cảnh cho khán giả TV/Desktop.

### Giải pháp 4: Khôi phục phễu "1 Tập Dài = 1 YouTube Short 35–45s gắn `Related Video`"
- Tận dụng việc kênh từng đạt trung bình **787 views/Short**: từ `WW2-016` và `WW2-017`, trích tự động đoạn Hook 35–45 giây đầu tiên, dựng khung dọc `1080×1920` (ảnh khắc đen trắng tương phản cao ở nửa trên + phụ đề từ khóa lớn ở tâm màn hình) và gắn trường **`Related Video`** trỏ thẳng vào video dài tương ứng để kéo luồng khán giả điện thoại sang xem bản đầy đủ.

### Giải pháp 5: Cứu hộ ngay 3 tập chủ đề chiến đấu đang bị kẹt (`WW2-016`, `WW2-014`, `WW2-010`) & Khôi phục OAuth Cron
1. **Gói cứu hộ Metadata & Thumbnail (`WW2-016` Yamato, `WW2-014` Hitler's Nuke, `WW2-010` Sherman vs Waffen-SS):** Đây là 3 chủ đề đúng gu chiến đấu nhất của kênh nhưng đang kẹt ở `6–9 views`. Thay Thumbnail tương phản cao (`std ≥ 70` + Red Pill Badge) + bổ sung 2 dòng thực thể & Chapters `00:00` + gắn **End-Screen** từ 3 video Top Hit cũ (`c0YapPtDTwY`, `1xEQP1eDmWM`, `Sn7VW7qK9gQ`) trỏ thẳng về `WW2-016`.
2. **Khắc phục vĩnh viễn lỗi hết hạn Token 7 ngày trên GitHub Actions:**
   - Vào Google Cloud Console (`project 450293372399`) → **OAuth consent screen** → chuyển Publishing status từ *Testing* sang **In production** (ứng dụng nội bộ cá nhân không cần gửi Google review phức tạp nếu chỉ chính chủ dùng, nhưng chuyển sang *In production* sẽ bỏ giới hạn tự hủy refresh token sau 7 ngày).
   - Bật **YouTube Analytics API** tại `console.developers.google.com/apis/api/youtubeanalytics.googleapis.com/overview?project=450293372399`, sau đó chạy lại `python3 pipeline/youtube_weekly_audit.py auth-url` để cập nhật `YOUTUBE_OAUTH_JSON` một lần duy nhất (lấy được cả biểu đồ `Mobile vs TV Device %`, `CTR` và `30s Retention Curve` tự động mỗi Chủ nhật).
