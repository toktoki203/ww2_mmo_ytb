# Ingest locally downloaded Drive visuals

List and download Drive assets with the authenticated connector first. Keep original
bytes in a separate incoming directory, with exact `scene_01.png`–`scene_12.png`
names. The episode must already contain `04_visuals/scenes_spec.json` for all 12.

```bash
python3 pipeline/ingest_drive_visuals.py \
  --episode-dir episodes/WW2-016_Battle_off_Samar_Taffy3 \
  --incoming-dir /absolute/path/to/downloaded-originals \
  --inventory /absolute/path/to/drive-files.json \
  --dry-run
```

Remove `--dry-run` to ingest the validated subset. Inventory JSON is optional; when
provided, it must be the observed Drive `files` array, an object containing that
array, or the connector response envelope. Each selected row needs the exact
`name`/`title`, observed `id`, and optional canonical Drive `url`/`display_url`.
Never pass bearer download URLs as public file links. The manifest stores only
canonical Drive file paths and drops their query strings.

Existing exact 1920×1080 grayscale PNGs are copied byte for byte. Other adequate
inputs receive neutral grayscale conversion, center cover-cropping to exact 16:9,
and downscaling only. The helper adds no paper-aging, grain, or border-removal
effects. Originals are never overwritten; inputs below 1920×1080 are rejected.

`04_visuals/drive_ingest_manifest.json` records input/output SHA-256, source IDs,
dimensions, and transformations. Matching input/output hashes are a no-op, including
the manifest. Duplicate/noncanonical scene names, invalid images, transparency, and
conflicting Drive mappings reject the batch before any episode file is written.

```bash
python3 pipeline/ingest_drive_visuals.py \
  --episode-dir episodes/WW2-016_Battle_off_Samar_Taffy3 \
  --inventory-only --require-complete
```

Exit 0 allows a valid partial ingest unless `--require-complete` is set; exit 2 means
validation failed or a required complete inventory is missing. JSON output reports
all missing scenes. File completeness is **never** historical/visual QA approval.
Inspect the scene art, contact sheet, and actual render separately before publishing.
