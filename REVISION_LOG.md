# WW2 Documentary — Production Revision Log

## 2026-12-07 — Engine V3.0 Bootstrap
- Initialized repository structure for WW2 Documentary Production Agent V3.0.
- Codified production standards in `PROJECT_RULES.md`, `VISUAL_STYLE_GUIDE.md`, `SCRIPTWRITING_GUIDE.md`, `EDITING_PRESETS.md`, `KNOWN_FAILURES.md`, and `EPISODE_REGISTRY.json`.
- Built reusable Python + FFmpeg automation pipeline under `pipeline/`:
  - `init_episode.py` — Episode scaffolding & registry management
  - `competitor_score.py` — Competitor outlier scoring & 100-pt topic rubric calculator
  - `script_qc.py` — Narration character/word count, WPM duration estimate, TTS cleanliness & anti-AI-slop linter
  - `audio_qc.py` — FFprobe/FFmpeg decodability, exact duration, peak/clipping & silence diagnostics
  - `align_subtitles.py` — Forced/ASR alignment against canonical `narration.txt` with 2-line caption formatting & honest sync-mode metadata
  - `render_documentary.py` — Subpixel-smooth Ken Burns pan/zoom renderer with cross-dissolves, subtle film grain/vignette, explicit 1920x1080 ASS burned-in subtitles, H.264 `yuv420p` 30fps AAC `+faststart`
  - `video_qc.py` — Automated FFprobe compliance audit, frame extraction (start/transition/mid/end), motion-clip sampling & QC report generation
- Verified pipeline end-to-end with synthetic smoke test.

## 2026-12-07 — Visual Prompt Lock & Approval-Gated YouTube Publisher (`know_about_history`)
- Locked canonical image prompt in `VISUAL_STYLE_GUIDE.md`: pure black-and-white monochrome grayscale copperplate ink engraving (explicitly avoiding sepia/yellow/brown tints), allowing historically verified characters with realistic human anatomy and period-accurate attire/equipment.
- Added `pipeline/youtube_upload.py` (Google YouTube Data API v3 OAuth2) with hard approval gate (`--confirm-approved`), channel lock verifying `know_about_history`, preflight `ffprobe`/`+faststart` validation, resumable upload, thumbnail & optional SRT upload, and receipt logging.
- Updated `.gitignore` to strictly block any OAuth client secrets or token files from entering git.

## 2026-12-07 — Pure B&W Vintage Normalizer & Free Microsoft Brian TTS (`en-US-BrianNeural`)
- Added `pipeline/normalize_visual.py` to strip all sepia/yellow chroma (`R==G==B`), auto-crop accidental outer paper borders to full-bleed `1920x1080`, and add subtle realistic archival print texture. Enforced grayscale lock inside `pipeline/render_documentary.py` as well (Lesson #11 in `KNOWN_FAILURES.md`).
- Added `pipeline/generate_audio_brian.py` using free Microsoft Edge TTS (`en-US-BrianNeural`, `-4%` rate) per explicit user approval, outputting `narration_master.mp3` with WAV-exact concatenation and millisecond `WordBoundary` `subtitles.srt`.
- Added `pipeline/generate_visual_gemini.py` ready for Gemini Image API (`generativelanguage.googleapis.com`) once a billing-enabled key is active.

## 2026-12-08 — Full Batch Production & Scheduling Complete (WW2-006 through WW2-015)
- Completed OpenCV AVX2 chunked rendering (`--preset superfast --crf 25` for WW2-007→WW2-015; `--preset veryfast --crf 24` for WW2-006), technical `video_qc.py` (0 errors, 0 warnings, `zero_diff_pairs=0`, `faststart=true`), and mandatory 3-frame visual QC on all 10 episodes.
- Uploaded and scheduled all 10 episodes sequentially onto `Know_About_History` (`@know_about_history`, `UCdWogGpeerFYFMMwFrdcK1w`) from **Dec 9 to Dec 18, 2026 (ICT)** alternating `03:00 VN (15:00 EST)` and `09:00 VN (21:00 EST)`, with unified channel short description, `categoryId=22`, custom pure-B&W `thumbnail_A.png`, and 3-way A/B/C testing titles in `AB_TEST_TITLES_ALL_10.md`:
  1. `WW2-006`: `m202UdBfXjQ` — 2026-12-09 03:00 VN (`2026-12-08T20:00:00Z`)
  2. `WW2-007`: `0lZDql_xoSM` — 2026-12-10 09:00 VN (`2026-12-10T02:00:00Z`)
  3. `WW2-008`: `c1cJweJxN_M` — 2026-12-11 03:00 VN (`2026-12-10T20:00:00Z`)
  4. `WW2-009`: `N0aM8RUy2q4` — 2026-12-12 09:00 VN (`2026-12-12T02:00:00Z`)
  5. `WW2-010`: `yZPlU5dWuXM` — 2026-12-13 03:00 VN (`2026-12-12T20:00:00Z`)
  6. `WW2-011`: `zJRtUITEU9Q` — 2026-12-14 09:00 VN (`2026-12-14T02:00:00Z`)
  7. `WW2-012`: `BKVXnJ-sw4c` — 2026-12-15 03:00 VN (`2026-12-14T20:00:00Z`)
  8. `WW2-013`: `CLTwHDhzWzU` — 2026-12-16 09:00 VN (`2026-12-16T02:00:00Z`)
  9. `WW2-014`: `QK2_r0hTr4E` — 2026-12-17 03:00 VN (`2026-12-16T20:00:00Z`)
  10. `WW2-015`: `vdyhV28n8o0` — 2026-12-18 09:00 VN (`2026-12-18T02:00:00Z`)
