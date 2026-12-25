# Gói Cứu Hộ Reach & Tối Ưu Metadata (`25/12/2026`) — `@know_about_history`

## 1. Cứu Hộ Ngay 3 Video Chiến Đấu Đang Kẹt (`WW2-016`, `WW2-014`, `WW2-010`)

### A. `WW2-016` — `MjVFf1Ht04Q` (hiện 6 views) — ƯU TIÊN #1
- **Link YouTube Studio:** https://studio.youtube.com/video/MjVFf1Ht04Q/edit
- **Thumbnail mới:** Upload file `WW2-016_thumbnail_v2_mobile.png` (`168×94 px StdDev = 69.2`, `mobile_contrast_pass = true`, Red Pill `3 VS YAMATO`).
- **Category:** Đổi từ *People & Blogs (22)* → **Education (27)**.
- **Title (giữ chuẩn Top-Hit 60 ký tự):**
  `3 Tiny Destroyers vs Yamato: The Suicide Charge Japan Feared`
- **Thêm 2 dòng SEO thực thể + Chapters lên ĐẦU Description (giữ khối Disclaimer bên dưới):**
```text
On October 25, 1944, three tiny American Fletcher-class destroyers—USS Johnston, USS Hoel, and USS Heermann—charged headlong into the 72,000-ton battleship Yamato and the Imperial Japanese Navy's Center Force at the Battle off Samar. Discover how Taffy 3's suicidal torpedo run broke Admiral Kurita's resolve during the Battle of Leyte Gulf.

00:00 The Impossible Sight Off Samar
02:15 Taffy 3 vs Yamato's Center Force
05:30 USS Johnston Charges Alone
08:45 Torpedo Run Into the Smoke
12:10 Why Admiral Kurita Turned Back
15:20 Legacy of the Tin Can Sailors
```
- **Shorts vệ tinh đi kèm:** Upload `episodes/WW2-016_Battle_off_Samar_Taffy3/06_video/short_hook_9x16.mp4` (`36.13s`, `1080×1920`) với tiêu đề:
  `3 Tiny US Destroyers Charged the Biggest Battleship Ever Built #ww2 #history #shorts`
  → Gắn mục **Related Video** trỏ thẳng về `MjVFf1Ht04Q`.
- **Gắn End-Screen kéo traffic từ 3 video Top Hit cũ:**
  - `"Real Demons"` (`c0YapPtDTwY`, 1,977 views) → trỏ End-Screen sang `MjVFf1Ht04Q`
  - `Japan's Fatal Trap` (`1xEQP1eDmWM`, 1,392 views) → trỏ End-Screen sang `MjVFf1Ht04Q`
  - `3,400 FPS HVAP Round` (`Sn7VW7qK9gQ`, 747 views) → trỏ End-Screen sang `MjVFf1Ht04Q`

---

### B. `WW2-014` — `QK2_r0hTr4E` (hiện 9 views)
- **Link YouTube Studio:** https://studio.youtube.com/video/QK2_r0hTr4E/edit
- **Thumbnail mới:** Upload file `WW2-014_thumbnail_v2_mobile.png` (S-Curve woodcut tương phản cao + giữ mũi tên đỏ nổi bật).
- **Category:** Đổi sang **Education (27)**.
- **Thêm 2 dòng SEO thực thể lên ĐẦU Description:**
```text
In February 1943, six Norwegian commandos skied across a frozen gorge in Telemark to infiltrate Hitler's heavily guarded Vemork heavy water plant during Operation Gunnerside. Here is how they crippled Nazi Germany's atomic bomb program without firing a single shot.
```

---

### C. `WW2-010` — `yZPlU5dWuXM` (hiện 9 views)
- **Link YouTube Studio:** https://studio.youtube.com/video/yZPlU5dWuXM/edit
- **Thumbnail mới:** Upload file `WW2-010_thumbnail_v2_mobile.png` (S-Curve woodcut tương phản cao + giữ mũi tên đỏ nổi bật).
- **Category:** Đổi sang **Education (27)**.
- **Thêm 2 dòng SEO thực thể lên ĐẦU Description:**
```text
On May 5, 1945, a single American M4 Sherman tank named Besotten Jenny joined anti-Nazi Wehrmacht soldiers and French VIP prisoners to defend an Austrian fortress against a Waffen-SS assault. Explore the strangest battle of World War II: the Battle for Castle Itter.
```

---

## 2. Bộ Prompt Tạo Lại 12 Ảnh Chiến Đấu + Thumbnail Cận Cảnh Cho `WW2-017` (*The Radar Shell*)

Kịch bản `episodes/WW2-017_VT_Proximity_Fuze/02_script/narration.txt` đã được viết lại hoàn chỉnh (`16,720` ký tự, `PASS` `script_qc.py`, mở màn trực diện trận Bulge 18/12/1944).

Để thay bộ 12 ảnh dân thường/văn phòng cũ, thả 12 ảnh mới (`scene_01.png`–`scene_12.png`, tỷ lệ `16:9`, 2K/1080p) từ file `episodes/WW2-017_VT_Proximity_Fuze/04_visuals/scenes_spec.json` + **Thumbnail Base** dưới đây vào folder Drive `WW2-017` (`1Qyrw2RCTBWr5Q6yi_0CfcBV6AXFkFmAv`):

- **Prompt Thumbnail Base (`thumbnail_base.png` — Cận cảnh 70% chủ thể, chuẩn Woodcut tương phản gắt):**
```text
Dramatic close-up WWII historical woodcut ink illustration, pure high-contrast black-and-white (deep solid blacks and stark crisp whites, minimal mid-gray): a large American 5-inch artillery shell nose cone in the foreground exploding in a bright mid-air burst directly above snow-covered German armored vehicles and pine trees in the Ardennes, with dramatic comic-style ink cross-hatching and explosive white shockwave lines. Full-bleed 16:9 composition, bold simple silhouette readable at tiny 168x94px mobile size, ZERO text, ZERO borders, ZERO watermark.
```
*(Sau khi có `thumbnail_base.png`, chạy `python3 pipeline/make_thumbnail.py --src thumbnail_base.png --out thumbnail_A.png --text 'RADAR SHELL' --style woodcut --badge-style pill` để tự động gắn Red Pill `#CC1818` và đo QC `168×94 px`.)*
