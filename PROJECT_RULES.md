# WW2 Documentary — Project Production Rules (V3.0)

**Channel DNA:** Real History. Forgotten Stories. Unexpected Truths.
**Niche:** Untold Stories of World War II (English documentary, target **under 20 minutes** per episode — ~15–19 minutes, per user preference locked 2026-12-08).
**Target Audience:** International English-speaking viewers interested in military history, logistics, intelligence, wartime engineering, civilian experiences, and lesser-known historical events.

> **Strict Separation:** Do NOT apply Hidden World's modern animation style or assets to this WW2 documentary project.

---

## 1. Content & Editorial Direction

### Content Pillars
1. Forgotten soldiers and heroes
2. German and Japanese perspectives
3. Prisoners of war and human stories
4. Military engineering and logistics
5. Intelligence and secret operations
6. Wartime inventions and industrial production
7. Historical irony
8. Civilian experiences
9. Postwar consequences
10. Unusual but historically documented events

### Editorial Standards
- Start with a concrete situation, object, event, or historical paradox (cold open).
- Deliver fully on the curiosity gap promised in the title.
- Every section must add new facts, causes, consequences, or perspectives.
- End with a meaningful closing reflection directly answering the title's core question.
- **Avoid:** clichés ("let's explore", "little did they know", "in the annals of history"), padding/repetition, overusing "It wasn't X. It was Y.", invented dialogue/thoughts/emotions, or claiming a single unit/invention "decided the entire war" without archival proof.

### Topic Scoring Rubric (100-Point Editorial Scale)
| Criteria | Weight |
| --- | ---: |
| Historical evidence & source quality | 30 |
| Curiosity & storytelling potential | 25 |
| Ability to support a long documentary | 20 |
| English audience relevance | 10 |
| Visual production feasibility | 10 |
| Originality & differentiation | 5 |

- **85–100:** Priority production
- **70–84:** Further research required
- **< 70:** Reject or re-angle
- **No credible historical evidence:** Automatic reject regardless of score.

---

## 2. Historical Research & Fact-Checking

### Source Priority
1. Official military records & declassified archives
2. U.S. National Archives, Library of Congress, National WWII Museum, Imperial War Museums, U.S. Army Center of Military History, Naval History and Heritage Command, Smithsonian, USHMM, Canadian War Museum
3. Peer-reviewed academic research & university archives
4. Verified oral histories, memoirs, and letters with clear provenance

*(Wikipedia may be used only to discover leads and primary references — never as a sole source.)*

### Mandatory Verification Table (`01_research/fact_check.md`)
Every episode must maintain an internal verification table with:
- Claim
- Source (opened and read before citing)
- Date / period
- Scope of applicability
- Confidence level
- Conflicting accounts / limitations

### Non-Negotiable Accuracy Rules
- Never fabricate dialogue, letters, characters, emotions, dates, figures, or URLs.
- Distinguish measured figures, estimates, personal testimony, and historical inference.
- Keep numbers tied strictly to their exact subject and timeframe.
- Do not turn "no record of code being broken" into "mathematically unbreakable".
- Do not turn an operation's objective into a guaranteed outcome.
- Present evidence limits candidly on disputed events.

---

## 3. Narration Script & TTS Standards

- **Minimum length:** > 20,000 English characters (preferred 25,000–30,000+ when warranted by the story).
- Always count exact words and characters via script (`pipeline/script_qc.py`), and state the assumed reading rate (140–155 WPM) for estimated duration.
- **Final video duration is ALWAYS derived from the actual master audio file.**
- Export a clean `02_script/narration.txt` containing **ONLY spoken English text**:
  - Spell out years, dates, and important numbers in natural spoken English.
  - Write military units/designations so TTS pronounces them cleanly.
  - Avoid parentheses, awkward abbreviations, chapter headers, timestamps, camera directions, citations, or production notes.
- Store outlines, sources, verification notes, and counts separately in `02_script/script_outline.md` and `01_research/fact_check.md`.

---

## 4. Voice & Audio Standards

