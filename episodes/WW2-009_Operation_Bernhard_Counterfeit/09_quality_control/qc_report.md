# Video Quality Control Report — `final.mp4`

- **Automated Status:** `PASS_TECHNICAL_PENDING_VISUAL_REVIEW`
- **Resolution / FPS:** `1920x1080` @ `30.0 FPS`
- **Codecs / Pixel Format:** `h264` (`yuv420p`) + `aac`
- **Faststart (`moov` before `mdat`):** `PASS`
- **Duration:** `1387.392s` (video `1387.333s`, audio `1387.392s`)
- **File Size:** `1218.16 MB`

## Extracted 1080p Frames for Visual Inspection
- `01_start` (1.5s): `episodes/WW2-009_Operation_Bernhard_Counterfeit/09_quality_control/qc_frames/01_start.png` — mean_luma=107.94, black_border_risk=False
- `02_quarter` (346.85s): `episodes/WW2-009_Operation_Bernhard_Counterfeit/09_quality_control/qc_frames/02_quarter.png` — mean_luma=101.81, black_border_risk=False
- `03_mid` (693.7s): `episodes/WW2-009_Operation_Bernhard_Counterfeit/09_quality_control/qc_frames/03_mid.png` — mean_luma=111.09, black_border_risk=False
- `04_three_quarter` (1040.54s): `episodes/WW2-009_Operation_Bernhard_Counterfeit/09_quality_control/qc_frames/04_three_quarter.png` — mean_luma=100.74, black_border_risk=False
- `05_end` (1385.89s): `episodes/WW2-009_Operation_Bernhard_Counterfeit/09_quality_control/qc_frames/05_end.png` — mean_luma=107.42, black_border_risk=False

## Quantitative Motion Samples
- `start`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 1.164, "max_frame_diff": 1.275, "zero_diff_pairs": 0}`
- `mid`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 2.268, "max_frame_diff": 2.648, "zero_diff_pairs": 0}`
- `end`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 2.307, "max_frame_diff": 2.963, "zero_diff_pairs": 0}`

## Manual Visual & Listening Verification Checklist (Check Before Final PASS)
- [ ] Inspected extracted 1080p frames: burned-in English subtitles visible, readable, max 2 lines, safe margins
- [ ] Inspected actual motion clips (start, transition, mid, end): smooth pan/zoom with zero jitter or black edges
- [ ] Verified semantic match between visuals and narration across transitions
- [ ] Verified subtitle timing against actual spoken audio at multiple points
