"""Incremental recovery consumer and conditional profile writer."""
import json
import os
from pathlib import Path
import sys

from fc08_github_writer import _informational
from memory import require
from operational_snapshot import parse
from recovery_git import GitFiles, github_workspace, sealed, unseal
from recovery_operational import FC08_COMMIT, FC08_PIN, SNAPSHOT, STATE_PATH, STORAGE, oid
from mc01_prod_runtime import consumer_state as read_state
from mc01_prod_milestone import validate_snapshot
from recovery_standing import configured, now
from snapshot_provider import encode, fields, hex64, sha
from .recovery_consumer import Accepted, artistic_input, receive
from .recovery_publisher import SVG, promote_exact
from . import patrimony_cycle as garden

PROFILE_SEED = 'a5fdf5efb481cafb630a893384ae0e2f883727a7'
PROFILE_SEED_SHA = 'dadfd84b1931dd55ac22aa423299ce627bbfbb36837ed27d4f2af3b0b8cb7309'
RECEIPT = 'processed.json'
OUTPUT = 'spatophillium.svg'
RENDER_REF = 'refs/heads/recovery-shadow'
WORKFLOW = 'BeerBelgio/DiGEST/.github/workflows/recovery-render.yml@refs/heads/main'
REPOSITORY_ID = '1472046653'
RECEIPT_SCHEMA = 'digest-recovery-hosted/1'


def trusted_context(e, event, mode):
    require(e.get('GITHUB_REPOSITORY') == 'BeerBelgio/DiGEST' and e.get('GITHUB_REPOSITORY_ID') == REPOSITORY_ID and
            e.get('GITHUB_REF') == 'refs/heads/main' and e.get('GITHUB_WORKFLOW_REF') == WORKFLOW and
            e.get('GITHUB_SHA') == e.get('GITHUB_WORKFLOW_SHA') == e.get('RECOVERY_DG_HEAD') and
            e.get('GITHUB_EVENT_NAME') == 'workflow_dispatch' and e.get('GITHUB_RUN_ATTEMPT') == '1' and
            e.get('RECOVERY_MODE') in mode and
            (e.get('RECOVERY_MODE') != 'live' or e.get('RECOVERY_ALLOW_LIVE') == 'yes') and
            e.get('RECOVERY_RENDER_SENDER_ID') == str(event['sender']['id']),
            'render is paused or outside trusted main')
    selected = event['inputs']
    fields(selected, 'commit pin authority standing' if 'standing' in selected else 'commit pin authority')
    require(selected['authority'] == e.get('RECOVERY_AUTHORITY_SHA256'), 'independent authority pin')
    standing = configured(e, selected['authority'], now())
    require(selected.get('standing', '') == (standing[1] if standing else ''), 'independent standing pin')
    return selected


def restore(files):
    state = unseal(files[RECEIPT])
    base = 'authority source snapshot receipt receipt_pin svg_pin profile'
    if 'patrimony' in state:
        base += ' patrimony'
        record = garden.checkpoint.validate(state['patrimony'])
        require(state['receipt']['processed'].get('census') == record['observation_sha256'],
                'stored census binding')
    else:
        require('census' not in state['receipt']['processed'], 'missing stored census')
    fields(state, base + ' standing' if 'standing' in state else base)
    if state.get('standing'):
        hex64(state['standing'])
    fields(state['profile'], 'expected before')
    oid(state['profile']['expected'])
    oid(state['source'])
    for pin in ('authority', 'snapshot', 'receipt_pin', 'svg_pin'):
        hex64(state[pin])
    hex64(state['profile']['before'])
    require(state['svg_pin'] == sha(files[OUTPUT]), 'persisted SVG digest')
    receipt = encode(state['receipt'])
    parse(receipt, state['receipt_pin'])
    require(state['receipt']['schema'] == RECEIPT_SCHEMA and
            sha(files[OUTPUT]) == state['receipt']['svg_sha256'] and
            (state['snapshot'], state['source']) ==
            (state['receipt']['processed']['snapshot_sha256'], state['receipt']['processed']['commit']),
            'checkpoint receipt mismatch')
    return state, Accepted(receipt, files[OUTPUT])


def bootstrap(seed, svg):
    doc = _informational(seed, FC08_PIN)
    require(sha(svg) == PROFILE_SEED_SHA, 'FC08 profile seed')
    pointer = dict(snapshot_sha256=FC08_PIN, commit=FC08_COMMIT, cutoff=doc['cutoff'],
                   source_cutoffs=[[s['source_id'], s['kind'], s['cutoff']] for s in doc['sources']])
    receipt = encode(dict(schema=RECEIPT_SCHEMA, processed=pointer, represented=pointer,
                          artistic_sha256=sha(encode(artistic_input(doc))), svg_sha256=sha(svg)))
    return Accepted(receipt, svg)


