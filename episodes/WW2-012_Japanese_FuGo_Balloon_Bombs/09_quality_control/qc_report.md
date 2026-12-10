# Video Quality Control Report — `final.mp4`

- **Automated Status:** `PASS_TECHNICAL_PENDING_VISUAL_REVIEW`
- **Resolution / FPS:** `1920x1080` @ `30.0 FPS`
- **Codecs / Pixel Format:** `h264` (`yuv420p`) + `aac`
- **Faststart (`moov` before `mdat`):** `PASS`
- **Duration:** `1244.762s` (video `1244.667s`, audio `1244.762s`)
- **File Size:** `1051.71 MB`

## Extracted 1080p Frames for Visual Inspection
- `01_start` (1.5s): `episodes/WW2-012_Japanese_FuGo_Balloon_Bombs/09_quality_control/qc_frames/01_start.png` — mean_luma=148.77, black_border_risk=False
- `02_quarter` (311.19s): `episodes/WW2-012_Japanese_FuGo_Balloon_Bombs/09_quality_control/qc_frames/02_quarter.png` — mean_luma=119.34, black_border_risk=False
- `03_mid` (622.38s): `episodes/WW2-012_Japanese_FuGo_Balloon_Bombs/09_quality_control/qc_frames/03_mid.png` — mean_luma=144.1, black_border_risk=False
- `04_three_quarter` (933.57s): `episodes/WW2-012_Japanese_FuGo_Balloon_Bombs/09_quality_control/qc_frames/04_three_quarter.png` — mean_luma=123.89, black_border_risk=False
- `05_end` (1243.26s): `episodes/WW2-012_Japanese_FuGo_Balloon_Bombs/09_quality_control/qc_frames/05_end.png` — mean_luma=112.38, black_border_risk=False

## Quantitative Motion Samples
- `start`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 0.716, "max_frame_diff": 0.883, "zero_diff_pairs": 0}`
- `mid`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 4.39, "max_frame_diff": 5.437, "zero_diff_pairs": 0}`
- `end`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 1.107, "max_frame_diff": 1.745, "zero_diff_pairs": 0}`

## Manual Visual & Listening Verification Checklist (Check Before Final PASS)
- [ ] Inspected extracted 1080p frames: burned-in English subtitles visible, readable, max 2 lines, safe margins
- [ ] Inspected actual motion clips (start, transition, mid, end): smooth pan/zoom with zero jitter or black edges
- [ ] Verified semantic match between visuals and narration across transitions
- [ ] Verified subtitle timing against actual spoken audio at multiple points
