"""Round-trip the actual shadow entrypoints with isolated Git ref targets."""
import json
import os
from pathlib import Path
import tempfile
import unittest

from memory import Blocked
from recovery_git import GitFiles
from recovery_intake import publish_successor, shadow_cycle
from recovery_operational import FC08_PIN, SNAPSHOT, STATE_PATH
from snapshot_output import git
from snapshot_provider import sha
from test_recovery_operational import approved, bare, Sources, AT, LATER
from test_recovery_standing import AT2, C, D, StandingPeer, collect, notice, standing
from .recovery_hosted import (bootstrap, input_snapshot, render_cycle, restore, OUTPUT, RECEIPT, PROFILE_SEED, render_production)


class HostedChain(unittest.TestCase):
    def setUp(self):
        if not (os.environ.get('RECOVERY_SEED_FILE') and os.environ.get('RECOVERY_SEED_SVG')):
            self.skipTest('explicitly pinned public seed and SVG required')

    def test_production_n12_limit_is_unchanged(self):
        with self.assertRaisesRegex(Blocked, 'n12'):
            render_production({'projects': [None] * 13})

    def test_seed_shadow_reload_and_noop_with_real_renderer(self):
        seed = Path(os.environ['RECOVERY_SEED_FILE']).read_bytes()
        artwork = Path(os.environ['RECOVERY_SEED_SVG']).read_bytes()
        a, pin, catalog = approved(seed)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = str(bare(root, 'data'))
            garden = str(bare(root, 'garden'))
            work = bare(root, 'first')
            source = GitFiles(work, data, git, 'refs/heads/cycle', (STATE_PATH, SNAPSHOT))
            store = GitFiles(work, garden, git, 'refs/heads/cycle', (RECEIPT, OUTPUT))
            fixture = Sources()
            head, raw, _ = shadow_cycle(source, seed, a, pin, fixture.rest(), None, catalog, AT)
            ask = dict(commit=head, authority=pin, pin=sha(raw))
            with self.assertRaises(Blocked):
                input_snapshot(source, dict(ask, authority='9' * 64))
            first = lambda: bootstrap(seed, artwork)
            render_head, flag = render_cycle(store, source, ask, first, PROFILE_SEED, sha(artwork))
            self.assertEqual(flag, 'RENDERED')
            old_state, previous = restore(store.read(render_head))
            self.assertNotEqual(previous.svg, artwork)
            self.assertEqual(old_state['profile']['before'], sha(artwork))

            fresh = bare(root, 'fresh')
            store = GitFiles(fresh, garden, git, 'refs/heads/cycle', (RECEIPT, OUTPUT))
            source = GitFiles(fresh, data, git, 'refs/heads/cycle', (STATE_PATH, SNAPSHOT))
            # The input's catalog fingerprint changes. The labels, projects
            # and flags that control the renderer are unchanged.
            alternate = (catalog[0], ['renamed-task'])
            head, raw, _ = shadow_cycle(source, seed, a, pin, fixture.rest(), None, alternate, LATER)
            self.assertEqual(sha(raw), ask['pin'])
            self.assertEqual(render_cycle(store, source, dict(ask, commit=head), first,
                                          PROFILE_SEED, sha(artwork)), (render_head, 'REPLAY'))
            reviewed_pin = '8' * 64
            head, raw, _ = shadow_cycle(source, seed, a, reviewed_pin, fixture.rest(), None, alternate, LATER)
            reopened, flag = render_cycle(store, source, dict(commit=head, authority=reviewed_pin, pin=sha(raw)),
                                           first, PROFILE_SEED, sha(artwork))
            self.assertEqual(flag, 'REPLAY')
            replay, kept = restore(store.read(reopened))
            self.assertEqual(replay['authority'], reviewed_pin)
            self.assertEqual(kept, previous)
            projects = [dict(p, collaboration=False if p['collaboration'] is None else p['collaboration'])
                        for p in catalog[0]]
            self.assertNotEqual(projects, catalog[0])
            head, raw, _ = shadow_cycle(source, seed, a, reviewed_pin, fixture.rest(), None,
                                       (projects, catalog[1]), '2026-12-10T02:00:00Z')
            def forbid_render(doc):
                self.fail('unexpected render')
            update = dict(commit=head, authority=reviewed_pin, pin=sha(raw))
            next_head, flag = render_cycle(store, source, update, first, PROFILE_SEED, sha(artwork),
                                           renderer=forbid_render)
            self.assertEqual(flag, 'ARTISTIC_NOOP')
            state, kept = restore(store.read(next_head))
            self.assertEqual(kept.svg, previous.svg)
            self.assertNotEqual(state['receipt']['processed'], state['receipt']['represented'])

    def test_same_standing_grant_flows_through_two_successive_outputs(self):
        seed = Path(os.environ['RECOVERY_SEED_FILE']).read_bytes()
        artwork = Path(os.environ['RECOVERY_SEED_SVG']).read_bytes()
        _, migration_pin, _ = approved(seed)
        rules = standing(migration_pin)
        peer = StandingPeer()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data, garden = (str(bare(root, name)) for name in ('data', 'garden'))
            work = bare(root, 'first')
            source = GitFiles(work, data, git, 'refs/heads/cycle', (STATE_PATH, SNAPSHOT))
            store = GitFiles(work, garden, git, 'refs/heads/cycle', (RECEIPT, OUTPUT))
            collect(source, seed, peer, AT, standing_args=rules)
            previous = None
            for oid, at in ((C, LATER), (D, AT2)):
                peer.add(oid)
                tip, raw, state = collect(source, seed, peer, at, notice=notice(oid), standing_args=rules)
                request = dict(commit=tip, authority=state['authority'], pin=sha(raw), standing=rules[1])
                with self.assertRaisesRegex(Blocked, 'handoff drift'):
                    input_snapshot(source, dict(request, standing='9'*64))
                rendered, flag = render_cycle(store, source, request, lambda: bootstrap(seed, artwork),
                                              PROFILE_SEED, sha(artwork))
                self.assertEqual(flag, 'RENDERED')
                stored, candidate = restore(store.read(rendered))
                self.assertEqual(stored['standing'], rules[1])
                self.assertNotEqual(candidate.svg, previous)
                previous = candidate.svg
                if oid == C:
                    fresh = bare(root, 'second')
                    source = GitFiles(fresh, data, git, 'refs/heads/cycle', (STATE_PATH, SNAPSHOT))
                    store = GitFiles(fresh, garden, git, 'refs/heads/cycle', (RECEIPT, OUTPUT))
            self.assertEqual(render_cycle(store, source, request, lambda: bootstrap(seed, artwork),
                                          PROFILE_SEED, sha(artwork)), (rendered, 'REPLAY'))

    def test_verified_external_contribution_crosses_the_existing_snapshot_contract(self):
        from adapters import Response
        from fixture import BASE, commit, pr
        from recovery_workflow import GitHubProofs, OWNER
        from snapshot_provider import encode
        from test_recovery_standing import INDEX

        seed = Path(os.environ['RECOVERY_SEED_FILE']).read_bytes()
        artwork = Path(os.environ['RECOVERY_SEED_SVG']).read_bytes()
        authority, pin, catalog = approved(seed)
        rules, _ = standing(pin)
        rules = dict(rules, sources={INDEX: ['collaboration']})
        grant = (rules, sha(encode(rules)))
        peer = StandingPeer()
        workflow = GitHubProofs({INDEX: {'project': 'index-html'}}, None, None, None)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data, garden, work = (bare(root, tag) for tag in ('data', 'garden', 'runner'))
            source = GitFiles(work, str(data), git, 'refs/heads/cycle', (STATE_PATH, SNAPSHOT))
            store = GitFiles(work, str(garden), git, 'refs/heads/cycle', (RECEIPT, OUTPUT))

            def snapshot(at, notice=None):
                tip, raw, _ = shadow_cycle(source, seed, authority, pin, peer.rest(), notice, catalog, at,
                                           standing=grant, signatures=peer.signature, workflow=workflow)
                return dict(commit=tip, authority=pin, pin=sha(raw), standing=grant[1]), json.loads(raw)

            _, baseline = snapshot(AT)
            peer.add(C)
            change = pr(16, LATER, state='closed', merged=True, merged_at=LATER, merge_commit_sha=C,
                        user={'id': 42}, merged_by={'id': OWNER},
                        base={'ref':'main', 'repo':{'id':int(INDEX)}},
                        head={'sha':D, 'repo':{'id':221}}, commits=1)
            peer.index.prs = [change]
            def source_pr(repo, route, query):
                replies = {BASE + '/pulls/16': change, BASE + '/pulls/16/commits': [commit(D)]}
                return Response(200, replies[route]) if route in replies else None

            peer.index.hook = source_pr
            request, updated = snapshot(LATER, dict(source=INDEX, kind='collaboration', native='16'))
            def count_state(document):
                return {label: {k: v for k, v in meta.items() if k != 'evidence_sha256'}
                        for label, meta in document['metrics'].items()}

            self.assertEqual(count_state(updated), count_state(baseline))
            self.assertEqual([p['id'] for p in updated['projects'] if p['collaboration'] is True], ['index-html'])
            stub = lambda document: (b'<svg/>',)
            initial = lambda: bootstrap(seed, artwork)
            render_cycle(store, source, request, initial, PROFILE_SEED, sha(artwork), renderer=stub)
            self.assertEqual(snapshot(AT2)[0], request)
            self.assertEqual(render_cycle(store, source, request, initial, PROFILE_SEED, sha(artwork),
                                          renderer=stub)[1], 'REPLAY')

    def test_successor_readback_reconciles_exact_child(self):
        seed = Path(os.environ['RECOVERY_SEED_FILE']).read_bytes()
        a, pin, catalog = approved(seed)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            work = bare(root, 'writer')
            data = GitFiles(work, str(bare(root, 'data')), git, 'refs/heads/cycle', (STATE_PATH, SNAPSHOT))
            output = GitFiles(work, str(bare(root, 'public')), git, 'refs/heads/cycle', (SNAPSHOT,))
            fc08 = output.save(None, {SNAPSHOT: seed})
            head, raw, state = shadow_cycle(data, seed, a, pin, Sources().rest(), None, catalog, AT)
            # Map the reference repo's FC08 seed to the local fixture root.
            # Exercise the recovery path after an exact successor push.
            state = dict(state, public_head=fc08, public_pin=FC08_PIN)
            published = output.save(fc08, {SNAPSHOT: raw})
            tip = publish_successor(data, output, head, raw, state)
            self.assertEqual(output.current()[0], published)
            self.assertEqual(json.loads(data.read(tip)[STATE_PATH])['payload']['public_head'], published)


