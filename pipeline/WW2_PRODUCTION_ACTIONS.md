# WW2 render, review, and publication through GitHub Actions

The two workflows separate media rendering from publication. A render request
creates an immutable artifact for inspection. A later publication request binds
that exact artifact to an actual visual/audio review and the approved schedule.
Adding these workflows alone does not render or publish an episode.

The only allowed repository is `toktoki203/ww2_mmo_ytb`, on `main`. The publisher
requires channel `UCdWogGpeerFYFMMwFrdcK1w` / `know_about_history`, category **22**,
and the existing `YOUTUBE_OAUTH_JSON` repository secret. Credentials are passed
only to the private upload and finalization steps; they are never placed in a
request, bundle, checkpoint, or log. The weekly audit workflow is unchanged.

## 1. Stage real render inputs

Supply all twelve approved, normalized PNG scenes and a real approved thumbnail.
Scenes must be at least 1920×1080, 16:9, and pure monochrome. The thumbnail must
be a valid 16:9 PNG, at least 1280×720, and at most 2 MiB. The helper does not
invent missing images, make a thumbnail, or assert that an image was reviewed.

The preferred `audio_mode: brian_in_runner` synthesizes **new** narration inside
the runner from the already-public corrected script. It runs the existing
`generate_audio_brian.py` with `en-US-BrianNeural` and `--rate=-4%`, using pinned
`edge-tts==7.4.2`. The new MP3, SRT, and WordBoundary timestamps are generated
together in an empty temporary work directory. Raw service retry output is
captured and suppressed so temporary service URLs do not enter public logs.

For WW2-016, use the corrected public narration, `04_visuals/scenes_spec.json`,
and `05_timeline/scene_map_plan.json` in
`episodes/WW2-016_Battle_off_Samar_Taffy3/`. The original private Drive/local MP3
is preserved and is **not** a source input, Git object to publish, or artifact.
The committed prepared SRT and timing JSON remain reference material; synthesis
mode does not hash, copy, read, or reuse them as render inputs.

The mapper compares the full newly timed transcript to the canonical script,
then resolves the actual semantic anchors against that new timing. It rebuilds
the scene map and timeline with all twelve scenes and continuous coverage of
the measured new audio duration. Duration and shot count are measured after
synthesis; the original 17:40.464 / 63-shot reference is not a promised CI result.
Rendering retains `superfast`, CRF 25, 1920×1080, and 30 fps.

The production request may point to files inside its canonical episode folder,
`handoff_assets/WW2-NNN/`, or `production_inputs/WW2-NNN/`. Every input is pinned
by SHA-256. Commit only media that is authorized for this repository: the repo
is public, and its Actions artifacts are accessible to users who can read the
repository. Do not put private Drive download links or signed URLs in Git.

After the actual public script, plan/spec, metadata, twelve normalized scenes,
and thumbnail exist locally, prepare a request. Change `--scene-dir` and
`--thumbnail-file` to their real approved locations. No MP3 argument is needed:

```bash
python -B pipeline/ww2_render_bundle.py make-render-request \
  --episode-id WW2-016 \
  --episode-dir episodes/WW2-016_Battle_off_Samar_Taffy3 \
  --audio-mode brian_in_runner \
  --thumbnail-file production_inputs/WW2-016/thumbnail_A.png \
  --scene-dir production_inputs/WW2-016 \
  --timeline-mode semantic_anchors \
  --out production/render_requests/WW2-016.json
```

The command refuses missing inputs and an existing output request. The generated
JSON contains `schema_version`, `episode_id`, `episode_dir`, `timeline_mode`,
`audio_mode`, `thumbnail_file`, `scene_files` (`scene_01` through `scene_12`), and
`input_sha256` for the exact input set. `brian_in_runner` is the default and
rejects an `audio_file` or old timing override. Do not hand-copy a prior episode's
hashes or timing values.

