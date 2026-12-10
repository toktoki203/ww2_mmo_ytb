# Video Quality Control Report — `final.mp4`

- **Automated Status:** `PASS_TECHNICAL_PENDING_VISUAL_REVIEW`
- **Resolution / FPS:** `1920x1080` @ `30.0 FPS`
- **Codecs / Pixel Format:** `h264` (`yuv420p`) + `aac`
- **Faststart (`moov` before `mdat`):** `PASS`
- **Duration:** `2465.622s` (video `2465.6s`, audio `2465.622s`)
- **File Size:** `1136.73 MB`

## Extracted 1080p Frames for Visual Inspection
- `01_start` (1.5s): `episodes/WW2-006_Operation_Mincemeat/09_quality_control/qc_frames/01_start.png` — mean_luma=165.63, black_border_risk=False
- `02_quarter` (616.41s): `episodes/WW2-006_Operation_Mincemeat/09_quality_control/qc_frames/02_quarter.png` — mean_luma=107.56, black_border_risk=False
- `03_mid` (1232.81s): `episodes/WW2-006_Operation_Mincemeat/09_quality_control/qc_frames/03_mid.png` — mean_luma=87.39, black_border_risk=False
- `04_three_quarter` (1849.22s): `episodes/WW2-006_Operation_Mincemeat/09_quality_control/qc_frames/04_three_quarter.png` — mean_luma=136.44, black_border_risk=False
- `05_end` (2464.12s): `episodes/WW2-006_Operation_Mincemeat/09_quality_control/qc_frames/05_end.png` — mean_luma=134.38, black_border_risk=False

## Quantitative Motion Samples
- `start`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 1.233, "max_frame_diff": 1.628, "zero_diff_pairs": 0}`
- `mid`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 2.146, "max_frame_diff": 2.63, "zero_diff_pairs": 0}`
- `end`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 2.825, "max_frame_diff": 3.539, "zero_diff_pairs": 0}`

## Manual Visual & Listening Verification Checklist (Check Before Final PASS)
- [ ] Inspected extracted 1080p frames: burned-in English subtitles visible, readable, max 2 lines, safe margins
- [ ] Inspected actual motion clips (start, transition, mid, end): smooth pan/zoom with zero jitter or black edges
- [ ] Verified semantic match between visuals and narration across transitions
- [ ] Verified subtitle timing against actual spoken audio at multiple points
