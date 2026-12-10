# WW2 Documentary — Video Editing & Subtitle Presets (V3.0)

## 1. Master Output Specification

| Parameter | Standard Value |
| --- | --- |
| Container | MP4 (`.mp4`) |
| Resolution | `1920x1080` (16:9) |
| Frame Rate | `30 FPS` (`30/1`, constant frame rate) |
| Video Codec | H.264 (`libx264`), High profile, CRF `18–20` |
| Pixel Format | `yuv420p` |
| Audio Codec | AAC (`aac`, 192 kbps, 48 kHz stereo/mono matched cleanly) |
| Streaming Flag | `-movflags +faststart` |
| Duration Sync | Exact match to master audio duration (`|video - audio| <= 0.10s`, zero trailing black, zero audio cutoff) |

---

## 2. Camera Motion & Anti-Jitter Engineering

### Goal
Continuous, subtle, cinema-like camera motion through each engraved scene — never a static slideshow and never jerky integer-pixel stepping.

### Standard Motion Parameters
- **Shot duration:** `15–25 seconds` (flexibly matched to narration phrases/sentences).
- **Zoom range:** `1.00x–1.10x` (subtle, motivated by subject; max `1.12x` only if source image resolution easily supports it without softening).
- **Easing:** Smooth sine / ease-in-out velocity modulation at shot boundaries so motion never snaps or reverses abruptly.
- **Allowed Motions:**
  - `zoom_in`: slow push toward focal subject/object
  - `zoom_out`: slow pull back to reveal wider environment
  - `pan_left` / `pan_right`: slow horizontal drift across architecture/vehicles/maps
  - `pan_up` / `pan_down`: subtle vertical tilt
  - `ken_burns`: gentle combined pan + subtle zoom

### Preventing Stepping / Jitter (CRITICAL — Lesson #4)
FFmpeg's `zoompan` filter rounds crop coordinates to integer pixels at native 1080p, causing visible stepping/shimmer on slow pans/zooms.
**Mandatory Fix in Pipeline (`pipeline/render_documentary.py`):**
- Perform motion via **subpixel floating-point affine sampling** (either supersampled 2x–4x Lanczos / bicubic interpolation in Pillow/OpenCV/Python piped directly into FFmpeg, OR high-res supersampled `scale=7680:-1` before `zoompan` + Lanczos downscale to `1920x1080`).
- Verify smooth subpixel motion by inspecting a real rendered video clip (not just static screenshots!).
- Always enforce full-bleed framing: clamp viewport strictly inside image bounds so **zero black edges** can ever appear during pan/zoom.

### Transitions & Film Texture
- **Primary transition:** Cross dissolve (`0.5–1.0s`, default `0.75s`).
- **Act/Chapter boundary transition:** Gentle fade through black (`0.6–1.0s`) when narratively appropriate.
- **Forbidden transitions:** Glitch, flash, camera shake, neon overlays, modern pop-up cards, animated stickers.
- **Film Texture (Very Subtle):**
  - Light monochrome film grain (`noise=alls=4:allf=t+u` or gentle fine grain).
  - Optional barely-perceptible vignette (`vignette=PI/6`).
  - Keep flicker off or ultra-subtle (`<= 1%` luma drift) so subtitles and fine ink crosshatching never strobe.

---

## 3. Subtitle Specification (Burned-In + Separate SRT)

### Deliverables
1. `05_timeline/subtitles.srt` (clean, standalone UTF-8 SRT file)
2. Hardcoded (burned-in) English subtitles directly into `06_video/final.mp4`

### Visual Design at 1920x1080 (`PlayResX: 1920`, `PlayResY: 1080`)
Always convert SRT to ASS with explicit `PlayResX: 1920` and `PlayResY: 1080` before burning via `ffmpeg -vf "ass=..."`. Never rely on libass default `384x288` virtual resolution (which caused oversized subtitles in earlier builds — Lesson #5).

| ASS Property | Default Preset (1080p) |
| --- | --- |
| Fontname | `DejaVu Sans` or `Liberation Sans` / `Arial` / `Inter` |
| Fontsize | `40` px (within 36–42 px target; verify on actual 1080p frame & mobile scale) |
| PrimaryColour | `&H00FFFFFF` (pure white) |
| OutlineColour | `&H00101010` (near-black thin outline) |
| BackColour | `&H80000000` (subtle soft shadow) |
| Bold | `0` (clean regular weight; `1` only if mobile preview shows thin strokes) |
| BorderStyle | `1` (outline + drop shadow, no opaque box) |
| Outline | `2.2` |
| Shadow | `1.2` |
| Alignment | `2` (bottom-center) |
| MarginL / MarginR | `140` px (safe horizontal margins) |
| MarginV | `62` px (safe distance from bottom edge) |
| Max Lines | **2 lines maximum** (~42–46 chars per line) |

### Synchronization Discipline (Lesson #6)
1. **Priority 1:** Forced alignment between approved `narration.txt` and `narration_master.mp3` (e.g., `faster-whisper` / Whisper word timestamps reconciled strictly against the canonical script so historical names, military units, and punctuation are 100% accurate).
2. **Priority 2 (Fallback only when ASR/forced alignment is unavailable):** Silence-aware proportional timing — MUST be explicitly flagged as `ESTIMATED` in `qc_report.md` and handoff notes, and manually spot-checked at multiple timestamps. Never label stretched/estimated subtitles as word-accurate sync.

---

## 4. Mandatory Pre-Delivery Verification Checklist

Before marking any render `PASS`:
1. `ffprobe` confirms: `1920x1080`, `30 fps`, `h264`, `yuv420p`, `aac`, `+faststart`, audio & video durations match within `0.10s`.
2. Extract and visually inspect actual 1080p frames at **start, transitions, midpoint, and end** to verify:
   - Subtitles are visibly burned into the pixels (not merely a soft track).
   - Subtitle size, bottom margin, 2-line limit, and readability are clean.
   - Zero black borders, zero watermarks/AI text, zero frozen/blank frames.
3. Inspect actual motion clips (beginning, middle, transition boundary, end) to confirm smooth, jitter-free pan/zoom and clean dissolves.
