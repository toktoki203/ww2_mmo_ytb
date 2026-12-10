# Video Quality Control Report — `final.mp4`

- **Automated Status:** `PASS_TECHNICAL_PENDING_VISUAL_REVIEW`
- **Resolution / FPS:** `1920x1080` @ `30.0 FPS`
- **Codecs / Pixel Format:** `h264` (`yuv420p`) + `aac`
- **Faststart (`moov` before `mdat`):** `PASS`
- **Duration:** `1231.324s` (video `1231.267s`, audio `1231.324s`)
- **File Size:** `1057.87 MB`

## Extracted 1080p Frames for Visual Inspection
- `01_start` (1.5s): `episodes/WW2-011_Operation_PLUTO_Channel_Pipelines/09_quality_control/qc_frames/01_start.png` — mean_luma=119.73, black_border_risk=False
- `02_quarter` (307.83s): `episodes/WW2-011_Operation_PLUTO_Channel_Pipelines/09_quality_control/qc_frames/02_quarter.png` — mean_luma=115.11, black_border_risk=False
- `03_mid` (615.66s): `episodes/WW2-011_Operation_PLUTO_Channel_Pipelines/09_quality_control/qc_frames/03_mid.png` — mean_luma=117.94, black_border_risk=False
- `04_three_quarter` (923.49s): `episodes/WW2-011_Operation_PLUTO_Channel_Pipelines/09_quality_control/qc_frames/04_three_quarter.png` — mean_luma=120.7, black_border_risk=False
- `05_end` (1229.82s): `episodes/WW2-011_Operation_PLUTO_Channel_Pipelines/09_quality_control/qc_frames/05_end.png` — mean_luma=120.26, black_border_risk=False

## Quantitative Motion Samples
- `start`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 1.26, "max_frame_diff": 1.349, "zero_diff_pairs": 0}`
- `mid`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 3.455, "max_frame_diff": 6.381, "zero_diff_pairs": 0}`
- `end`: `{"ok": true, "sampled_frames": 20, "mean_frame_diff": 2.911, "max_frame_diff": 3.578, "zero_diff_pairs": 0}`

## Manual Visual & Listening Verification Checklist (Check Before Final PASS)
- [ ] Inspected extracted 1080p frames: burned-in English subtitles visible, readable, max 2 lines, safe margins
- [ ] Inspected actual motion clips (start, transition, mid, end): smooth pan/zoom with zero jitter or black edges
- [ ] Verified semantic match between visuals and narration across transitions
- [ ] Verified subtitle timing against actual spoken audio at multiple points
