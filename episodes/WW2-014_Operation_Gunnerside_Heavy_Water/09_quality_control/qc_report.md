# Video Quality Control Report — `final.mp4`

- **Automated Status:** `PASS_TECHNICAL_PENDING_VISUAL_REVIEW`
- **Resolution / FPS:** `1920x1080` @ `30.0 FPS`
- **Codecs / Pixel Format:** `h264` (`yuv420p`) + `aac`
- **Faststart (`moov` before `mdat`):** `PASS`
- **Duration:** `1282.636s` (video `1282.6s`, audio `1282.636s`)
- **File Size:** `1076.68 MB`

## Extracted 1080p Frames for Visual Inspection
- `01_start` (1.5s): `episodes/WW2-014_Operation_Gunnerside_Heavy_Water/09_quality_control/qc_frames/01_start.png` — mean_luma=77.28, black_border_risk=False
- `02_quarter` (320.66s): `episodes/WW2-014_Operation_Gunnerside_Heavy_Water/09_quality_control/qc_frames/02_quarter.png` — mean_luma=129.36, black_border_risk=False
- `03_mid` (641.32s): `episodes/WW2-014_Operation_Gunnerside_Heavy_Water/09_quality_control/qc_frames/03_mid.png` — mean_luma=103.15, black_border_risk=False
- `04_three_quarter` (961.98s): `episodes/WW2-014_Operation_Gunnerside_Heavy_Water/09_quality_control/qc_frames/04_three_quarter.png` — mean_luma=103.07, black_border_risk=False
- `05_end` (1281.14s): `episodes/WW2-014_Operation_Gunnerside_Heavy_Water/09_quality_control/qc_frames/05_end.png` — mean_luma=113.17, black_border_risk=False

## Quantitative Motion Samples
- `start`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 0.947, "max_frame_diff": 1.129, "zero_diff_pairs": 0}`
- `mid`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 3.406, "max_frame_diff": 6.228, "zero_diff_pairs": 0}`
- `end`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 2.169, "max_frame_diff": 2.713, "zero_diff_pairs": 0}`

## Manual Visual & Listening Verification Checklist (Check Before Final PASS)
- [ ] Inspected extracted 1080p frames: burned-in English subtitles visible, readable, max 2 lines, safe margins
- [ ] Inspected actual motion clips (start, transition, mid, end): smooth pan/zoom with zero jitter or black edges
- [ ] Verified semantic match between visuals and narration across transitions
- [ ] Verified subtitle timing against actual spoken audio at multiple points