The same `semantic_anchors` mode supports the approved WW2-017 through WW2-024
episodes after each has its own real script, `scene_map_plan.json` anchors,
`scenes_spec.json`, metadata, twelve images, and thumbnail. The mapper accepts
the explicit episode ID and rejects missing plans or another episode's plan.
Those future inputs remain incomplete; the workflow does not fabricate them.
The original `ww2_016_semantic` mode remains a 016-only compatibility alias.

`fixed_repository_input` is retained only for a separately and explicitly
permitted repository audio input. It requires `--audio-file`,
`--confirm-repository-audio-permitted`, and a nonempty safe
`--audio-permission-reference`; the request records this permission. It also
requires that audio's matching committed WordBoundary timestamps and SRT. This
option does not authorize publication of the current private Drive/local MP3.
Only this fixed mode may use `provided_scene_map` with existing absolute timing.
The fixed 016 compatibility path retains its original 63-shot assertion.

Commit the inputs and **one** render request to `main`. Only changes under
`production/render_requests/WW2-*.json` trigger the render workflow. A manual
workflow dispatch can instead specify the already committed request path. A
push changing multiple render requests is rejected so each run has one episode.

## 2. Review the exact render artifact

The successful render produces:

| Path in artifact | Purpose |
| --- | --- |
| `final.mp4` | Final 1080p video with the actual render narration |
| `thumbnail_A.png` | Supplied thumbnail |
| `subtitles.srt` | English captions generated with the new narration in synthesis mode |
| `metadata/youtube_title.txt` | Final title |
| `metadata/youtube_description.txt` | Exact canonical description bytes |
| `metadata/youtube_tags.txt` | Final tags |
| `qc/video_qc.json` | Technical, frame, and motion checks |
| `qc/frames/01_start.png` … `05_end.png` | Five extracted full-resolution frames |
| `build_manifest.json` | Source commit, input hashes, render settings, media hashes, and file inventory |

The artifact is named `ww2-render-WW2-NNN-RUN_ID-RUN_ATTEMPT`. Record the **actual**
artifact ID, run ID, run attempt, artifact digest (`sha256:…`), and source commit
from GitHub. Download and unpack that artifact; do not substitute a new local
render. No raw source images, master audio, or repository checkout are included
in the artifact by this workflow. The release gate also rejects an added raw
master MP3 even if someone includes its hash in a request.

`build_manifest.json` records the actual source-audio hash and duration. Its
`audio_source` object records the selected mode, exact voice/rate, script hash,
audio hash, timestamp hash, and SRT hash. Synthesis mode additionally records
`source: synthesized_from_public_repository_script`, generator path/source hash,
and the pinned Edge TTS version. The generated master MP3 and timing JSON remain
in temporary runner work; only the resulting video and regenerated SRT are
included in the review bundle. No old audio or timing reference is substituted.

Before mapping or rendering, `audio_qc.audit_audio` checks the actual render MP3
against its script, including decode integrity, duration, measured loudness,
silence intervals, format, and pacing. Errors, warnings, missing loudness
measurements, or abnormal silences stop the build. Sanitized measured fields
and audio/script hashes are recorded under `audio_source.audio_qc`; file paths
and raw diagnostics are omitted. A PASS on the original reference recording is
never inherited by newly synthesized narration.

Technical QC requires all five frames, clean error/warning lists, valid motion
samples, the expected codecs/dimensions/frame rate, and matching audio duration.
The manifest explicitly remains `PENDING_ACTUAL_VISUAL_AND_AUDIO_REVIEW`.

Inspect the actual video and thumbnail before creating a PASS receipt. Check
the beginning, middle, and end at full resolution, subtitle readability and
timing, scene/narration alignment, motion in playback, audible narration, and
historical accuracy. The five sampled images alone cannot establish audio or
subtitle synchronization. Confirm the title, tags, and exact approved
description. Review the packaged files that the next step will hash.

Store the completed review at a path such as
`production/reviews/WW2-016-render-RUN_ID.json`. The schema is:

```json
{
  "schema_version": 1,
  "episode_id": "WW2-016",
  "decision": "PASS",
  "reviewer": "actual reviewer identity",
  "reviewed_at_utc": "actual UTC review time",
  "video_sha256": "SHA256 of the artifact final.mp4",
  "thumbnail_sha256": "SHA256 of the artifact thumbnail_A.png",
  "build_manifest_sha256": "SHA256 of the artifact build_manifest.json",
  "frames": {
    "01_start": "SHA256 of qc/frames/01_start.png",
    "03_mid": "SHA256 of qc/frames/03_mid.png",
    "05_end": "SHA256 of qc/frames/05_end.png"
  },
  "checks": {
    "visual_content": true,
    "subtitle_readability": true,
    "subtitle_sync": true,
    "semantic_alignment": true,
    "motion_playback": true,
    "audio_listening": true,
    "historical_accuracy": true,
    "thumbnail": true
  }
}
```

This is documentation, **not an approval receipt**. Enter each `true` and PASS
only after the corresponding real inspection. Hashes can be calculated with
`sha256sum` or Python `hashlib.file_digest`; record the bytes from the downloaded
artifact. A missing, future-dated, incomplete, or stale review blocks publication.

## 3. Prepare and commit the publication request

Use actual artifact metadata in these command arguments. Replace the uppercase
placeholders with values retrieved from the successful render run:

```bash
python -B pipeline/ww2_render_bundle.py make-publish-request \
  --episode-id WW2-016 \
  --package-root /absolute/path/to/unpacked-render-artifact \
  --review production/reviews/WW2-016-render-RUN_ID.json \
  --artifact-id ACTUAL_ARTIFACT_ID \
  --run-id ACTUAL_RENDER_RUN_ID \
  --run-attempt ACTUAL_RENDER_RUN_ATTEMPT \
  --artifact-digest sha256:ACTUAL_ARTIFACT_DIGEST \
  --out production/publish_requests/WW2-016.json
```

The helper hashes every package file and the review, reads the source commit
from the manifest, and uses the approved time from `ww2_release_gate.py`. It
reruns the release gate against the actual MP4, including fresh QC frames, and
removes its new request if validation fails. It never creates a review receipt.

The publication request contains:

- `schema_version`, `episode_id`, exact `channel_id`, `expected_channel`, integer
  `category_id: 22`, and `publish_at_utc`.
- `source_artifact` with `id`, `run_id`, `run_attempt`, `digest`, `repository`,
  and `source_commit`.
- `build_manifest_sha256`, `files` mapping every relative package path to its
  SHA-256, `review_path`, and `review_sha256`.

Commit the actual review and **one** publication request to `main`. The publish
workflow verifies the source is a successful main-branch render from this exact
repository, validates artifact ID/digest and every file hash, reruns technical
QC, and pixel-compares the fresh five frames with the reviewed bundle. The gate
also checks the canonical description and the approved future publication time.

The upload sequence is deliberately split:

1. Persist `ww2-upload-intent-WW2-NNN-RUN_ID` before any `videos.insert` call, and
   verify that artifact exists in the current run.
2. Upload the reviewed MP4 **privately**, saving the returned video ID immediately.
3. Persist `ww2-upload-checkpoint-WW2-NNN-RUN_ID`, including after an upload error.
4. Set the supplied thumbnail, upload the supplied English captions, apply the
   already approved schedule, and read the remote result back.
5. Persist `ww2-publication-receipt-WW2-NNN-RUN_ID`, including an incomplete
   finalization outcome if a later API operation fails.

Only a final receipt with `state: scheduled` and `schedule_verified: true`
establishes that scheduling succeeded. A successful connection check, render,
private upload, or local JSON preparation does not establish publication.

## 4. Recover a known private video without uploading it again

New insertion is blocked if any earlier intent artifact or upload step exists
for that episode. All reruns of the same workflow run are blocked. Work is
serialized by episode, and the complete available Actions history is checked;
truncated history fails closed. Keep the intent and checkpoint artifacts and
workflow runs for reconciliation; deleting them is not a retry mechanism.

