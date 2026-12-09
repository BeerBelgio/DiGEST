"""Two independent hosted runners, using synthetic Git remotes only."""
from pathlib import Path
import sys
import time

from memory import require
from operational_snapshot import parse
from snapshot_output import _Writer, REF, git
from recovery_cycle import SyntheticStorage, reconcile_output
from snapshot_provider import encode, sha
from test_recovery_cycle import fixture_cycle, qualification_step
from .recovery_consumer import Accepted, receive
from .recovery_publisher import promote, SVG
from .test_recovery_consumer import forward_metadata, seed_profile


def directory(root, name):
    path = root/name
    path.mkdir()
    return path


def initialize(root):
    root.mkdir(exist_ok=False)
    work = directory(root, 'runner-one')
    journals = directory(root, 'journal')
    outputs = directory(root, 'snapshots')
    for path in (work, journals, outputs):
        git(path, 'init', '--bare')
    return work, journals, outputs


def cycle(stage, root):
    seed = fixture_cycle(0)
    if stage == 1:
        work, journals, outputs = initialize(root)
        state = SyntheticStorage(work, journals)
        writer = _Writer(REF, git)
        seed_head = writer.prepare(work, str(outputs), None, None, seed, sha(seed))
        writer.publish(work, str(outputs), None, seed_head, None, seed, sha(seed))
        _, artwork = receive(seed, sha(seed), seed_head)
        # Second clean rendering of the same qualified input on this runner.
        require(receive(seed, sha(seed), seed_head)[1] == artwork, 'determinism')
        pubwork = directory(root, 'publisher-one')
        target = directory(root, 'profile')
        profile = seed_profile(pubwork, target, artwork.svg)
        prior = dict(synthetic=True, decisions=[], head=seed_head, pin=sha(seed),
                     candidate_pin=artwork.pin, profile=profile)
        checkpoint = state.save(None, prior)
    else:
        journals, outputs, target = root/'journal', root/'snapshots', root/'profile'
        work = directory(root, 'runner-two')
        git(work, 'init', '--bare')
        state = SyntheticStorage(work, journals)
        writer = _Writer(REF, git)
        checkpoint = state.head()
        prior = state.load(checkpoint)
        artwork = Accepted((root/'last-good.json').read_bytes(), (root/'last-good.svg').read_bytes())
        parse(artwork.receipt, prior['candidate_pin'])
        expected = writer.read(work, str(outputs), prior['head'], prior['pin'])
        # Independent Ubuntu runner recomputes the preceding output from the
        # exact snapshot stored in the simulated public output ref.
        require(receive(expected[0], prior['pin'], prior['head'])[1] == artwork, 'cross-runner determinism')
        pubwork = directory(root, 'publisher-two')
        git(pubwork, 'init', '--bare')

    raw, decisions = qualification_step(stage, seed, prior['decisions'])
    pin = sha(raw)
    intent = dict(synthetic=True, prior=prior, candidate=raw.hex(), pin=pin, decisions=decisions)
    pending = state.save(checkpoint, intent)
    candidate = writer.prepare(work, str(outputs), prior['head'], prior['pin'], raw, pin)
    require(writer.publish(work, str(outputs), prior['head'], candidate, prior['pin'],
                           raw, pin) == 'UPDATED', 'expected successor')
    # Simulate the publisher's process disappearing after output CAS. The
    # replacement holds only the persisted intent and the output repository.
    recovery = directory(root, 'recover-' + str(stage))
    git(recovery, 'init', '--bare')
    state = SyntheticStorage(recovery, journals)
    saved_intent = state.load(state.head())
    require(saved_intent == intent and state.head() == pending, 'persistent intent drift')
    prior = saved_intent['prior']
    raw = bytes.fromhex(saved_intent['candidate'])
    pin = saved_intent['pin']
    writer = _Writer(REF, git)
    recovered = reconcile_output(writer, recovery, str(outputs), prior['head'], raw, pin)
    require(recovered == candidate, 'lost handoff reconciliation')
    readback, _ = writer.read(recovery, str(outputs), recovered, pin)
    flag, rendered = receive(readback, pin, recovered, last_good=artwork, last_good_pin=artwork.pin)
    require(flag == 'RENDERED', 'changed artistic input')
    if stage == 2:
        meta = forward_metadata(readback)
        def forbid_render(doc):
            raise AssertionError('metadata-only input rendered')
        noop, observed = receive(meta, sha(meta), 'd'*40, last_good=rendered,
                                last_good_pin=rendered.pin, renderer=forbid_render)
        require(noop == 'ARTISTIC_NOOP' and observed.svg == rendered.svg, 'artistic NOOP')
        flag, head = promote(pubwork, target, prior['profile'], sha(artwork.svg), rendered.svg,
                             sha(rendered.svg), mode='paused-test')
        require(flag == 'HELD' and head == prior['profile'], 'publication pause')
    flag, profile = promote(pubwork, target, prior['profile'], sha(artwork.svg), rendered.svg,
                            sha(rendered.svg), mode='active-test')
    require(flag == 'PUBLISHED_SYNTHETIC', 'conditional promotion')
    require(git(target, 'diff-tree', '-r', '--name-only', prior['profile'], profile) ==
            (SVG+'\n').encode(), 'profile delta')
    saved = dict(synthetic=True, decisions=saved_intent['decisions'], head=recovered, pin=pin,
                 candidate_pin=rendered.pin, profile=profile)
    tip = state.save(pending, saved)
    require(state.save(tip, saved) == tip, 'state replay')
    require(receive(raw, pin, candidate, last_good=rendered, last_good_pin=rendered.pin) ==
            ('REPLAY', rendered), 'consumer replay')
    (root/'last-good.json').write_bytes(rendered.receipt)
    (root/'last-good.svg').write_bytes(rendered.svg)
    print(encode(dict(stage=stage, snapshot_sha256=pin, svg_sha256=sha(rendered.svg),
                      checkpoint=tip, result='SYNTHETIC_PASS')).decode().strip())


if __name__ == '__main__':
    phase = int(sys.argv[1])
    require(phase in (1, 2), 'qualification stage')
    started = time.monotonic()
    cycle(phase, Path(sys.argv[2]).resolve())
    print('Synthetic cycle seconds:', round(time.monotonic()-started, 2))
