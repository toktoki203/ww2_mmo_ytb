# Video Quality Control Report — `final.mp4`

- **Automated Status:** `PASS_TECHNICAL_PENDING_VISUAL_REVIEW`
- **Resolution / FPS:** `1920x1080` @ `30.0 FPS`
- **Codecs / Pixel Format:** `h264` (`yuv420p`) + `aac`
- **Faststart (`moov` before `mdat`):** `PASS`
- **Duration:** `922.064s` (video `922.033s`, audio `922.064s`)
- **File Size:** `778.19 MB`

## Extracted 1080p Frames for Visual Inspection
- `01_start` (1.5s): `episodes/WW2-015_Altaussee_Salt_Mine_Monuments_Men/09_quality_control/qc_frames/01_start.png` — mean_luma=98.77, black_border_risk=False
- `02_quarter` (230.52s): `episodes/WW2-015_Altaussee_Salt_Mine_Monuments_Men/09_quality_control/qc_frames/02_quarter.png` — mean_luma=105.95, black_border_risk=False
- `03_mid` (461.03s): `episodes/WW2-015_Altaussee_Salt_Mine_Monuments_Men/09_quality_control/qc_frames/03_mid.png` — mean_luma=70.56, black_border_risk=False
- `04_three_quarter` (691.55s): `episodes/WW2-015_Altaussee_Salt_Mine_Monuments_Men/09_quality_control/qc_frames/04_three_quarter.png` — mean_luma=105.22, black_border_risk=False
- `05_end` (920.56s): `episodes/WW2-015_Altaussee_Salt_Mine_Monuments_Men/09_quality_control/qc_frames/05_end.png` — mean_luma=111.43, black_border_risk=False

## Quantitative Motion Samples
- `start`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 1.037, "max_frame_diff": 1.171, "zero_diff_pairs": 0}`
- `mid`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 10.53, "max_frame_diff": 21.862, "zero_diff_pairs": 0}`
- `end`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 1.83, "max_frame_diff": 2.201, "zero_diff_pairs": 0}`

## Manual Visual & Listening Verification Checklist (Check Before Final PASS)
- [ ] Inspected extracted 1080p frames: burned-in English subtitles visible, readable, max 2 lines, safe margins
- [ ] Inspected actual motion clips (start, transition, mid, end): smooth pan/zoom with zero jitter or black edges
- [ ] Verified semantic match between visuals and narration across transitions
- [ ] Verified subtitle timing against actual spoken audio at multiple points
