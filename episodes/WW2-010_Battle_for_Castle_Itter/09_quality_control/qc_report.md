# Video Quality Control Report — `final.mp4`

- **Automated Status:** `PASS_TECHNICAL_PENDING_VISUAL_REVIEW`
- **Resolution / FPS:** `1920x1080` @ `30.0 FPS`
- **Codecs / Pixel Format:** `h264` (`yuv420p`) + `aac`
- **Faststart (`moov` before `mdat`):** `PASS`
- **Duration:** `1232.068s` (video `1232.033s`, audio `1232.068s`)
- **File Size:** `1044.98 MB`

## Extracted 1080p Frames for Visual Inspection
- `01_start` (1.5s): `episodes/WW2-010_Battle_for_Castle_Itter/09_quality_control/qc_frames/01_start.png` — mean_luma=122.33, black_border_risk=False
- `02_quarter` (308.02s): `episodes/WW2-010_Battle_for_Castle_Itter/09_quality_control/qc_frames/02_quarter.png` — mean_luma=102.96, black_border_risk=False
- `03_mid` (616.03s): `episodes/WW2-010_Battle_for_Castle_Itter/09_quality_control/qc_frames/03_mid.png` — mean_luma=99.06, black_border_risk=False
- `04_three_quarter` (924.05s): `episodes/WW2-010_Battle_for_Castle_Itter/09_quality_control/qc_frames/04_three_quarter.png` — mean_luma=29.08, black_border_risk=False
- `05_end` (1230.57s): `episodes/WW2-010_Battle_for_Castle_Itter/09_quality_control/qc_frames/05_end.png` — mean_luma=117.91, black_border_risk=False

## Quantitative Motion Samples
- `start`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 1.14, "max_frame_diff": 1.265, "zero_diff_pairs": 0}`
- `mid`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 1.675, "max_frame_diff": 1.881, "zero_diff_pairs": 0}`
- `end`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 1.706, "max_frame_diff": 2.284, "zero_diff_pairs": 0}`

## Manual Visual & Listening Verification Checklist (Check Before Final PASS)
- [ ] Inspected extracted 1080p frames: burned-in English subtitles visible, readable, max 2 lines, safe margins
- [ ] Inspected actual motion clips (start, transition, mid, end): smooth pan/zoom with zero jitter or black edges
- [ ] Verified semantic match between visuals and narration across transitions
- [ ] Verified subtitle timing against actual spoken audio at multiple points
