# Video Quality Control Report — `final.mp4`

- **Automated Status:** `PASS_TECHNICAL_PENDING_VISUAL_REVIEW`
- **Resolution / FPS:** `1920x1080` @ `30.0 FPS`
- **Codecs / Pixel Format:** `h264` (`yuv420p`) + `aac`
- **Faststart (`moov` before `mdat`):** `PASS`
- **Duration:** `1201.66s` (video `1201.6s`, audio `1201.66s`)
- **File Size:** `1060.23 MB`

## Extracted 1080p Frames for Visual Inspection
- `01_start` (1.5s): `episodes/WW2-013_US_Navy_Ice_Cream_Barge/09_quality_control/qc_frames/01_start.png` — mean_luma=123.19, black_border_risk=False
- `02_quarter` (300.42s): `episodes/WW2-013_US_Navy_Ice_Cream_Barge/09_quality_control/qc_frames/02_quarter.png` — mean_luma=106.79, black_border_risk=False
- `03_mid` (600.83s): `episodes/WW2-013_US_Navy_Ice_Cream_Barge/09_quality_control/qc_frames/03_mid.png` — mean_luma=124.34, black_border_risk=False
- `04_three_quarter` (901.25s): `episodes/WW2-013_US_Navy_Ice_Cream_Barge/09_quality_control/qc_frames/04_three_quarter.png` — mean_luma=114.55, black_border_risk=False
- `05_end` (1200.16s): `episodes/WW2-013_US_Navy_Ice_Cream_Barge/09_quality_control/qc_frames/05_end.png` — mean_luma=125.1, black_border_risk=False

## Quantitative Motion Samples
- `start`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 1.037, "max_frame_diff": 1.189, "zero_diff_pairs": 0}`
- `mid`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 8.665, "max_frame_diff": 28.503, "zero_diff_pairs": 0}`
- `end`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 1.854, "max_frame_diff": 2.328, "zero_diff_pairs": 0}`

## Manual Visual & Listening Verification Checklist (Check Before Final PASS)
- [ ] Inspected extracted 1080p frames: burned-in English subtitles visible, readable, max 2 lines, safe margins
- [ ] Inspected actual motion clips (start, transition, mid, end): smooth pan/zoom with zero jitter or black edges
- [ ] Verified semantic match between visuals and narration across transitions
- [ ] Verified subtitle timing against actual spoken audio at multiple points