class HostedCredentialRouting(unittest.TestCase):
    def test_metadata_and_writer_credentials_are_separate(self):
        from contextlib import contextmanager
        from unittest.mock import patch
        from . import recovery_hosted as hosted

        class StopBeforeIO(Exception):
            pass

        for mode, token, expected in (
                ('render', 'fixture-runner', [
                    ('BeerBelgio/DataBrag', None, 'fixture-runner'),
                    ('BeerBelgio/DiGEST', 'fixture-runner', 'fixture-runner'),
                    ('BeerBelgio/BeerBelgio', None, 'fixture-runner')]),
                ('publish', 'fixture-publisher', [
                    ('BeerBelgio/DataBrag', None, 'fixture-reader'),
                    ('BeerBelgio/DiGEST', None, 'fixture-reader'),
                    ('BeerBelgio/BeerBelgio', 'fixture-publisher', 'fixture-reader')])):
            calls = []

            @contextmanager
            def workspace(locator, token=None, *, metadata_token=None):
                calls.append((locator, token, metadata_token))
                yield None, locator, None

            with self.subTest(mode=mode), patch.dict(os.environ, {
                    'GITHUB_EVENT_PATH': 'fixture.json', 'GH_TOKEN': token,
                    'RECOVERY_READ_TOKEN': 'fixture-reader'}, clear=True), \
                    patch.object(hosted.Path, 'read_bytes', return_value=b'{}'), \
                    patch.object(hosted, 'trusted_context', return_value={}), \
                    patch.object(hosted, 'github_workspace', side_effect=workspace), \
                    patch.object(hosted, 'profile_version', side_effect=StopBeforeIO):
                with self.assertRaises(StopBeforeIO):
                    hosted.main(mode)
            self.assertEqual(calls, expected)


