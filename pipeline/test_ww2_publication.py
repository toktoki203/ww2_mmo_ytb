"""Targeted publication safety tests. No network or real approval is created.

All fabricated media, requests, and reviews live only in TemporaryDirectory.
The fake auditor tests binding/control flow, not actual video quality.
"""
from __future__ import annotations

import copy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

import ww2_publish_verified as pub
import ww2_release_gate as gate

NOW = datetime(2026, 12, 14, 2, 0, tzinfo=timezone.utc)


class FrozenDateTime(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW if tz else NOW.replace(tzinfo=None)


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def qc_fixture():
    return {
        "status": "PASS_TECHNICAL_PENDING_VISUAL_REVIEW",
        "resolution": "1920x1080", "fps": 30.0, "video_codec": "h264",
        "audio_codec": "aac", "pix_fmt": "yuv420p", "faststart": True,
        "duration_sec": 1000.0, "video_duration_sec": 1000.0, "audio_duration_sec": 1000.0,
        "errors": [], "warnings": [],
        "frame_checks": {name: {"timestamp_sec": point, "is_near_black_frame": False,
                                "black_border_risk": False}
                         for name, point in zip(gate.FRAME_NAMES, (1.5, 250, 500, 750, 998.5))},
        "motion_checks": {name: {"ok": True, "zero_diff_pairs": 0,
                                 "sampled_frames": 20, "mean_frame_diff": 0.5}
                          for name in ("start", "mid", "end")},
    }


class Immediate:
    def __init__(self, callback):
        self.callback = callback

    def execute(self, num_retries=0):
        assert num_retries == 0
        return self.callback()


class FakeYouTube:
    def __init__(self, release, *, wrong_channel=False, ambiguous=False, caption_ambiguous=False):
        self.release = release
        self.wrong_channel = wrong_channel
        self.ambiguous = ambiguous
        self.caption_ambiguous = caption_ambiguous
        self.video_inserts = self.caption_inserts = self.schedules = self.thumbnails_set = 0
        self.caption_items = []
        self.insert_body = None
        self.item = {
            "id": "FAKEVID0001",
            "snippet": {**release.metadata, "channelId": gate.CHANNEL_ID, "categoryId": "22"},
            "status": {"privacyStatus": "private", "uploadStatus": "processed",
                       "embeddable": True, "publicStatsViewable": True, "license": "youtube"},
            "processingDetails": {"processingStatus": "succeeded"},
        }

    def channels(self):
        outer = self

        class Channels:
            def list(self, **kwargs):
                return Immediate(lambda: {"items": [{
                    "id": "wrong-channel" if outer.wrong_channel else gate.CHANNEL_ID,
                    "snippet": {"customUrl": "@know_about_history"},
                }]})
        return Channels()

    def videos(self):
        outer = self

        class Videos:
            def insert(self, **kwargs):
                outer.video_inserts += 1
                outer.insert_body = kwargs["body"]

                class Upload:
                    def next_chunk(self, num_retries=0):
                        assert num_retries == 0
                        if outer.ambiguous:
                            raise RuntimeError("TOKEN_MUST_NOT_BE_PERSISTED")
                        return None, {"id": outer.item["id"]}
                return Upload()

            def list(self, **kwargs):
                return Immediate(lambda: {"items": [copy.deepcopy(outer.item)]})

            def update(self, **kwargs):
                def run():
                    outer.schedules += 1
                    outer.item["status"].update(kwargs["body"]["status"])
                    return copy.deepcopy(outer.item)
                return Immediate(run)
        return Videos()

    def thumbnails(self):
        outer = self

        class Thumbnails:
            def set(self, **kwargs):
                def run():
                    outer.thumbnails_set += 1
                    return {"items": [{"high": {"width": 1280, "height": 720}}]}
                return Immediate(run)
        return Thumbnails()

    def captions(self):
        outer = self

        class Captions:
            def list(self, **kwargs):
                return Immediate(lambda: {"items": copy.deepcopy(outer.caption_items)})

            def insert(self, **kwargs):
                def run():
                    outer.caption_inserts += 1
                    item = {"id": "fixture_caption", "snippet": {**kwargs["body"]["snippet"], "status": "serving"}}
                    outer.caption_items.append(item)
                    if outer.caption_ambiguous:
                        raise RuntimeError("ambiguous_caption_response")
                    return item
                return Immediate(run)

            def download(self, **kwargs):
                return Immediate(lambda: (outer.release.package_root / "subtitles.srt").read_bytes())
        return Captions()


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name) / "repo"
        self.bundle = Path(self.temp.name) / "bundle"
        self.bundle.mkdir()
        self.request_path = self.repo / "production/publish_requests/WW2-016.json"
        self.review_path = self.repo / "production/reviews/WW2-016-fixture.json"
        self.checkpoint = Path(self.temp.name) / "checkpoint.json"
        self.clock = patch.object(pub, "datetime", FrozenDateTime)
        self.clock.start()
        self.addCleanup(self.clock.stop)
        for relative in gate.REQUIRED_FILES:
            p = self.bundle / relative
            p.parent.mkdir(parents=True, exist_ok=True)
            if relative.startswith("qc/frames/"):
                Image.new("RGB", (1920, 1080), (128, 128, 128)).save(p)
            elif relative == "thumbnail_A.png":
                Image.new("RGB", (1280, 720), (128, 128, 128)).save(p)
            else:
                p.write_text("synthetic unit-test fixture\n")
        (self.bundle / "metadata/youtube_title.txt").write_text("A Test: Verified Publication")
        original = Path(__file__).resolve().parents[1] / "episodes/WW2-015_Altaussee_Salt_Mine_Monuments_Men/08_metadata/youtube_description.txt"
        shutil.copyfile(original, self.bundle / "metadata/youtube_description.txt")
        (self.bundle / "metadata/youtube_tags.txt").write_text("history,ww2")
        (self.bundle / "subtitles.srt").write_text("1\n00:00:00,100 --> 00:00:02,000\nSynthetic test caption.\n")
        write_json(self.bundle / "qc/video_qc.json", qc_fixture())
        self.source = {"id": "101", "run_id": "202", "run_attempt": "1",
                       "repository": gate.REPOSITORY, "source_commit": "a" * 40,
                       "digest": "sha256:" + "b" * 64}
        files = {p: gate.sha256(self.bundle / p) for p in gate.REQUIRED_FILES if p != "build_manifest.json"}
        source_script_hash, master_hash = "c" * 64, "d" * 64
        source_script_path = "episodes/WW2-016_UnitTestFixture/02_script/narration.txt"
        audio_qc = {"audio_sha256": master_hash, "script_sha256": source_script_hash,
                    "status": "PASS", "errors": [], "warnings": [], "duration_sec": 1000.0,
                    "format_name": "mp3", "codec_name": "mp3", "sample_rate_hz": 48000,
                    "channels": 1, "bit_rate_bps": 192000, "mean_volume_db": -18.0,
                    "max_volume_db": -2.2, "abnormal_silences": [],
                    "script_word_count": 2500, "implied_wpm": 150.0}
        audio_source = {"mode": "brian_in_runner", "source": "synthesized_from_public_repository_script",
                        "voice": "en-US-BrianNeural", "rate": "-4%", "script_sha256": source_script_hash,
                        "audio_sha256": master_hash, "word_timestamps_sha256": "e" * 64,
                        "subtitles_sha256": files["subtitles.srt"], "duration_sec": 1000.0,
                        "generator": "pipeline/generate_audio_brian.py", "generator_sha256": "f" * 64,
                        "edge_tts_version": gate.BRIAN_EDGE_TTS_VERSION, "audio_qc": audio_qc}
        build = {"schema_version": 1, "episode_id": "WW2-016", "repository": gate.REPOSITORY,
                 "source_commit": "a" * 40, "video_sha256": files["final.mp4"],
                 "thumbnail_sha256": files["thumbnail_A.png"], "complete_scene_count": 12,
                 "duration_sec": 1000.0, "audio_sha256": master_hash, "audio_source": audio_source,
                 "input_sha256": {source_script_path: source_script_hash},
                 "render": {"preset": "superfast", "crf": 25, "width": 1920, "height": 1080, "fps": 30},
                 "files_sha256": files}
        write_json(self.bundle / "build_manifest.json", build)
        files["build_manifest.json"] = gate.sha256(self.bundle / "build_manifest.json")
        self.review = {"schema_version": 1, "episode_id": "WW2-016", "decision": "PASS",
                       "reviewer": "SYNTHETIC_UNIT_TEST_ONLY", "reviewed_at_utc": "2026-12-14T01:00:00Z",
                       "video_sha256": files["final.mp4"], "thumbnail_sha256": files["thumbnail_A.png"],
                       "build_manifest_sha256": files["build_manifest.json"],
                       "frames": {k: files[f"qc/frames/{k}.png"] for k in gate.REVIEWED_FRAMES},
                       "checks": {k: True for k in gate.REVIEW_CHECKS}}
        write_json(self.review_path, self.review)
        self.request = {"schema_version": 1, "episode_id": "WW2-016", "channel_id": gate.CHANNEL_ID,
                        "expected_channel": gate.CHANNEL_HANDLE, "category_id": 22,
                        "publish_at_utc": gate.APPROVED_TIMES["WW2-016"], "source_artifact": self.source,
                        "build_manifest_sha256": files["build_manifest.json"], "files": files,
                        "review_path": "production/reviews/WW2-016-fixture.json",
                        "review_sha256": gate.sha256(self.review_path)}
        write_json(self.request_path, self.request)

    def fake_audit(self, video, out, expected_audio_dur=None):
        shutil.copytree(self.bundle / "qc/frames", out / "qc_frames")
        return qc_fixture()

    def validate(self, **overrides):
        arguments = dict(source_artifact_id="101", source_run_id="202", source_run_attempt="1",
                         source_artifact_digest=self.source["digest"], expected_channel=gate.CHANNEL_HANDLE,
                         category_id=22, confirm_approved=True, repo_root=self.repo, now=NOW,
                         auditor=self.fake_audit)
        arguments.update(overrides)
        return gate.validate_release(self.request_path, self.review_path, self.bundle, **arguments)

    def rebind_fixture_hashes(self):
        """Test-only: valid hashes must not substitute for substantive checks."""
        build = gate.load_json(self.bundle / "build_manifest.json")
        files = {p: gate.sha256(self.bundle / p) for p in gate.REQUIRED_FILES if p != "build_manifest.json"}
        build["files_sha256"] = files.copy()
        write_json(self.bundle / "build_manifest.json", build)
        files["build_manifest.json"] = gate.sha256(self.bundle / "build_manifest.json")
        self.review["build_manifest_sha256"] = files["build_manifest.json"]
        write_json(self.review_path, self.review)
        self.request.update(files=files, build_manifest_sha256=files["build_manifest.json"],
                            review_sha256=gate.sha256(self.review_path))
        write_json(self.request_path, self.request)

    def test_valid_bound_fixture(self):
        self.assertEqual(self.validate().episode_id, "WW2-016")

    def test_raw_master_audio_rejected_even_when_hash_bound(self):
        raw_master = self.bundle / "narration_master.mp3"
        raw_master.write_bytes(b"synthetic unit-test master audio")
        build = gate.load_json(self.bundle / "build_manifest.json")
        build["files_sha256"]["narration_master.mp3"] = gate.sha256(raw_master)
        write_json(self.bundle / "build_manifest.json", build)
        self.request["files"]["narration_master.mp3"] = gate.sha256(raw_master)
        self.request["files"]["build_manifest.json"] = gate.sha256(self.bundle / "build_manifest.json")
        self.request["build_manifest_sha256"] = self.request["files"]["build_manifest.json"]
        self.review["build_manifest_sha256"] = self.request["build_manifest_sha256"]
        write_json(self.review_path, self.review)
        self.request["review_sha256"] = gate.sha256(self.review_path)
        write_json(self.request_path, self.request)
        with self.assertRaisesRegex(gate.GateError, "release_file_inventory_mismatch"):
            self.validate()

    def test_media_tamper_after_review_rejected(self):
        (self.bundle / "final.mp4").write_bytes(b"changed-after-review")
        with self.assertRaisesRegex(gate.GateError, "package_file_hash_mismatch"):
            self.validate()

    def test_generated_subtitle_proof_must_match_packaged_srt(self):
        build = gate.load_json(self.bundle / "build_manifest.json")
        build["audio_source"]["subtitles_sha256"] = "0" * 64
        write_json(self.bundle / "build_manifest.json", build)
        self.rebind_fixture_hashes()
        with self.assertRaisesRegex(gate.GateError, "audio_source_subtitles_hash_mismatch"):
            self.validate()

    def test_generated_audio_rejects_old_timing_input(self):
        build = gate.load_json(self.bundle / "build_manifest.json")
        build["input_sha256"]["episodes/WW2-016_UnitTestFixture/05_timeline/word_timestamps.json"] = "1" * 64
        write_json(self.bundle / "build_manifest.json", build)
        self.rebind_fixture_hashes()
        with self.assertRaisesRegex(gate.GateError, "generated_audio_must_not_use_old_audio_or_timings"):
            self.validate()

    def test_new_audio_requires_clean_bound_measured_qc(self):
        original = gate.load_json(self.bundle / "build_manifest.json")
        for key, value, failure in (
            ("warnings", ["Synthetic audio warning"], "audio_qc_has_errors_or_warnings"),
            ("audio_sha256", "0" * 64, "audio_qc_source_hash_mismatch"),
            ("duration_sec", 999.0, "audio_qc_duration_mismatch"),
            ("mean_volume_db", None, "invalid_numeric_qc_value"),
        ):
            with self.subTest(key=key):
                build = copy.deepcopy(original)
                build["audio_source"]["audio_qc"][key] = value
                write_json(self.bundle / "build_manifest.json", build)
                self.rebind_fixture_hashes()
                with self.assertRaisesRegex(gate.GateError, failure):
                    self.validate()

    def test_fixed_audio_requires_permission_and_matching_timing_inputs(self):
        build = gate.load_json(self.bundle / "build_manifest.json")
        source = build["audio_source"]
        for key in ("generator", "generator_sha256", "edge_tts_version"):
            del source[key]
        source.update(mode="fixed_repository_input", source="explicitly_permitted_repository_input",
                      repository_audio_path="production_inputs/WW2-016/unit_test_only.mp3",
                      permission_reference="SYNTHETIC_UNIT_TEST_ONLY", repository_publication_authorized=False)
        build["input_sha256"].update({source["repository_audio_path"]: source["audio_sha256"],
            "episodes/WW2-016_UnitTestFixture/05_timeline/word_timestamps.json": source["word_timestamps_sha256"],
            "episodes/WW2-016_UnitTestFixture/05_timeline/subtitles.srt": source["subtitles_sha256"]})
        write_json(self.bundle / "build_manifest.json", build)
        self.rebind_fixture_hashes()
        with self.assertRaisesRegex(gate.GateError, "fixed_audio_explicit_permission_required"):
            self.validate()
        source["repository_publication_authorized"] = True
        build["input_sha256"]["episodes/WW2-016_UnitTestFixture/05_timeline/word_timestamps.json"] = "0" * 64
        write_json(self.bundle / "build_manifest.json", build)
        self.rebind_fixture_hashes()
        with self.assertRaisesRegex(gate.GateError, "fixed_audio_timing_hash_mismatch"):
            self.validate()

    def test_missing_actual_audio_review_rejected_even_if_hash_updated(self):
        self.review["checks"]["audio_listening"] = False
        write_json(self.review_path, self.review)
        self.request["review_sha256"] = gate.sha256(self.review_path)
        write_json(self.request_path, self.request)
        with self.assertRaisesRegex(gate.GateError, "actual_visual_audio_review_incomplete"):
            self.validate()

    def test_actual_motion_and_warnings_override_claimed_pass(self):
        def bad_audit(*args, **kwargs):
            report = self.fake_audit(*args, **kwargs)
            report["motion_checks"]["end"]["zero_diff_pairs"] = 1
            return report
        with self.assertRaisesRegex(gate.GateError, "frozen_motion_pairs"):
            self.validate(auditor=bad_audit)

    def test_warning_or_missing_frame_blocks_technical_pass(self):
        report = qc_fixture()
        report["warnings"] = ["A nonempty technical warning"]
        with self.assertRaisesRegex(gate.GateError, "technical_qc_has_errors_or_warnings"):
            gate.validate_qc(report)
        report = qc_fixture()
        del report["frame_checks"]["05_end"]
        with self.assertRaisesRegex(gate.GateError, "five_qc_frames_required"):
            gate.validate_qc(report)

    def test_video_duration_must_match_source_audio(self):
        build_path = self.bundle / "build_manifest.json"
        build = gate.load_json(build_path)
        build["duration_sec"] = 995.0
        build["audio_source"]["duration_sec"] = 995.0
        build["audio_source"]["audio_qc"]["duration_sec"] = 995.0
        build["audio_source"]["audio_qc"]["implied_wpm"] = round(2500 * 60 / 995.0, 1)
        write_json(build_path, build)
        self.rebind_fixture_hashes()
        with self.assertRaisesRegex(gate.GateError, "stored_video_does_not_match_source_audio_duration"):
            self.validate()

    def test_description_bytes_cannot_change_even_if_api_text_matches(self):
        path = self.bundle / "metadata/youtube_description.txt"
        path.write_text(path.read_text().strip())
        self.rebind_fixture_hashes()
        with self.assertRaisesRegex(gate.GateError, "canonical_description_file_mismatch"):
            self.validate()

    def test_actual_frames_must_match_reviewed_artifact(self):
        def wrong_frames(video, out, **kwargs):
            report = self.fake_audit(video, out, **kwargs)
            Image.new("RGB", (1920, 1080), (127, 127, 127)).save(out / "qc_frames/03_mid.png")
            return report
        with self.assertRaisesRegex(gate.GateError, "review_frames_not_from_current_video"):
            self.validate(auditor=wrong_frames)

    def test_expired_schedule_rejected(self):
        with self.assertRaisesRegex(gate.GateError, "approved_publish_time_no_longer_future"):
            self.validate(now=datetime(2026, 12, 14, 11, 0, tzinfo=timezone.utc))

    def test_wrong_exact_channel_never_inserts(self):
        release = self.validate()
        client = FakeYouTube(release, wrong_channel=True)
        with self.assertRaisesRegex(gate.GateError, "exact_channel_id_mismatch"):
            pub.upload_private(release, self.checkpoint, {}, client_factory=lambda: client,
                               media_factory=lambda *args: None)
        self.assertEqual(client.video_inserts, 0)
        self.assertFalse(self.checkpoint.exists())

    def test_ambiguous_insert_is_checkpointed_and_never_retried(self):
        release = self.validate()
        client = FakeYouTube(release, ambiguous=True)
        with self.assertRaises(RuntimeError):
            pub.upload_private(release, self.checkpoint, {}, client_factory=lambda: client,
                               media_factory=lambda *args: None)
        self.assertEqual(gate.load_json(self.checkpoint)["state"], "insert_outcome_unknown")
        self.assertNotIn("TOKEN_MUST_NOT_BE_PERSISTED", self.checkpoint.read_text())
        with self.assertRaisesRegex(gate.GateError, "existing_checkpoint_blocks_new_insert"):
            pub.upload_private(release, self.checkpoint, {}, client_factory=lambda: client,
                               media_factory=lambda *args: None)
        self.assertEqual(client.video_inserts, 1)

    def test_private_checkpoint_then_finalize_and_idempotent_readback(self):
        release = self.validate()
        client = FakeYouTube(release)
        record = pub.upload_private(release, self.checkpoint, {}, client_factory=lambda: client,
                                    media_factory=lambda *args: None)
        self.assertEqual(record["state"], "private_uploaded")
        self.assertNotIn("publishAt", client.insert_body["status"])
        self.assertEqual(client.thumbnails_set + client.caption_inserts + client.schedules, 0)
        record = pub.finalize(release, self.checkpoint, client_factory=lambda: client,
                              media_factory=lambda *args: None)
        self.assertTrue(record["schedule_verified"])
        self.assertEqual(record["state"], "scheduled")
        pub.finalize(release, self.checkpoint, client_factory=lambda: client,
                     media_factory=lambda *args: None)
        self.assertEqual((client.video_inserts, client.thumbnails_set, client.caption_inserts, client.schedules), (1, 1, 1, 1))
        self.assertTrue(client.item["status"]["embeddable"])
        self.assertTrue(client.item["status"]["publicStatsViewable"])
        self.assertEqual(client.item["status"]["license"], "youtube")

    def test_checkpoint_rejects_different_release(self):
        release = self.validate()
        client = FakeYouTube(release)
        pub.upload_private(release, self.checkpoint, {}, client_factory=lambda: client,
                           media_factory=lambda *args: None)
        record = gate.load_json(self.checkpoint)
        record["video_sha256"] = "c" * 64
        write_json(self.checkpoint, record)
        with self.assertRaisesRegex(gate.GateError, "checkpoint_release_binding_mismatch"):
            pub.finalize(release, self.checkpoint, client_factory=lambda: client,
                         media_factory=lambda *args: None)
        self.assertEqual(client.schedules, 0)

    def test_ambiguous_caption_recovers_by_content_without_duplicate(self):
        release = self.validate()
        client = FakeYouTube(release, caption_ambiguous=True)
        pub.upload_private(release, self.checkpoint, {}, client_factory=lambda: client,
                           media_factory=lambda *args: None)
        with self.assertRaises(RuntimeError):
            pub.finalize(release, self.checkpoint, client_factory=lambda: client,
                         media_factory=lambda *args: None)
        self.assertEqual(gate.load_json(self.checkpoint)["step"], "captions_insert_started")
        result = pub.finalize(release, self.checkpoint, client_factory=lambda: client,
                              media_factory=lambda *args: None)
        self.assertTrue(result["schedule_verified"])
        self.assertEqual((client.video_inserts, client.caption_inserts), (1, 1))

    def test_repeated_workflow_attempt_cannot_use_new_intent(self):
        release = self.validate()
        path = Path(self.temp.name) / "intent.json"
        write_json(path, {"schema_version": 1, "status": "upload_intent_recorded"})
        with patch.dict(os.environ, {"GITHUB_RUN_ID": "303", "GITHUB_RUN_ATTEMPT": "2"}):
            with self.assertRaisesRegex(gate.GateError, "repeat_workflow_attempt_blocks_insert"):
                pub.validate_intent(release, path, "404")


if __name__ == "__main__":
    unittest.main()