- **Approved Active Voice:** **Microsoft Edge TTS (free) — `en-US-BrianNeural`** (`rate=-4%`, calm, mature, serious documentary narrator, synthesized via `pipeline/generate_audio_brian.py` with native millisecond `WordBoundary` alignment — approved by user on 2026-12-07). *(If the user explicitly supplies a Vbee Brian MP3 for an episode, use that supplied MP3 directly.)*
- Never switch voices or TTS providers without explicit user approval.
- If the user provides an MP3 or timed download link:
  1. Download immediately.
  2. Verify HTTP status, format, container integrity, and decodability via `ffprobe` (never trust `.mp3` extension alone).
  3. Store persistently in `03_audio/narration_master.mp3`.
  4. Run `pipeline/audio_qc.py` to check duration, start/end trims, missing/repeated segments, clipping, noise, abnormal silences, and alignment with `narration.txt`.
- Keep processing minimal and natural. Do not add music or SFX unless requested. Never replace real audio with synthetic placeholder audio.

---

## 5. Visuals, Storyboard, Editing & Subtitles

See dedicated specifications:
- [VISUAL_STYLE_GUIDE.md](VISUAL_STYLE_GUIDE.md)
- [SCRIPTWRITING_GUIDE.md](SCRIPTWRITING_GUIDE.md)
- [EDITING_PRESETS.md](EDITING_PRESETS.md)
- [KNOWN_FAILURES.md](KNOWN_FAILURES.md)

---

## 6. Episode Directory Structure

Each episode lives in its own top-level folder under `episodes/<EPISODE_ID>_<Slug>/`:

```text
episodes/WW2-006_Operation_Mincemeat/
├── 00_brief/
│   ├── episode_brief.md
│   └── production_status.json
├── 01_research/
│   ├── competitor_research.md
│   ├── historical_research.md
│   ├── sources.md
│   └── fact_check.md
├── 02_script/
│   ├── narration.txt
│   └── script_outline.md
├── 03_audio/
│   ├── narration_master.mp3
│   └── audio_qc.md
├── 04_visuals/
│   ├── scene_01.png ... scene_15.png
│   ├── image_prompts.md
│   └── asset_manifest.json
├── 05_timeline/
│   ├── storyboard.md
│   ├── timeline.json
│   └── subtitles.srt
├── 06_video/
│   ├── preview.mp4
│   └── final.mp4
├── 07_thumbnail/
│   ├── thumbnail_A.png
│   └── thumbnail_B.png
├── 08_metadata/
│   ├── youtube_title.txt
│   ├── youtube_description.txt
│   ├── youtube_tags.txt
│   └── chapters.txt
└── 09_quality_control/
    ├── qc_report.md
    └── revision_log.md
```

---

## 7. Autonomous Execution & Handoff Protocol

When given an **Episode ID + Title** (or an audio file for an existing episode):
1. Inspect `EPISODE_REGISTRY.json` and the episode directory to detect the current stage.
2. Resume from the first incomplete stage without redoing approved stages:
   - Research & Fact Check → Script & Script QC → Vbee Brian Audio & Audio QC → Alignment & Storyboard → Visual Generation → Render Preview & Motion/Subtitle QC → Final Render → Thumbnail & Metadata → Full QC Report.
3. Ask the user ONLY when:
   - Essential information is missing,
   - An action incurs cost,
   - Account/API access (e.g., Vbee token) or external publishing permission is needed.
4. Never claim completion while rendering/uploading is still running, never claim to have inspected video/audio that was not actually inspected, and **never upload to YouTube until the user explicitly approves the episode**.
5. **Approval-Gated YouTube Publishing (`know_about_history`):** Once the user explicitly approves an episode's final MP4, thumbnail, and metadata, upload automatically via `pipeline/youtube_upload.py` to the authorized YouTube channel **`know_about_history`** (verifying channel identity before upload, attaching title, description, chapters, tags, and approved thumbnail, and saving `08_metadata/youtube_upload_receipt.json`).
6. Every final handoff must state: Episode ID & title, actual duration, resolution/FPS, verified deliverable paths/links (including YouTube Studio/video URL if uploaded), and any remaining limitations.