def input_files(source, request):
    tip, files = source.current()
    require(tip == request['commit'] and files is not None, 'superseded DataBrag storage')
    state = read_state(files)
    require((state['authority'], state['snapshot'], state.get('standing', '')) ==
            (request['authority'], request['pin'], request.get('standing', '')), 'DataBrag handoff drift')
    return files


def input_snapshot(source, request):
    return input_files(source, request)[SNAPSHOT]


def render_production(doc, *, record=None):
    from . import snapshot_garden as renderer
    require(1 <= len(doc['projects']) <= 12, 'production n12 limit')
    panel = None if record is None else garden.display(doc, record)
    return renderer._render_doc(doc, centric=True, profile=renderer.E._ReviewProfile.PRODUCTION,
                                patrimony_display=panel)


def render_cycle(store, source, request, first_candidate, profile_head, profile_pin, renderer=render_production,
                 before_save=None, garden_mode='off'):
    source_files = input_files(source, request)
    raw = source_files[SNAPSHOT]
    census = garden.admitted(source_files, garden_mode)
    changed = census is not None
    head, files = store.current()
    standing = request.get('standing', '')
    if files:
        prior, last = restore(files)
        require(standing or not prior.get('standing'), 'standing authority revoked; last-good held')
        require(profile_pin in (prior['profile']['before'], prior['svg_pin']), 'profile artwork drift')
        changed = garden.transition(prior.get('patrimony'), census, garden_mode)
        if prior['snapshot'] == request['pin'] and not changed:
            # Neither a newer storage commit nor reapproval of the same
            # independently verified bytes requires recomputing the artwork.
            require(sha(raw) == prior['snapshot'], 'snapshot drift')
            if (prior['authority'], prior.get('standing', '')) != (request['authority'], standing):
                require(source.head() == request['commit'], 'authority superseded during replay')
                updated = {**files, RECEIPT: sealed(dict(prior, authority=request['authority'], standing=standing))}
                if before_save is not None:
                    before_save()
                head = store.save(head, updated)
            return head, 'REPLAY'
    else:
        require(profile_head == PROFILE_SEED and profile_pin == PROFILE_SEED_SHA, 'profile seed drift')
        last = first_candidate()
    if census is not None:
        require(renderer is render_production, 'unexpected census renderer')
        renderer = lambda doc: render_production(doc, record=census)
    flag, candidate = receive(raw, request['pin'], request['commit'], last_good=last,
                              last_good_pin=last.pin, renderer=renderer, validator=validate_snapshot,
                              receipt_schema=RECEIPT_SCHEMA, garden_record=census,
                              panel_transition=changed)
    binding = dict(expected=profile_head, before=profile_pin)
    record = dict(authority=request['authority'], standing=standing, source=request['commit'], snapshot=request['pin'],
                  receipt=json.loads(candidate.receipt), receipt_pin=candidate.pin,
                  svg_pin=sha(candidate.svg), profile=binding)
    if census is not None:
        record['patrimony'] = census
    result = {RECEIPT: sealed(record), OUTPUT: candidate.svg}
    restore(result)
    require(source.head() == request['commit'], 'source advanced before render readback')
    if before_save is not None:
        before_save()
    return store.save(head, result), flag


def profile_version(work, url, git, *, seed=False):
    ref = GitFiles(work, url, git, 'refs/heads/main', (SVG,))
    head = PROFILE_SEED if seed else ref.head()
    require(head is not None, 'profile missing')
    ref.g('fetch', '--depth=1', '--no-tags', url, head)
    require(int(ref.g('cat-file', '-s', head + ':' + SVG)) <= 4 * 1024 * 1024, 'profile SVG bound')
    return head, ref.g('show', head + ':' + SVG)


