# WW2 Documentary Production Engine (V3.0)

Reusable production rules, quality-control guardrails, and Python + FFmpeg automation pipeline for long-form English World War II documentaries (**Real History. Forgotten Stories. Unexpected Truths.**).

## Documentation & Self-Learning Rulebook
- [PROJECT_RULES.md](PROJECT_RULES.md) — Editorial DNA, research/fact-checking rules, TTS & audio standards, episode directory layout, autonomous execution protocol
- [VISUAL_STYLE_GUIDE.md](VISUAL_STYLE_GUIDE.md) — Black & White Vintage Ink Engraving style, default no-people framing, semantic mapping, Thumbnail DNA
- [SCRIPTWRITING_GUIDE.md](SCRIPTWRITING_GUIDE.md) — 9-Act structure, >20,000 character target, anti-AI-slop rules, Vbee Brian TTS cleanliness
- [EDITING_PRESETS.md](EDITING_PRESETS.md) — 1080p/30fps H.264/AAC `+faststart`, subpixel camera motion, explicit `1920x1080` ASS burned-in subtitles
- [KNOWN_FAILURES.md](KNOWN_FAILURES.md) — Permanent pipeline guardrails for lessons learned from WW2-001 through WW2-005
- [EPISODE_REGISTRY.json](EPISODE_REGISTRY.json) — Canonical registry of episodes
- [REVISION_LOG.md](REVISION_LOG.md) — Pipeline & rulebook change history

## Reusable Pipeline (`pipeline/`)

| Script | Purpose |
| --- | --- |
| `pipeline/init_episode.py` | Scaffold standardized 10-folder episode directory & register in `EPISODE_REGISTRY.json` |
| `pipeline/competitor_score.py` | Calculate competitor Outlier Score / Views Per Day & 100-point Topic Score |
| `pipeline/script_qc.py` | Verify >20,000 chars, WPM duration estimates, TTS cleanliness & anti-AI-slop rules |
| `pipeline/audio_qc.py` | `ffprobe`/`ffmpeg` decode integrity, exact duration, loudness/clipping, silences & script WPM cross-check |
| `pipeline/align_subtitles.py` | `faster-whisper` word alignment reconciled to canonical `narration.txt` → 2-line `subtitles.srt` |
| `pipeline/render_documentary.py` | Floating-point subpixel Ken Burns pan/zoom, dissolves, grain/vignette, burned-in 1080p ASS subtitles, atomic MP4 export |
| `pipeline/video_qc.py` | Automated `ffprobe` spec check, `+faststart` box verification, 1080p frame extraction & motion activity audit |
| `pipeline/youtube_upload.py` | Approval-gated YouTube Data API v3 uploader locked to channel `know_about_history` (with preflight QC, thumbnail, captions & receipt) |

## Quick Usage

```bash
# 1. Initialize a new episode workspace
python3 pipeline/init_episode.py --id WW2-006 --title "How a Dead Man Fooled German Military Intelligence in 1943"

# 2. Audit Vbee-ready narration script (>20,000 chars)
python3 pipeline/script_qc.py episodes/WW2-006_*/02_script/narration.txt

# 3. Audit Brian master audio
python3 pipeline/audio_qc.py episodes/WW2-006_*/03_audio/narration_master.mp3 \
  --script episodes/WW2-006_*/02_script/narration.txt \
  --report episodes/WW2-006_*/03_audio/audio_qc.md

# 4. Align subtitles against canonical script
python3 pipeline/align_subtitles.py \
  --audio episodes/WW2-006_*/03_audio/narration_master.mp3 \
  --script episodes/WW2-006_*/02_script/narration.txt \
  --out-srt episodes/WW2-006_*/05_timeline/subtitles.srt \
  --out-report episodes/WW2-006_*/05_timeline/alignment_report.json

# 5. Render preview or final 1080p/30fps MP4 with burned-in subtitles
python3 pipeline/render_documentary.py \
  --timeline episodes/WW2-006_*/05_timeline/timeline.json \
  --audio episodes/WW2-006_*/03_audio/narration_master.mp3 \
  --srt episodes/WW2-006_*/05_timeline/subtitles.srt \
  --out episodes/WW2-006_*/06_video/final.mp4

# 6. Run automated technical & motion QC
python3 pipeline/video_qc.py episodes/WW2-006_*/06_video/final.mp4 \
  --qc-dir episodes/WW2-006_*/09_quality_control

# 7. Verify YouTube OAuth connection to `know_about_history`
python3 pipeline/youtube_upload.py verify-channel --expected-channel know_about_history

# 8. Upload ONLY after explicit user approval (dry-run first, default privacy=private)
python3 pipeline/youtube_upload.py upload \
  --episode-dir episodes/WW2-006_* \
  --confirm-approved \
  --privacy private
```
