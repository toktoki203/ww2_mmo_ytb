# Video Quality Control Report — `final.mp4`

- **Automated Status:** `PASS_TECHNICAL_PENDING_VISUAL_REVIEW`
- **Resolution / FPS:** `1920x1080` @ `30.0 FPS`
- **Codecs / Pixel Format:** `h264` (`yuv420p`) + `aac`
- **Faststart (`moov` before `mdat`):** `PASS`
- **Duration:** `1475.854s` (video `1475.833s`, audio `1475.854s`)
- **File Size:** `1266.87 MB`

## Extracted 1080p Frames for Visual Inspection
- `01_start` (1.5s): `episodes/WW2-008_Colditz_Castle_Glider/09_quality_control/qc_frames/01_start.png` — mean_luma=102.89, black_border_risk=False
- `02_quarter` (368.96s): `episodes/WW2-008_Colditz_Castle_Glider/09_quality_control/qc_frames/02_quarter.png` — mean_luma=92.36, black_border_risk=False
- `03_mid` (737.93s): `episodes/WW2-008_Colditz_Castle_Glider/09_quality_control/qc_frames/03_mid.png` — mean_luma=102.4, black_border_risk=False
- `04_three_quarter` (1106.89s): `episodes/WW2-008_Colditz_Castle_Glider/09_quality_control/qc_frames/04_three_quarter.png` — mean_luma=102.95, black_border_risk=False
- `05_end` (1474.35s): `episodes/WW2-008_Colditz_Castle_Glider/09_quality_control/qc_frames/05_end.png` — mean_luma=102.01, black_border_risk=False

## Quantitative Motion Samples
- `start`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 0.998, "max_frame_diff": 1.138, "zero_diff_pairs": 0}`
- `mid`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 1.588, "max_frame_diff": 1.692, "zero_diff_pairs": 0}`
- `end`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 1.872, "max_frame_diff": 2.15, "zero_diff_pairs": 0}`

## Manual Visual & Listening Verification Checklist (Check Before Final PASS)
- [ ] Inspected extracted 1080p frames: burned-in English subtitles visible, readable, max 2 lines, safe margins
- [ ] Inspected actual motion clips (start, transition, mid, end): smooth pan/zoom with zero jitter or black edges
- [ ] Verified semantic match between visuals and narration across transitions
- [ ] Verified subtitle timing against actual spoken audio at multiple points
