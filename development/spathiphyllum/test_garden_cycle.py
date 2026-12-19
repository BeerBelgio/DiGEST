"""Use pinned public bytes and disposable local Git refs. No network or deployment."""
from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET

from mc01_prod_milestone import compatibility, pack
from mc01_recovery import STATE, SNAPSHOT
from patrimony import checkpoint as cp
from recovery_git import GitFiles
from snapshot_output import git
from snapshot_provider import sha
from . import patrimony_cycle as garden
from . import recovery_hosted as h
from .recovery_publisher import promote_exact, SVG
from .garden_report import REPORT, update_report


class Cycle(unittest.TestCase):
    def test_explicit_revision_pair(self):
        db, dg = 'a'*40, 'b'*40
        env = dict(RECOVERY_DB_HEAD=db, RECOVERY_DG_HEAD=dg)
        self.assertEqual(garden.binding(env), 'off')
        for mode in ('legacy', 'active'):
            env['PATRIMONY_GARDEN_BINDING'] = ':'.join((mode, db, dg))
            self.assertEqual(garden.binding(env), mode)
            for k in ('RECOVERY_DB_HEAD', 'RECOVERY_DG_HEAD'):
                with self.assertRaises(ValueError):
                    garden.binding(dict(env, **{k: 'c'*40}))

    def test_census_only_replay_and_forward_rollback(self):
        self.assertEqual(os.environ['GIT_ALLOW_PROTOCOL'], 'file')
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)

        def bare(name):
            path = root / name
            path.mkdir()
            git(path, 'init', '--bare', '--template=')
            return path

        def storage(name, paths):
            return GitFiles(bare(name+'-work'), str(bare(name)), git,
                            'refs/heads/isolated', paths)

        source = storage('data', (STATE, SNAPSHOT))
        store = storage('digest', (h.RECEIPT, h.OUTPUT))
        profile = storage('profile', (SVG, REPORT))
        seed = {STATE: Path(os.environ['PATRIMONY_CHECKPOINT']).read_bytes(),
                SNAPSHOT: Path(os.environ['PATRIMONY_LEGACY']).read_bytes()}
        prior = {h.RECEIPT: (Path(os.environ['RUNNER_TEMP'])/'prior.json').read_bytes(),
                 h.OUTPUT: (Path(os.environ['RUNNER_TEMP'])/'prior.svg').read_bytes()}
        old, artifact = h.restore(prior)
        self.assertEqual(sha(artifact.svg), 'fec7cbc8c95250f77ad5113bd1f1bf0e13aaf1b1cd3c336cece90c9fddf3643f')
        self.assertEqual(old['snapshot'], sha(seed[SNAPSHOT]))
        store.save(None, prior)
        profile.save(None, {SVG: artifact.svg, REPORT: b'Intro\n<!-- garden:begin -->\n<!-- garden:end -->\nEnd'})
        base, state = compatibility(seed)
        source.save(None, seed)
        data = json.loads(Path(os.environ['PATRIMONY_AGGREGATE']).read_bytes())

        def observe(at):
            state[cp.KEY] = cp.select(state.get(cp.KEY), data, at)
            files = pack(base, state)
            self.assertTrue(files[SNAPSHOT] == seed[SNAPSHOT])
            source.save(source.head(), files)

        def cycle(mode, expected, publish=True):
            ask = dict(commit=source.head(), pin=old['snapshot'], authority=old['authority'],
                       standing=old['standing'])
            ph, pf = profile.current()
            previous = store.head()
            head, flag = h.render_cycle(store, source, ask, None, ph, sha(pf[SVG]), garden_mode=mode,
                                        profile_report=pf[REPORT])
            self.assertEqual(flag, expected)
            self.assertEqual(previous == head, expected == 'REPLAY')
            saved, accepted = h.restore(store.read(head))
            self.assertEqual(saved.get('patrimony'), garden.admitted(h.input_files(source, ask), mode))
            if publish:
                report = (update_report(pf[REPORT], json.loads(seed[SNAPSHOT]), saved['patrimony'])
                          if 'patrimony' in saved else None)
                status, after = promote_exact(profile.work, profile.address, git, profile.ref, ph,
                                              sha(pf[SVG]), accepted.svg, sha(accepted.svg), report=report)
                self.assertEqual(after == ph, accepted.svg == pf[SVG] and report in (None, pf[REPORT]))
            return accepted.svg

        cycle('off', 'REPLAY')
        cycle('active', 'REPLAY')
        observe('2026-12-18T12:00:00Z')
        cycle('off', 'REPLAY')
        first = cycle('active', 'RENDERED')
        self.assertTrue(first == cycle('active', 'REPLAY'))
        data['metrics']['LOC'] -= 1
        data['detail']['source']['loc_unique'] -= 1
        data['evidence_sha256'] = 'b'*64
        observe('2026-12-18T12:01:00Z')
        previous = profile.head()
        second = cycle('active', 'ARTISTIC_NOOP')
        self.assertTrue(first == second)
        self.assertEqual(git(Path(profile.address), 'diff-tree', '-r', '--name-only', previous,
                             profile.head()), b'ABOUT-GARDEN.md\n')
        self.assertIn(b'97,108', profile.current()[1][REPORT])
        desc = ET.fromstring(second).find('{http://www.w3.org/2000/svg}desc').text
        self.assertIn('LINES OF CODE: 97.1K', desc)
        self.assertNotIn('non-live', desc)
        self.assertNotIn('BUILDS:', desc)
        for key in ('RELEASES','COMMITS','MERGES','PROJECTS','ACTIVITIES'):
            self.assertIn(key + ': ' + str(json.loads(seed[SNAPSHOT])['metrics'][key]['value']), desc)
        prior_record = deepcopy(state[cp.KEY])
        data['evidence_sha256'] = 'c'*64
        observe('2026-12-18T12:02:00Z')
        self.assertTrue(second == cycle('active', 'ARTISTIC_NOOP'))
        with self.assertRaises(ValueError):
            garden.transition(state[cp.KEY], prior_record, 'active')
        with self.assertRaises(ValueError):
            cycle('off', 'REPLAY')
        from patrimony.projection import POLICY, PROVIDER
        data.update(policy_sha256=POLICY, provider_sha256=PROVIDER, evidence_sha256='d'*64)
        data['metrics']['LOC'] = data['detail']['source']['loc_unique'] = 97099
        observe('2026-12-18T12:03:00Z')
        third = cycle('active', 'RENDERED')
        self.assertIn(b'LINES OF CODE: 97.0K', third)
        self.assertIn(b'97,099', profile.current()[1][REPORT])
        self.assertTrue(third == cycle('active', 'REPLAY'))
        before = profile.head()
        restored = cycle('legacy', 'RENDERED')
        self.assertTrue(restored == artifact.svg)
        self.assertEqual(git(Path(profile.address), 'rev-parse', profile.head()+'^').decode().strip(), before)
        self.assertTrue(profile.current()[1][SVG] == artifact.svg)
        self.assertEqual(compatibility(source.current()[1])[1][cp.KEY], state[cp.KEY])
        print('GARDEN_CYCLE_PASS loc=97109->97108->97099 legacy_snapshot=unchanged rollback=' + sha(restored))