class KeylessConsumerAdmission(unittest.TestCase):
    def test_exact_keyless_grant_admission_and_negative_controls(self):
        import base64
        from unittest.mock import patch
        from recovery_standing import RULES, OWNER
        from snapshot_provider import encode
        from test_recovery_standing import EXPIRES
        from . import recovery_hosted as hosted

        migration = '4' * 64
        doc = dict(schema=RULES, migration=migration, owner=OWNER, valid_from=AT,
                   expires=EXPIRES, sources={'1478953693':['merge']}, keys={})
        for sources, valid in ((doc['sources'], True), ({'1383674086':['release']}, True),
                               ({'1383674086':['commit']}, False),
                               ({'1383674086':['pages']}, False),
                               ({'1383674086':['collaboration','release']}, False)):
            with self.subTest(sources=sources):
                raw = encode(dict(doc, sources=sources))
                grant_pin = sha(raw)
                head = 'a' * 40
                env = dict(GITHUB_REPOSITORY='BeerBelgio/DiGEST',
                           GITHUB_REPOSITORY_ID=hosted.REPOSITORY_ID,
                           GITHUB_REF='refs/heads/main', GITHUB_WORKFLOW_REF=hosted.WORKFLOW,
                           GITHUB_SHA=head, GITHUB_WORKFLOW_SHA=head, RECOVERY_DG_HEAD=head,
                           GITHUB_EVENT_NAME='workflow_dispatch', GITHUB_RUN_ATTEMPT='1',
                           RECOVERY_MODE='shadow', RECOVERY_RENDER_SENDER_ID='511',
                           RECOVERY_AUTHORITY_SHA256=migration, RECOVERY_STANDING_ENABLED='yes',
                           RECOVERY_STANDING_B64=base64.b64encode(raw).decode(),
                           RECOVERY_STANDING_SHA256=grant_pin)
                event = dict(sender={'id':511}, inputs=dict(commit=head, pin='b'*64,
                             authority=migration, standing=grant_pin))
                with patch.object(hosted, 'now', return_value=AT):
                    if not valid:
                        with self.assertRaisesRegex(Blocked, 'signing keys required'):
                            hosted.trusted_context(env, event, ('shadow',))
                        continue
                    self.assertEqual(hosted.trusted_context(env, event, ('shadow',)), event['inputs'])
                    with self.assertRaisesRegex(Blocked, 'standing pin'):
                        hosted.trusted_context(env, dict(event, inputs=dict(event['inputs'], standing='c'*64)), ('shadow',))
                    with self.assertRaisesRegex(Blocked, 'standing pin'):
                        hosted.trusted_context(dict(env, RECOVERY_STANDING_ENABLED='no'), event, ('shadow',))
                with patch.object(hosted, 'now', return_value=EXPIRES):
                    with self.assertRaisesRegex(Blocked, 'inactive'):
                        hosted.trusted_context(env, event, ('shadow',))