If a video ID was recorded but a later thumbnail, caption, or schedule operation
failed, download the latest checkpoint or publication-receipt artifact from that
publication run. Its only file must be `checkpoint.json`. Confirm that its state
is `private_uploaded`, `finalizing`, `finalize_outcome_unknown`, or `scheduled`
and it contains the known 11-character video ID. Keep the original publication
request, review, source artifact, media hashes, and approved time unchanged.

Prepare a separate recovery request from the downloaded file and actual artifact
metadata; `--source-commit` here is the **publication run's** commit:

```bash
python -B pipeline/ww2_render_bundle.py make-finalize-request \
  --episode-id WW2-016 \
  --checkpoint /absolute/path/to/checkpoint-artifact/checkpoint.json \
  --artifact-id ACTUAL_CHECKPOINT_ARTIFACT_ID \
  --run-id ACTUAL_PUBLICATION_RUN_ID \
  --run-attempt ACTUAL_PUBLICATION_RUN_ATTEMPT \
  --artifact-digest sha256:ACTUAL_CHECKPOINT_ARTIFACT_DIGEST \
  --source-commit ACTUAL_PUBLICATION_COMMIT_SHA \
  --out production/finalize_requests/WW2-016.json
```

This creates `schema_version`, `episode_id`, the original `publish_request_path`
and SHA-256, `checkpoint_sha256`, and `checkpoint_artifact` (the same six identity
fields as the render artifact). It refuses an existing recovery request or an
unknown video ID. Commit this one recovery request to `main`, or manually
dispatch the existing publish workflow with that committed path.

The recovery run verifies that the checkpoint artifact came from this main
publication workflow, validates its digest and file hash, checks every original
release binding, reruns the media/review gate, and invokes **only `finalize`**.
It never invokes `upload-private` or inserts another video. It verifies the
exact channel again before using the recorded video ID. A new final receipt is
stored for the recovery run. If recovery is interrupted again, reconcile the
latest receipt before updating the recovery request to its actual artifact
identity; never change the original publication request to bypass the guard.

An `insert_started` / `insert_outcome_unknown` checkpoint with no video ID remains
blocked and needs account-side reconciliation. The workflow must not guess an
ID or upload another copy. A stale publication time also remains blocked; it is
never silently changed to immediate publication or a different date.

## Current approved schedule

The authoritative allowlist is `pipeline/ww2_release_gate.py`. Local times below
are Vietnam/Bangkok time (UTC+7):

| Episode | Local time | UTC |
| --- | --- | --- |
| WW2-016 | 15 Dec 2026, 18:00 | 2026-12-15T11:00:00Z |
| WW2-017 | 15 Dec 2026, 18:00 | 2026-12-15T11:00:00Z |
| WW2-018 | 16 Dec 2026, 18:00 | 2026-12-16T11:00:00Z |
| WW2-019 | 17 Dec 2026, 18:00 | 2026-12-17T11:00:00Z |
| WW2-020 | 18 Dec 2026, 18:00 | 2026-12-18T11:00:00Z |
| WW2-021 | 19 Dec 2026, 03:00 | 2026-12-18T20:00:00Z |
| WW2-022 | 19 Dec 2026, 18:00 | 2026-12-19T11:00:00Z |
| WW2-023 | 20 Dec 2026, 09:00 | 2026-12-20T02:00:00Z |
| WW2-024 | 20 Dec 2026, 18:00 | 2026-12-20T11:00:00Z |

These are target times, not claims that any episode is currently scheduled.

## Reproduce workflow guard tests

Run `python -B -m unittest pipeline/test_ww2_workflow.py` with PyYAML installed.
The retained tests use temporary files and mocked GitHub responses. They cover
artifact/run identity mismatches, fork and digest rejection, prior intents and
started upload steps, reruns, truncated history, recovery binding and unknown
video IDs, request-path selection, durable intent confirmation, and workflow
secret scope and ordering. Additional cases cover synthesized-input exclusion,
fresh output paths, captured service errors, measured audio QC, provenance, and
new-duration timeline coverage. They make no synthesis or YouTube calls and read
no credentials.
