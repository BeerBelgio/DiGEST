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
