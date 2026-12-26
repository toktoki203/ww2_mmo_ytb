# Video Quality Control Report — `final.mp4`

- **Automated Status:** `PASS_TECHNICAL_PENDING_VISUAL_REVIEW`
- **Resolution / FPS:** `1920x1080` @ `30.0 FPS`
- **Codecs / Pixel Format:** `h264` (`yuv420p`) + `aac`
- **Faststart (`moov` before `mdat`):** `PASS`
- **Duration:** `987.728s` (video `987.6s`, audio `987.728s`)
- **File Size:** `1200.52 MB`

## Extracted 1080p Frames for Visual Inspection
- `01_start` (1.5s): `episodes/WW2-017_VT_Proximity_Fuze/09_quality_control/qc_frames/01_start.png` — mean_luma=120.77, black_border_risk=False
- `02_quarter` (246.93s): `episodes/WW2-017_VT_Proximity_Fuze/09_quality_control/qc_frames/02_quarter.png` — mean_luma=95.69, black_border_risk=False
- `03_mid` (493.86s): `episodes/WW2-017_VT_Proximity_Fuze/09_quality_control/qc_frames/03_mid.png` — mean_luma=140.94, black_border_risk=False
- `04_three_quarter` (740.8s): `episodes/WW2-017_VT_Proximity_Fuze/09_quality_control/qc_frames/04_three_quarter.png` — mean_luma=145.69, black_border_risk=False
- `05_end` (986.23s): `episodes/WW2-017_VT_Proximity_Fuze/09_quality_control/qc_frames/05_end.png` — mean_luma=93.34, black_border_risk=False

## Quantitative Motion Samples
- `start`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 7.845, "max_frame_diff": 8.259, "zero_diff_pairs": 0}`
- `mid`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 2.68, "max_frame_diff": 3.441, "zero_diff_pairs": 0}`
- `end`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 2.792, "max_frame_diff": 2.975, "zero_diff_pairs": 0}`

## Manual Visual & Listening Verification Checklist (Check Before Final PASS)
- [ ] Inspected extracted 1080p frames: burned-in English subtitles visible, readable, max 2 lines, safe margins
- [ ] Inspected actual motion clips (start, transition, mid, end): smooth pan/zoom with zero jitter or black edges
- [ ] Verified semantic match between visuals and narration across transitions
- [ ] Verified subtitle timing against actual spoken audio at multiple points
