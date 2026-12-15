"""Read-only regression coverage for WW2 workflow provenance and retry guards.

Run: python -B -m unittest pipeline/test_ww2_workflow.py
The YAML checks require PyYAML; every GitHub response is mocked.
"""
import contextlib, copy, importlib.util, io, json, os, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import yaml
REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('ww2_workflow_helper', REPO / 'pipeline/ww2_render_bundle.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
ORIGINAL_SAFE = m.safe_path

class WorkflowTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.env = patch.dict(os.environ, {'GITHUB_REPOSITORY': m.REPOSITORY, 'GITHUB_REF': 'refs/heads/main', 'GITHUB_RUN_ID': '777', 'GITHUB_RUN_ATTEMPT': '1'}, clear=False)
        self.env.start()
        self.rootpatch = patch.object(m, 'ROOT', self.root)
        self.rootpatch.start()
        self.safepatch = patch.object(m, 'safe_path', side_effect=lambda v, base=None: ORIGINAL_SAFE(v, self.root if base is None else base))
        self.safepatch.start()
        self.request = self.root / 'production/publish_requests/WW2-016.json'
        self.review = self.root / 'production/reviews/WW2-016-render-8001.json'
        self.req = {'schema_version': 1, 'episode_id': 'WW2-016', 'channel_id': 'UCdWogGpeerFYFMMwFrdcK1w', 'expected_channel': 'know_about_history', 'category_id': 22, 'publish_at_utc': '2026-12-15T11:00:00Z', 'source_artifact': {'id': 9001, 'run_id': 8001, 'run_attempt': 1, 'repository': m.REPOSITORY, 'source_commit': 'a' * 40, 'digest': 'sha256:' + 'c' * 64}, 'build_manifest_sha256': 'd' * 64, 'review_sha256': 'e' * 64, 'review_path': self.review.relative_to(self.root).as_posix(), 'files': {'final.mp4': 'f' * 64, 'thumbnail_A.png': 'b' * 64}}
        m.write_json(self.request, self.req)
        m.write_json(self.review, {})
        self.source_args = SimpleNamespace(request=self.request, finalize_request=None)
        self.run = {'status': 'completed', 'conclusion': 'success', 'path': '.github/workflows/ww2_render_episode.yml', 'head_sha': 'a' * 40, 'head_branch': 'main', 'run_attempt': 1, 'event': 'push', 'repository': {'id': m.REPOSITORY_ID}, 'head_repository': {'id': m.REPOSITORY_ID}}
        self.origin = {'id': 8001, 'head_sha': 'a' * 40, 'head_branch': 'main', 'repository_id': m.REPOSITORY_ID, 'head_repository_id': m.REPOSITORY_ID}
        self.artifact = {'name': 'ww2-render-WW2-016-8001-1', 'expired': False, 'digest': 'sha256:' + 'c' * 64, 'workflow_run': self.origin}
        self.artifacts = []
        self.previous = []
        self.jobs = []
        self.api_extra = {}
        self.apipatch = patch.object(m, 'github_get', side_effect=self.api)
        self.apipatch.start()

    def tearDown(self):
        self.apipatch.stop()
        self.safepatch.stop()
        self.rootpatch.stop()
        self.env.stop()
        self.tmp.cleanup()

    def api(self, path):
        if path in self.api_extra:
            return copy.deepcopy(self.api_extra[path])
        if path == '/actions/runs/8001':
            return copy.deepcopy(self.run)
        if path == '/actions/artifacts/9001':
            return copy.deepcopy(self.artifact)
        if path.startswith('/actions/artifacts?'):
            return {'total_count': len(self.artifacts), 'artifacts': copy.deepcopy(self.artifacts)}
        if path.startswith('/actions/workflows/ww2_publish_episode.yml/runs?'):
            return {'total_count': len(self.previous), 'workflow_runs': copy.deepcopy(self.previous)}
        if path.startswith('/actions/runs/6001/jobs?'):
            return {'total_count': len(self.jobs), 'jobs': copy.deepcopy(self.jobs)}
        raise AssertionError('unexpected API path ' + path)

    def quiet(self, func, *args):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            func(*args)
        return [json.loads(line) for line in stream.getvalue().splitlines() if line.strip()]

    def recovery(self, state='private_uploaded', video='AbCdEf123_-'):
        cp = self.root / 'checkpoint-artifact/checkpoint.json'
        record = {'schema_version': 1, 'episode_id': 'WW2-016', 'request_sha256': m.digest(self.request), 'state': state, 'video_id': video, **{k: copy.deepcopy(self.req[k]) for k in ('source_artifact', 'channel_id', 'expected_channel', 'category_id', 'publish_at_utc', 'build_manifest_sha256', 'review_sha256')}, 'video_sha256': self.req['files']['final.mp4'], 'thumbnail_sha256': self.req['files']['thumbnail_A.png']}
        m.write_json(cp, record)
        ctrl = self.root / 'production/finalize_requests/WW2-016.json'
        recovery = {'schema_version': 1, 'episode_id': 'WW2-016', 'publish_request_path': 'production/publish_requests/WW2-016.json', 'publish_request_sha256': m.digest(self.request), 'checkpoint_artifact': {'id': 4001, 'run_id': 5001, 'run_attempt': 1, 'repository': m.REPOSITORY, 'source_commit': '1' * 40, 'digest': 'sha256:' + '2' * 64}, 'checkpoint_sha256': m.digest(cp)}
        m.write_json(ctrl, recovery)
        self.api_extra['/actions/runs/5001'] = {**self.run, 'path': '.github/workflows/ww2_publish_episode.yml', 'head_sha': '1' * 40, 'conclusion': 'failure'}
        self.api_extra['/actions/artifacts/4001'] = {'name': 'ww2-upload-checkpoint-WW2-016-5001', 'expired': False, 'digest': 'sha256:' + '2' * 64, 'workflow_run': {**self.origin, 'id': 5001, 'head_sha': '1' * 40}}
        return (ctrl, cp)

    def test_valid_new_source(self):
        result = self.quiet(m.verify_source, self.source_args)[0]
        self.assertEqual(result['artifact_id'], 9001)
        self.assertEqual(result['review_path'], self.req['review_path'])

    def test_source_mismatch_blocked(self):
        for target, key, value in [(self.run, 'head_branch', 'fork'), (self.run, 'head_sha', '0' * 40), (self.run, 'conclusion', 'failure'), (self.run, 'run_attempt', 2), (self.artifact, 'digest', 'sha256:' + '0' * 64), (self.artifact, 'expired', True), (self.artifact, 'name', 'foreign')]:
            with self.subTest(key=key):
                old = target[key]
                target[key] = value
                with self.assertRaises(m.WorkflowError):
                    self.quiet(m.verify_source, self.source_args)
                target[key] = old
        self.run['head_repository'] = {'id': 999}
        with self.assertRaises(m.WorkflowError):
            self.quiet(m.verify_source, self.source_args)

    def test_rerun_blocked(self):
        with patch.dict(os.environ, {'GITHUB_RUN_ATTEMPT': '2'}), self.assertRaises(m.WorkflowError):
            self.quiet(m.verify_source, self.source_args)

    def test_existing_intent_blocks_insert(self):
        self.artifacts = [{'id': 42, 'name': 'ww2-upload-intent-WW2-016-111', 'expired': True}]
        with self.assertRaises(m.WorkflowError):
            self.quiet(m.verify_source, self.source_args)

    def test_prior_started_upload_blocks_even_without_artifact(self):
        self.previous = [{'id': 6001}]
        self.jobs = [{'id': 44, 'name': 'Publish WW2-016', 'steps': [{'name': 'Upload reviewed video privately', 'started_at': '2026-12-14T00:00:00Z', 'conclusion': 'failure'}]}]
        with self.assertRaises(m.WorkflowError):
            self.quiet(m.verify_source, self.source_args)
        self.jobs[0]['steps'][0]['conclusion'] = 'skipped'
        self.quiet(m.verify_source, self.source_args)

    def test_truncated_history_blocks(self):
        with patch.object(m, 'github_get', return_value={'total_count': 2, 'artifacts': [{'id': 1, 'name': 'x'}]}), self.assertRaises(m.WorkflowError):
            list(m.github_pages('/actions/artifacts', 'artifacts'))

    def test_finalize_provenance_accepts_failed_completed_run_and_prior_intent(self):
        ctrl, cp = self.recovery()
        self.artifacts = [{'id': 42, 'name': 'ww2-upload-intent-WW2-016-5001'}]
        output = self.quiet(m.verify_source, SimpleNamespace(request=self.request, finalize_request=ctrl))[0]
        self.assertEqual(output['checkpoint_artifact_id'], 4001)
        result = self.quiet(m.verify_checkpoint, SimpleNamespace(request=self.request, finalize_request=ctrl, checkpoint=cp))[0]
        self.assertEqual(result['video_id'], 'AbCdEf123_-')

    def test_finalize_wrong_artifact_provenance_blocked(self):
        ctrl, cp = self.recovery()
        self.api_extra['/actions/artifacts/4001']['workflow_run']['head_repository_id'] = 123
        with self.assertRaises(m.WorkflowError):
            self.quiet(m.verify_source, SimpleNamespace(request=self.request, finalize_request=ctrl))

    def test_unknown_upload_cannot_finalize(self):
        for state, video in [('insert_outcome_unknown', None), ('insert_started', 'AbCdEf123_-'), ('private_uploaded', None)]:
            with self.subTest(state=state, video=video):
                ctrl, cp = self.recovery(state, video)
                with self.assertRaises(m.WorkflowError):
                    self.quiet(m.verify_checkpoint, SimpleNamespace(request=self.request, finalize_request=ctrl, checkpoint=cp))

    def test_checkpoint_tampering_blocked(self):
        ctrl, cp = self.recovery()
        data = json.loads(cp.read_text())
        data['video_id'] = 'DifferentID'
        m.write_json(cp, data)
        with self.assertRaises(m.WorkflowError):
            self.quiet(m.verify_checkpoint, SimpleNamespace(request=self.request, finalize_request=ctrl, checkpoint=cp))

    def test_checkpoint_release_mismatch_blocked_even_with_updated_hash(self):
        ctrl, cp = self.recovery()
        data = json.loads(cp.read_text())
        data['publish_at_utc'] = '2026-12-16T11:00:00Z'
        m.write_json(cp, data)
        control = json.loads(ctrl.read_text())
        control['checkpoint_sha256'] = m.digest(cp)
        m.write_json(ctrl, control)
        with self.assertRaises(m.WorkflowError):
            self.quiet(m.verify_checkpoint, SimpleNamespace(request=self.request, finalize_request=ctrl, checkpoint=cp))

    def test_dispatch_selects_finalize_without_changing_publication_path(self):
        ctrl, cp = self.recovery()
        event = self.root / 'event.json'
        m.write_json(event, {'inputs': {'request': ctrl.relative_to(self.root).as_posix()}})
        with patch.dict(os.environ, {'GITHUB_EVENT_NAME': 'workflow_dispatch', 'GITHUB_EVENT_PATH': str(event)}):
            result = self.quiet(m.select_request, 'publish')[0]
        self.assertEqual(result['operation'], 'finalize')
        self.assertEqual(result['request_path'], 'production/publish_requests/WW2-016.json')

    def test_dispatch_rejects_unsafe_path(self):
        event = self.root / 'event.json'
        m.write_json(event, {'inputs': {'request': '../../outside.json'}})
        with patch.dict(os.environ, {'GITHUB_EVENT_NAME': 'workflow_dispatch', 'GITHUB_EVENT_PATH': str(event)}), self.assertRaises(m.WorkflowError):
            self.quiet(m.select_request, 'publish')

    def test_multiple_changed_control_requests_rejected(self):
        event = self.root / 'event.json'
        m.write_json(event, {'before': 'a' * 40, 'after': 'b' * 40})
        with patch.dict(os.environ, {'GITHUB_EVENT_NAME': 'push', 'GITHUB_EVENT_PATH': str(event)}), patch.object(m.subprocess, 'check_output', return_value='production/publish_requests/WW2-016.json\nproduction/finalize_requests/WW2-016.json\n'), self.assertRaises(m.WorkflowError):
            self.quiet(m.select_request, 'publish')

    def test_intent_binds_runtime_and_request(self):
        target = self.root / 'state/upload_intent.json'
        self.quiet(m.make_intent, SimpleNamespace(request=self.request, out=target))
        intent = json.loads(target.read_text())
        self.assertEqual(intent['github_run_id'], 777)
        self.assertEqual(intent['github_run_attempt'], 1)
        self.assertEqual(intent['request_sha256'], m.digest(self.request))
        self.assertEqual(intent['video_sha256'], 'f' * 64)
        with self.assertRaises(m.WorkflowError):
            self.quiet(m.make_intent, SimpleNamespace(request=self.request, out=target))

    def test_durable_intent_confirmation(self):
        self.api_extra['/actions/artifacts/19'] = {'name': 'ww2-upload-intent-WW2-016-777', 'expired': False, 'digest': 'sha256:' + '4' * 64, 'workflow_run': {'id': 777}}
        args = SimpleNamespace(request=self.request, artifact_id=19, artifact_digest='4' * 64)
        self.quiet(m.confirm_intent, args)
        args.artifact_digest = 'sha256:' + '4' * 64
        self.quiet(m.confirm_intent, args)
        self.api_extra['/actions/artifacts/19']['workflow_run']['id'] = 778
        with self.assertRaises(m.WorkflowError):
            self.quiet(m.confirm_intent, args)

    def test_missing_render_inputs_fail_without_fake_assets(self):
        req = {'schema_version': 1, 'episode_id': 'WW2-016', 'episode_dir': 'episodes/WW2-016_Battle_off_Samar_Taffy3', 'timeline_mode': 'semantic_anchors', 'audio_mode': 'brian_in_runner', 'thumbnail_file': 'production_inputs/WW2-016/thumbnail_A.png', 'scene_files': {f'scene_{n:02d}': f'production_inputs/WW2-016/scene_{n:02d}.png' for n in range(1, 13)}}
        with self.assertRaises(m.WorkflowError):
            m.render_inputs(req)

    def synthesis_fixture(self, episode='WW2-016'):
        ep = f'episodes/{episode}_Fixture'
        request = {
            'schema_version': 1, 'episode_id': episode, 'episode_dir': ep,
            'timeline_mode': 'semantic_anchors', 'audio_mode': 'brian_in_runner',
            'thumbnail_file': f'production_inputs/{episode}/thumbnail_A.png',
            'scene_files': {f'scene_{n:02d}': f'production_inputs/{episode}/scene_{n:02d}.png' for n in range(1, 13)},
        }
        # Tiny test fixtures are never rendered or copied into the real repo.
        required = [f'{ep}/{suffix}' for suffix in (
            '02_script/narration.txt', '04_visuals/scenes_spec.json',
            '05_timeline/scene_map_plan.json', '08_metadata/youtube_title.txt',
            '08_metadata/youtube_description.txt', '08_metadata/youtube_tags.txt')]
        required += [request['thumbnail_file'], *request['scene_files'].values()]
        for relative in required:
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b'public input fixture')
        old = [self.root / ep / relative for relative in (
            '03_audio/narration_master.mp3', '05_timeline/subtitles.srt', '05_timeline/word_timestamps.json')]
        for target in old:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b'OLD REFERENCE MUST NOT BE COPIED')
        return request, old

    def write_fresh_audio_fixture(self, work):
        outputs = (work / '03_audio/narration_master.mp3', work / '05_timeline/subtitles.srt', work / '05_timeline/word_timestamps.json')
        for output in outputs:
            output.parent.mkdir(parents=True, exist_ok=True)
        outputs[0].write_bytes(b'new synthetic test audio bytes')
        outputs[1].write_text('1\n00:00:01,000 --> 00:00:02,000\nFresh fixture caption\n')
        m.write_json(outputs[2], {'voice': 'en-US-BrianNeural', 'rate': '-4%', 'sync_mode': 'microsoft_edge_tts_word_boundary_reconciled', 'words': [{'text': 'Fresh', 'start': 1, 'end': 2}], 'cue_count': 1, 'duration_sec': 180.25})
        return outputs

    def audio_report_fixture(self):
        return {'file': 'private-path-must-be-omitted', 'duration_hms': 'unused',
                'status': 'PASS', 'errors': [], 'warnings': [], 'duration_sec': 180.25,
                'format_name': 'mp3', 'codec_name': 'mp3', 'sample_rate_hz': 48000,
                'channels': 1, 'bit_rate_bps': 192100, 'mean_volume_db': -20.0,
                'max_volume_db': -3.0, 'abnormal_silences': [], 'script_word_count': 440, 'implied_wpm': 146.5}

    def test_synthesis_omits_old_audio_srt_and_timing_inputs(self):
        request, old = self.synthesis_fixture()
        _, inputs = m.render_inputs(request)
        self.assertTrue({'audio', 'timestamps', 'subtitles'}.isdisjoint(inputs))
        self.assertIn('scene_spec', inputs)
        work = self.root / 'isolated-work'
        m.stage_render_inputs(request, inputs, work)
        for suffix in ('03_audio/narration_master.mp3', '05_timeline/subtitles.srt', '05_timeline/word_timestamps.json'):
            self.assertFalse((work / suffix).exists())
        self.assertTrue(all(path.read_bytes() == b'OLD REFERENCE MUST NOT BE COPIED' for path in old))

    def test_new_render_request_needs_no_audio_file(self):
        request, _ = self.synthesis_fixture()
        out = self.root / 'production/render_requests/WW2-016.json'
        args = SimpleNamespace(episode_id='WW2-016', episode_dir=request['episode_dir'], timeline_mode='semantic_anchors',
            audio_mode='brian_in_runner', audio_file=None, confirm_repository_audio_permitted=False,
            audio_permission_reference=None, thumbnail_file=request['thumbnail_file'], scene_dir='production_inputs/WW2-016', out=out)
        self.quiet(m.make_render_request, args)
        prepared = json.loads(out.read_text())
        self.assertNotIn('audio_file', prepared)
        self.assertFalse(any(path.endswith(('.mp3', 'subtitles.srt', 'word_timestamps.json')) for path in prepared['input_sha256']))

    def test_synthesis_rejects_audio_override_and_absolute_timing(self):
        request, _ = self.synthesis_fixture()
        for key in ('audio_file', 'timestamps_file', 'subtitles_file'):
            with self.subTest(key=key), self.assertRaises(m.WorkflowError):
                m.render_inputs({**request, key: 'old-reference'})
        with self.assertRaises(m.WorkflowError):
            m.render_inputs({**request, 'timeline_mode': 'provided_scene_map'})

    def test_future_synthesis_requires_its_own_real_plan_file(self):
        request, _ = self.synthesis_fixture('WW2-017')
        _, inputs = m.render_inputs(request)
        self.assertTrue(inputs['scene_plan'].startswith('episodes/WW2-017_'))
        (self.root / inputs['scene_plan']).unlink()
        with self.assertRaises(m.WorkflowError):
            m.render_inputs(request)

    def test_fixed_audio_requires_separate_permission_record(self):
        request, _ = self.synthesis_fixture()
        request.update(audio_mode='fixed_repository_input', audio_file=f"{request['episode_dir']}/03_audio/narration_master.mp3")
        with self.assertRaises(m.WorkflowError):
            m.render_inputs(request)
        request['audio_permission'] = {'repository_publication_authorized': True, 'reference': 'unit-test-only-fixture'}
        _, inputs = m.render_inputs(request)
        self.assertTrue({'audio', 'timestamps', 'subtitles'}.issubset(inputs))

    def test_new_synthesis_command_outputs_and_logs_are_isolated(self):
        request, _ = self.synthesis_fixture()
        _, inputs = m.render_inputs(request)
        work = self.root / 'isolated-work'
        m.stage_render_inputs(request, inputs, work)
        raw_diagnostic = 'https://example.invalid/temporary-service-diagnostic'
        def generated(cmd, **kwargs):
            self.assertIn('--rate=-4%', cmd)
            self.assertNotIn('--rate', cmd)
            self.assertEqual(cmd[cmd.index('--voice') + 1], 'en-US-BrianNeural')
            self.assertTrue(kwargs['capture_output'])
            for flag, suffix in (('--out-mp3', '03_audio/narration_master.mp3'), ('--out-srt', '05_timeline/subtitles.srt'), ('--out-timestamps', '05_timeline/word_timestamps.json')):
                self.assertEqual(Path(cmd[cmd.index(flag) + 1]), work / suffix)
            self.write_fresh_audio_fixture(work)
            return SimpleNamespace(returncode=0, stdout=raw_diagnostic, stderr=raw_diagnostic)
        with patch.object(m.importlib.metadata, 'version', return_value=m.EDGE_TTS_VERSION), patch.object(m.subprocess, 'run', side_effect=generated) as call:
            result = self.quiet(m.synthesize_brian_in_runner, work)
        self.assertEqual(call.call_count, 1)
        self.assertNotIn(raw_diagnostic, json.dumps(result))

    def test_synthesis_failures_never_expose_raw_retry_errors(self):
        work = self.root / 'empty-work'
        raw_diagnostic = 'https://example.invalid/temporary-service-diagnostic'
        result = SimpleNamespace(returncode=1, stdout=raw_diagnostic, stderr=raw_diagnostic)
        with patch.object(m.importlib.metadata, 'version', return_value=m.EDGE_TTS_VERSION), patch.object(m.subprocess, 'run', return_value=result):
            with self.assertRaises(m.WorkflowError) as caught:
                self.quiet(m.synthesize_brian_in_runner, work)
        self.assertNotIn(raw_diagnostic, str(caught.exception))
        timeout = m.subprocess.TimeoutExpired('generator', 3300, output=raw_diagnostic, stderr=raw_diagnostic)
        with patch.object(m.importlib.metadata, 'version', return_value=m.EDGE_TTS_VERSION), patch.object(m.subprocess, 'run', side_effect=timeout):
            with self.assertRaises(m.WorkflowError) as caught:
                self.quiet(m.synthesize_brian_in_runner, work)
        self.assertNotIn(raw_diagnostic, str(caught.exception))

    def test_synthesis_rejects_missing_or_preexisting_outputs(self):
        work = self.root / 'empty-work'
        with patch.object(m.importlib.metadata, 'version', return_value=m.EDGE_TTS_VERSION), patch.object(m.subprocess, 'run', return_value=SimpleNamespace(returncode=0)):
            with self.assertRaises(m.WorkflowError):
                self.quiet(m.synthesize_brian_in_runner, work)
        self.write_fresh_audio_fixture(work)
        with patch.object(m.subprocess, 'run') as call, self.assertRaises(m.WorkflowError):
            self.quiet(m.synthesize_brian_in_runner, work)
        call.assert_not_called()

    def test_actual_audio_qc_is_measured_and_sanitized(self):
        request, _ = self.synthesis_fixture()
        _, inputs = m.render_inputs(request)
        work = self.root / 'isolated-work'
        m.stage_render_inputs(request, inputs, work)
        outputs = self.write_fresh_audio_fixture(work)
        def audit(audio, *, script_path):
            self.assertEqual(audio, outputs[0])
            self.assertEqual(script_path, work / '02_script/narration.txt')
            return self.audio_report_fixture()
        report = m.audit_render_audio(work, auditor=audit)
        self.assertNotIn('file', report)
        self.assertNotIn('duration_hms', report)
        self.assertEqual(report['audio_sha256'], m.digest(outputs[0]))
        self.assertEqual(report['script_sha256'], m.digest(work / '02_script/narration.txt'))

    def test_audio_qc_missing_metrics_warnings_or_silence_block_render(self):
        work = self.root / 'isolated-work'
        for key, value in [('warnings', ['clipping']), ('errors', ['decode error']), ('mean_volume_db', None),
                           ('max_volume_db', float('nan')), ('abnormal_silences', [{'duration_sec': 3}]), ('implied_wpm', 300)]:
            report = self.audio_report_fixture()
            report[key] = value
            with self.subTest(key=key), self.assertRaises(m.WorkflowError):
                m.audit_render_audio(work, auditor=lambda *a, **kw: report)

    def test_audio_provenance_binds_actual_fresh_outputs_and_qc(self):
        request, _ = self.synthesis_fixture()
        _, inputs = m.render_inputs(request)
        work = self.root / 'isolated-work'
        m.stage_render_inputs(request, inputs, work)
        audio, srt, timing = self.write_fresh_audio_fixture(work)
        generator = self.root / 'pipeline/generate_audio_brian.py'
        generator.parent.mkdir(parents=True)
        generator.write_bytes((REPO / 'pipeline/generate_audio_brian.py').read_bytes())
        qc = m.audit_render_audio(work, auditor=lambda *a, **kw: self.audio_report_fixture())
        provenance = m.audio_provenance(request, work, 180.25, qc)
        self.assertEqual(provenance['source'], 'synthesized_from_public_repository_script')
        self.assertEqual(provenance['audio_sha256'], m.digest(audio))
        self.assertEqual(provenance['subtitles_sha256'], m.digest(srt))
        self.assertEqual(provenance['word_timestamps_sha256'], m.digest(timing))
        self.assertEqual(provenance['generator_sha256'], m.digest(generator))
        self.assertEqual(provenance['audio_qc'], qc)
        self.assertEqual(provenance['duration_sec'], 180.25)

    def test_regenerated_timeline_must_cover_new_actual_duration(self):
        request = {'episode_id': 'WW2-016', 'audio_mode': 'brian_in_runner'}
        timeline = {'shots': [{'start': i * 15.0, 'end': (i + 1) * 15.0, 'image': f'04_visuals/scene_{i + 1:02d}.png'} for i in range(12)]}
        self.assertEqual(len(m.validate_render_timeline(request, timeline, 180.0)), 12)
        with self.assertRaises(m.WorkflowError):
            m.validate_render_timeline(request, timeline, 1060.464)
        with self.assertRaises(m.WorkflowError):
            m.validate_render_timeline({**request, 'audio_mode': 'fixed_repository_input'}, timeline, 180.0)
        timeline['shots'][4]['start'] += 1
        with self.assertRaises(m.WorkflowError):
            m.validate_render_timeline(request, timeline, 180.0)

    def test_yaml_workflow_secret_scope_and_order(self):
        render = yaml.load((REPO / '.github/workflows/ww2_render_episode.yml').read_text(), Loader=yaml.BaseLoader)
        publish = yaml.load((REPO / '.github/workflows/ww2_publish_episode.yml').read_text(), Loader=yaml.BaseLoader)
        self.assertNotIn('secrets.', json.dumps(render))
        self.assertEqual(publish['permissions'], {'contents': 'read', 'actions': 'read'})
        steps = publish['jobs']['publish']['steps']
        names = [s['name'] for s in steps]
        allowed = {'Upload reviewed video privately', 'Finalize thumbnail captions and approved schedule'}
        self.assertEqual({s['name'] for s in steps if 'secrets.' in json.dumps(s)}, allowed)
        self.assertLess(names.index('Persist intent before any video insertion'), names.index('Upload reviewed video privately'))
        self.assertLess(names.index('Persist private upload checkpoint even after failure'), names.index('Finalize thumbnail captions and approved schedule'))
        for s in steps:
            if s['name'] in {'Upload reviewed video privately', 'Prepare sanitized upload intent', 'Persist intent before any video insertion', 'Verify intent is durably stored in this run'}:
                self.assertEqual(s['if'], "needs.resolve.outputs.operation == 'publish'")
        for wf in (render, publish):
            for job in wf['jobs'].values():
                for s in job['steps']:
                    if 'uses' in s:
                        self.assertRegex(s['uses'], '^actions/[^@]+@[0-9a-f]{40}$')
if __name__ == '__main__':
    unittest.main(verbosity=2)