class ScopedMergesConsumer(unittest.TestCase):
    def test_scoped_zero_increment_and_replay_with_real_renderer(self):
        from test_recovery_merges_boundary import BoundaryProjection
        from recovery_operational import read_state
        fixture = BoundaryProjection('test_positive_zero_increment_and_replay')
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        artwork = Path(os.environ['RECOVERY_SEED_SVG']).read_bytes()
        garden = str(bare(fixture.root,'garden'))
        previous_svg = None
        for expected, at in ((119, AT),(120, LATER)):
            if expected == 120:
                fixture.add()
            tip, raw, state = fixture.cycle(at)
            self.assertEqual(read_state(fixture.store.read(tip))['merge_boundary'],state['merge_boundary'])
            self.assertEqual(json.loads(raw)['metrics']['MERGES']['value'],expected)
            self.assertEqual(json.loads(raw)['metrics']['MERGES']['mode'],'BASELINE_DELTA')
            request = dict(commit=tip,authority=state['authority'],pin=sha(raw),
                           standing=fixture.rules[1])
            work = bare(fixture.root,'render-'+str(expected))
            source = GitFiles(work,str(fixture.remote),git,'refs/heads/isolated',(STATE_PATH,SNAPSHOT))
            store = GitFiles(work,garden,git,'refs/heads/isolated',(RECEIPT,OUTPUT))
            with self.assertRaisesRegex(Blocked,'handoff drift'):
                input_snapshot(source,dict(request,standing='9'*64))
            initial = lambda: bootstrap(fixture.seed,artwork)
            rendered,flag = render_cycle(store,source,request,initial,PROFILE_SEED,sha(artwork))
            self.assertEqual(flag,'RENDERED')
            record,accepted = restore(store.read(rendered))
            self.assertEqual(record['standing'],fixture.rules[1])
            self.assertEqual(record['receipt']['represented']['snapshot_sha256'],sha(raw))
            self.assertNotEqual(accepted.svg,previous_svg)
            previous_svg = accepted.svg
            self.assertEqual(render_cycle(store,source,request,initial,PROFILE_SEED,sha(artwork)),
                             (rendered,'REPLAY'))
