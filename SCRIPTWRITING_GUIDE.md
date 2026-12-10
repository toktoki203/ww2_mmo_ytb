# WW2 Documentary — Scriptwriting & TTS Guide (V3.0)

## 1. Voice, Tone & Style

- **Language:** Natural, idiomatic documentary English written specifically for the ear (not an academic essay or Wikipedia summary).
- **Target Narrator:** Vbee English — **Brian** (calm, mature, authoritative, measured pace ~140–155 WPM).
- **Length Requirement:**
  - **Hard minimum:** > 20,000 English characters in `02_script/narration.txt`.
  - **Preferred range:** 25,000–30,000+ characters (~25–40 minutes depending on final Brian pacing).
  - Never pad length with repetitive recaps; earn length through archival depth, chronology, logistics, technical specifics, and documented human consequences.

---

## 2. Nine-Act Documentary Structure

1. **ACT 1 — Cold Open:** Open immediately with the sharpest concrete detail, object, event, or paradox. Never open with a channel greeting or generic overview of WW2.
2. **ACT 2 — Historical Context:** Provide the essential strategic, political, economic, or geographic background needed to understand the stakes.
3. **ACT 3 — The Problem:** Define the operational constraint, bottleneck, intelligence gap, or crisis facing the people/organizations involved.
4. **ACT 4 — The Decision:** Explain why an unusual, risky, or counterintuitive course of action was chosen.
5. **ACT 5 — The Story Unfolds:** Trace execution chronologically with concrete evidence, dates, places, and verifiable specifics.
6. **ACT 6 — The Turning Point:** Reveal the pivotal discovery, technical breakthrough, mistake, or shift that defines the episode.
7. **ACT 7 — The Consequences:** Examine verified outcomes, ripple effects, and real-world limits of what occurred.
8. **ACT 8 — Historical Legacy:** Explain what survived, what was declassified later, or why historians still study this event.
9. **ACT 9 — Final Reflection:** Close with a concrete, grounded takeaway that directly answers the promise in the title.

---

## 3. Anti-AI-Slop & Editorial Guardrails

### Avoid / Strictly Limit
- "Little did they know..."
- "What happened next changed everything..."
- "In the annals of history..."
- "This was not just a story of..."
- "Imagine a world where..."
- "But the real story was far more shocking..."
- Repetitive rhetorical patterns like "It wasn't X. It was Y."
- Generic narrator prompts ("Let's dive in", "Join us as we explore").
- Overuse of em-dashes, choppy one-line fragments, or rhetorical questions stacked back-to-back.
- Fabricated inner monologues, emotions, or quotes not attested in sources.

### Retention Discipline
- Every paragraph must introduce new evidence, cause, consequence, or perspective.
- Transition naturally between acts using narrative questions grounded in facts — never artificially withhold answers just to stretch runtime.
- Alternate macro strategic scale with tangible physical details (documents, machinery, supply tonnage, specific places).

---

## 4. TTS-Clean Formatting Rules (`02_script/narration.txt`)

`narration.txt` must be 100% ready for direct paste/API ingestion into Vbee Brian:

- **Spoken text ONLY.** Zero titles, zero chapter headings (unless explicitly meant to be spoken, default: exclude), zero timestamps, zero `[SCENE]` or `(pause)` cues, zero footnotes/citations, zero URLs, zero Markdown formatting (`#`, `*`, `_`, `>`).
- **Numbers & Dates:** Write important years, dates, and figures in clean spoken English where TTS could misread them (e.g., `nineteen forty-three`, `April thirtieth, nineteen forty-three`, `two hundred thousand`), or verify pronunciation carefully before full render.
- **Military Units & Designations:** Expand ambiguous abbreviations so Brian reads them naturally (e.g., `Twenty-Third Headquarters Special Troops` instead of `23rd HQ Sp Trps`; `British Naval Intelligence` instead of `NID`).
- **Sentence Rhythm:** Vary sentence length naturally for spoken cadence; use clean paragraph breaks to create subtle narrator breathing pauses.
- **Parentheses & Slashes:** Avoid `( ... )`, `/`, and nested punctuation that confuse TTS prosody.
- **Pronunciation Pre-Check:** List tricky proper nouns, German/Japanese/foreign place names, and technical terms in `02_script/script_outline.md` and verify pronunciation before full audio synthesis.

---

## 5. Title Formulas & SEO Guidelines

### Preferred Title Structures
- `Why [Historical Subject] Did [Unexpected Action]`
- `What [Historical Subject] Discovered About [Event]`
- `How [Person or Organization] Changed [Historical Outcome]`
- `The [Object or Person] That [Unexpected Result]`
- `What Happened to [Historical Subject] After WWII`
- `When [Historical Subject] Faced [Unexpected Situation]`

### Title Rules
- Clear subject + unexpected outcome or question, front-loaded with primary keywords.
- Accessible to non-specialists without sacrificing historical accuracy.
- No clickbait hype (`SHOCKED`, `INSANE`, `TERRIFIED`, `HORRIFYING`), no unverified statistics, no exaggerated "won the whole war" claims.
- Produce 3–5 A/B title options in `08_metadata/youtube_title.txt`, clearly marking the recommended primary title and rationale.
