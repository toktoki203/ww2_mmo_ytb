# Video Quality Control Report — `final.mp4`

- **Automated Status:** `PASS_TECHNICAL_PENDING_VISUAL_REVIEW`
- **Resolution / FPS:** `1920x1080` @ `30.0 FPS`
- **Codecs / Pixel Format:** `h264` (`yuv420p`) + `aac`
- **Faststart (`moov` before `mdat`):** `PASS`
- **Duration:** `1238.5s` (video `1238.467s`, audio `1238.5s`)
- **File Size:** `1075.54 MB`

## Extracted 1080p Frames for Visual Inspection
- `01_start` (1.5s): `episodes/WW2-007_Boeing_Wonderland_Fake_Town/09_quality_control/qc_frames/01_start.png` — mean_luma=112.11, black_border_risk=False
- `02_quarter` (309.62s): `episodes/WW2-007_Boeing_Wonderland_Fake_Town/09_quality_control/qc_frames/02_quarter.png` — mean_luma=109.65, black_border_risk=False
- `03_mid` (619.25s): `episodes/WW2-007_Boeing_Wonderland_Fake_Town/09_quality_control/qc_frames/03_mid.png` — mean_luma=124.69, black_border_risk=False
- `04_three_quarter` (928.88s): `episodes/WW2-007_Boeing_Wonderland_Fake_Town/09_quality_control/qc_frames/04_three_quarter.png` — mean_luma=123.54, black_border_risk=False
- `05_end` (1237.0s): `episodes/WW2-007_Boeing_Wonderland_Fake_Town/09_quality_control/qc_frames/05_end.png` — mean_luma=118.68, black_border_risk=False

## Quantitative Motion Samples
- `start`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 1.084, "max_frame_diff": 1.223, "zero_diff_pairs": 0}`
- `mid`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 1.555, "max_frame_diff": 1.741, "zero_diff_pairs": 0}`
- `end`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 2.622, "max_frame_diff": 2.931, "zero_diff_pairs": 0}`

## Manual Visual & Listening Verification Checklist (Check Before Final PASS)
- [ ] Inspected extracted 1080p frames: burned-in English subtitles visible, readable, max 2 lines, safe margins
- [ ] Inspected actual motion clips (start, transition, mid, end): smooth pan/zoom with zero jitter or black edges
- [ ] Verified semantic match between visuals and narration across transitions
- [ ] Verified subtitle timing against actual spoken audio at multiple points
