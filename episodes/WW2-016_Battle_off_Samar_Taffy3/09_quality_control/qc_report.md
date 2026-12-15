# Video Quality Control Report — `final.mp4`

- **Automated Status:** `PASS_TECHNICAL_PENDING_VISUAL_REVIEW`
- **Resolution / FPS:** `1920x1080` @ `30.0 FPS`
- **Codecs / Pixel Format:** `h264` (`yuv420p`) + `aac`
- **Faststart (`moov` before `mdat`):** `PASS`
- **Duration:** `1060.422s` (video `1060.3s`, audio `1060.422s`)
- **File Size:** `1082.82 MB`

## Extracted 1080p Frames for Visual Inspection
- `01_start` (1.5s): `episodes/WW2-016_Battle_off_Samar_Taffy3/09_quality_control/qc_frames/01_start.png` — mean_luma=121.74, black_border_risk=False
- `02_quarter` (265.11s): `episodes/WW2-016_Battle_off_Samar_Taffy3/09_quality_control/qc_frames/02_quarter.png` — mean_luma=128.59, black_border_risk=False
- `03_mid` (530.21s): `episodes/WW2-016_Battle_off_Samar_Taffy3/09_quality_control/qc_frames/03_mid.png` — mean_luma=129.9, black_border_risk=False
- `04_three_quarter` (795.32s): `episodes/WW2-016_Battle_off_Samar_Taffy3/09_quality_control/qc_frames/04_three_quarter.png` — mean_luma=84.03, black_border_risk=False
- `05_end` (1058.92s): `episodes/WW2-016_Battle_off_Samar_Taffy3/09_quality_control/qc_frames/05_end.png` — mean_luma=150.43, black_border_risk=False

## Quantitative Motion Samples
- `start`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 1.204, "max_frame_diff": 1.331, "zero_diff_pairs": 0}`
- `mid`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 2.671, "max_frame_diff": 2.977, "zero_diff_pairs": 0}`
- `end`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 5.625, "max_frame_diff": 6.256, "zero_diff_pairs": 0}`

## Manual Visual & Listening Verification Checklist (Check Before Final PASS)
- [ ] Inspected extracted 1080p frames: burned-in English subtitles visible, readable, max 2 lines, safe margins
- [ ] Inspected actual motion clips (start, transition, mid, end): smooth pan/zoom with zero jitter or black edges
- [ ] Verified semantic match between visuals and narration across transitions
- [ ] Verified subtitle timing against actual spoken audio at multiple points