def rollback(e, event):
    """Owner-pinned forward restoration. Same SVG-only CAS as publication."""
    import base64

    require(e.get('RECOVERY_MODE') == 'rollback' and e.get('GITHUB_REPOSITORY_ID') == REPOSITORY_ID and
            e.get('GITHUB_REPOSITORY') == 'BeerBelgio/DiGEST' and e.get('GITHUB_REF') == 'refs/heads/main' and
            e.get('GITHUB_WORKFLOW_REF') == WORKFLOW and e.get('GITHUB_EVENT_NAME') == 'workflow_dispatch' and
            e.get('GITHUB_RUN_ATTEMPT') == '1' and str(event['sender']['id']) == '310602177' and
            e.get('GITHUB_SHA') == e.get('GITHUB_WORKFLOW_SHA') == e.get('RECOVERY_DG_HEAD'),
            'rollback requires explicit owner authority')
    raw = base64.b64decode(e['RECOVERY_ROLLBACK_B64'], validate=True)
    decision = parse(raw, e['RECOVERY_ROLLBACK_SHA256'])
    fields(decision, 'expected expected_svg prior prior_svg')
    for name in ('expected', 'prior'):
        oid(decision[name])
    for name in ('expected_svg', 'prior_svg'):
        hex64(decision[name])
    with github_workspace('BeerBelgio/BeerBelgio', e['GH_TOKEN']) as (work, url, git):
        git(work, 'fetch', '--depth=1', '--no-tags', url, decision['prior'])
        selector = decision['prior'] + ':' + SVG
        require(int(git(work, 'cat-file', '-s', selector)) <= 4 * 1024 * 1024, 'rollback SVG bound')
        svg = git(work, 'show', selector)
        status, _ = promote_exact(work, url, git, 'refs/heads/main', decision['expected'],
                                  decision['expected_svg'], svg, decision['prior_svg'])
        print(status)

def main(mode):
    e = os.environ
    event = json.loads(Path(e['GITHUB_EVENT_PATH']).read_bytes())
    if mode == 'rollback':
        return rollback(e, event)
    allowed_modes = ('shadow', 'live') if mode == 'render' else ('live',)
    request = trusted_context(e, event, allowed_modes)
    garden_mode = garden.binding(e)

    def before_save():
        require(trusted_context(e, event, allowed_modes) == request and garden.binding(e) == garden_mode,
                'standing authority or Garden binding changed')

    require(mode in ('render', 'publish'), 'invalid mode')
    # Use the runner token for public metadata; keep Git writer credentials
    # scoped to the destination and never use the publisher App for other repos.
    read_token = e['GH_TOKEN'] if mode == 'render' else e['RECOVERY_READ_TOKEN']
    with github_workspace('BeerBelgio/DataBrag', metadata_token=read_token) as (dw, du, dg):
        source = GitFiles(dw, du, dg, STORAGE, (STATE_PATH, SNAPSHOT))
        with github_workspace('BeerBelgio/DiGEST', e['GH_TOKEN'] if mode == 'render' else None,
                              metadata_token=read_token) as (sw, su, sg):
            store = GitFiles(sw, su, sg, RENDER_REF, (RECEIPT, OUTPUT))
            with github_workspace('BeerBelgio/BeerBelgio', e['GH_TOKEN'] if mode == 'publish' else None,
                                  metadata_token=read_token) as (pw, pu, pg):
                profile_head, profile_bytes = profile_version(pw, pu, pg)
                if mode == 'render':
                    def first():
                        seed_reader = GitFiles(dw, du, dg, 'refs/heads/snapshot-output', (SNAPSHOT,))
                        seed = seed_reader.read(FC08_COMMIT)[SNAPSHOT]
                        _, artwork = profile_version(pw, pu, pg, seed=True)
                        return bootstrap(seed, artwork)

                    head, state = render_cycle(store, source, request, first, profile_head, sha(profile_bytes), before_save=before_save, garden_mode=garden_mode)
                    with open(e['GITHUB_OUTPUT'], 'a', encoding='utf-8') as stream:
                        print('render_head=' + head, file=stream)
                    print(state)
                else:
                    # Restore/promotion is permitted only from the exact profile
                    # parent recorded by the independently authorized render.
                    source_files = input_files(source, request)
                    raw = source_files[SNAPSHOT]
                    census = garden.admitted(source_files, garden_mode)
                    public = GitFiles(dw, du, dg, 'refs/heads/snapshot-output', (SNAPSHOT,))
                    public_head, published = public.current()
                    require(published is not None and published[SNAPSHOT] == raw, 'public snapshot not verified')
                    head, files = store.current()
                    require(head == e.get('RECOVERY_RENDER_HEAD') and files is not None, 'render state changed')
                    state, candidate = restore(files)
                    require(state.get('patrimony') == census, 'publication census mismatch')
                    require((state['authority'], state['snapshot'], state.get('standing', '')) ==
                            (request['authority'], request['pin'], request.get('standing', '')),
                            'publication request mismatch')
                    if sha(profile_bytes) == state['svg_pin']:
                        print('SVG_NOOP')
                        return
                    require(profile_head == state['profile']['expected'], 'profile moved; reconcile')
                    require(source.head() == request['commit'] and store.head() == head and
                            public.head() == public_head, 'source moved before publish')
                    before_save()
                    status, _ = promote_exact(pw, pu, pg, 'refs/heads/main', profile_head,
                                              state['profile']['before'], candidate.svg, state['svg_pin'])
                    print(status)


if __name__ == '__main__':
    main(sys.argv[1])
