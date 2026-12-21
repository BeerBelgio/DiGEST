"""D1 synthetic session transport and pure preview. No LIVE writes or acquisition."""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
from contextlib import contextmanager
from threading import RLock

ROOT = Path(__file__).resolve().parent
SCHEMA = 'digest-lab-session/0.1'
MAX_BYTES = 512 * 1024
PIN = 'e2400cea233117e3b9632054921a03911ac6b6b0'
SOURCE_MANIFEST = ROOT / 'docs/session-runtime.sha256'
SOURCE_MANIFEST_SHA = '1a64034f5a2a2a5976b07eba8f2d7b807e203b02c3a797e31610c9166665c911'
SOURCE_HASHES = {
    'mapping_lab.py': '270e3fe163d5fbffb2b1913624a112787eef83d97d0a12855a5c512d4b7328a4',
    'renderer_registry.py': '621a3034603918413a8516c455939224ebe7b5f37f8c232128ace150fd9e6db1',
    'runtime/contract.py': '6007315a149b2e0428241b41d77a8b3558ba3c7707ad38e2216f00239fcfaab2',
    'runtime/fixtures/initial.json': 'b29e6b353a7196cf8f15e98feb3f168f2517ad44676c085c8aa21d532f04c8b4',
}
POLICY = 'STUDY37_STATUS_MATURITY_INDEPENDENT_GROWTH_V1_PROPOSED'
STATUS = 'STUDY37_PRIVATE_LAB_PROPOSAL_NOT_LIVE'
QUALITY = 'STATUS_VERIFIED_EVIDENCE_PARTIAL__NOT_AGE'
PHASE_MATURITY = {'FINAL':1.0, 'PENDING':.83, 'CANDIDATE':.67, 'STAGING':.42, 'UNVERIFIED':.25}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(doc):
    return (json.dumps(doc, sort_keys=True, indent=2, allow_nan=False) + '\n').encode('utf-8')


def verify_sources(hashes=SOURCE_HASHES):
    for path, expected in hashes.items():
        p = ROOT / path
        if not p.is_file() or digest(p.read_bytes()) != expected:
            raise ValueError('Incompatible pinned source: ' + path)


verify_sources()
import mapping_lab as mapping
import renderer_registry as registry
import contract
for module, path in [(mapping, 'mapping_lab.py'), (registry, 'renderer_registry.py'), (contract, 'runtime/contract.py')]:
    if Path(module.__file__).resolve() != (ROOT / path).resolve():
        raise RuntimeError('Unexpected module origin: ' + module.__name__)


def runtime_hashes():
    raw = SOURCE_MANIFEST.read_bytes()
    if digest(raw) != SOURCE_MANIFEST_SHA:
        raise ValueError('Runtime fingerprint changed')
    return {path: h for h, path in (line.split('  ', 1) for line in raw.decode('utf-8').splitlines())}


def verify_runtime():
    """Strict complete runtime and font-byte preflight before full Studio37 preview."""
    verify_sources(runtime_hashes())
    folder = ROOT / 'runtime/resources/assets/fonts/m-plus-rounded-1c'
    manifest = contract.strict_load((folder / 'manifest.json').read_bytes())
    fonts = {name: info for name, info in manifest['files'].items() if name.endswith('.woff2')}
    if len(fonts) != 7:
        raise ValueError('Unexpected font inventory')
    for name, info in fonts.items():
        p = folder / name
        if not p.is_file():
            raise ValueError('Missing font: ' + name)
        raw = p.read_bytes()
        git = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        if len(raw) != info['bytes'] or digest(raw) != info['sha256'] or git != info['git_blob']:
            raise ValueError('Incompatible font: ' + name)


def engine(renderer):
    if renderer=='centric-evolution-b':
        import centric_session as c
        return c.engine()
    if renderer == 'signal-bars':
        return {'renderer':renderer, 'input_schema':'aglab-metrics/0.1',
                'mapping_schema':'aglab-mapping-session/0.1', 'source_hashes':dict(SOURCE_HASHES)}
    if renderer == 'studio37':
        return {'renderer':renderer, 'input_schema':'studio37-lab-input/0.1',
                'mapping_schema':'aglab-mapping-session/0.1', 'state_schema':'0.1.0',
                'state_policy':POLICY, 'baseline_commit':PIN,
                'runtime_manifest_sha256':SOURCE_MANIFEST_SHA}
    raise ValueError('Unknown renderer')


def exact(doc, fields):
    if type(doc) is not dict or set(doc) != set(fields.split()):
        raise ValueError('Unexpected fields')


def check_state(doc, state):
    """Transport invariants, not proof of past events."""
    _, origins, evidence, phases, _ = contract.validate(doc)
    exact(state, 'schema_version policy status project_data_quality projects')
    if (state['schema_version'],state['policy'],state['status'],state['project_data_quality']) != ('0.1.0',POLICY,STATUS,QUALITY):
        raise ValueError('Incompatible Studio37 state')
    projects = state['projects']
    if type(projects) is not dict or set(projects) != set(origins):
        raise ValueError('Checkpoint identity mismatch')
    for key, pid in origins.items():
        row = projects[key]
        exact(row,'pid phase maturity biomass evidence_peak cycle_peak')
        if type(row['pid']) is not int or row['pid'] != pid or row['phase'] != phases[key]:
            raise ValueError('Checkpoint input/state mismatch')
        m,b = row['maturity'],row['biomass']
        n,c = row['evidence_peak'],row['cycle_peak']
        if type(n) is not int or type(c) is not int or not 0 <= c <= n <= 10**9:
            raise ValueError('Invalid historical peaks')
        if n < evidence[key]['observed'] or c < evidence[key]['cycles']:
            raise ValueError('Checkpoint peak below anchor input')
        if type(m) not in (int,float) or not math.isfinite(m) or m not in PHASE_MATURITY.values() or m < PHASE_MATURITY[phases[key]]:
            raise ValueError('Invalid maturity')
        if type(b) not in (int,float) or not math.isfinite(b) or b != round(1.0-math.exp(-n/14.0),6):
            raise ValueError('Biomass inconsistent with evidence peak')
    return state


def make_anchor(doc, state):
    if type(doc) is dict and doc.get('kind')=='DERIVED_TEST_NOT_LIVE':
        import centric_session as c
        return c.make_anchor(doc,state)
    a = {'kind':'studio37-checkpoint/0.1','input':deepcopy(doc),'state':deepcopy(state),
         'input_sha256':digest(canonical(doc)), 'state_sha256':digest(canonical(state))}
    check_anchor(a)
    return a


def check_anchor(anchor):
    exact(anchor, 'kind input state input_sha256 state_sha256')
    if anchor['kind'] != 'studio37-checkpoint/0.1':
        raise ValueError('Explicit Studio37 checkpoint required')
    if anchor['input_sha256'] != digest(canonical(anchor['input'])) or anchor['state_sha256'] != digest(canonical(anchor['state'])):
        raise ValueError('Anchor component digest mismatch')
    check_state(anchor['input'],anchor['state'])
    return anchor


def components(session, anchor):
    c = {key:digest(canonical(session[key])) for key in ('dataset','preset','timeline')}
    if anchor['kind'] != 'none':
        c['anchor'] = digest(canonical(anchor))
    return c


def resolve_input(session, anchor):
    mapping.checked(session)
    renderer = session['preset']['renderer']
    if renderer == 'signal-bars':
        if anchor != {'kind':'none'}:
            raise ValueError('Stateless renderer requires none anchor')
        values,mapped,_,_ = mapping.resolve(session)
        return None,values,mapped
    if renderer != 'studio37':
        raise ValueError('Unknown renderer')
    check_anchor(anchor)
    values,mapped,_,_ = mapping.resolve(session)
    target = deepcopy(anchor['input'])
    bypid = {row['pid']:row for row in target['nuclei']}
    for key,value in mapped.items():
        if value is None:
            raise ValueError('Studio37 requires known mapped values: '+key)
        parts = key.split(':')
        if parts[0] == 'count':
            target['counts'][parts[1]] = value
        else:
            bypid[int(parts[1])][parts[2]] = value
    contract.validate(target)
    return target,values,mapped


_INVALID = (TypeError,KeyError,OverflowError,RecursionError,UnicodeError,IndexError)


def build(session, anchor=None):
    """Create canonical bytes. Studio37 requires an explicit compatible anchor."""
    try:
        s,a = deepcopy(session),deepcopy({'kind':'none'} if anchor is None else anchor)
        if s['preset']['renderer']=='centric-evolution-b':
            import centric_session as c
            return c.build(s,a)
        resolve_input(s,a)
        doc = {'schema':SCHEMA,'engine':engine(s['preset']['renderer']),'anchor':a,
               'mapping_session':s,'components':components(s,a),'publication_authorized':False}
        data = canonical(doc)
    except _INVALID as e:
        raise ValueError('Invalid session') from e
    if not 0 < len(data) <= MAX_BYTES:
        raise ValueError('Session exceeds byte budget')
    return data


def load(data, *, expected_sha256):
    """Check canonical transfer; digest must come from an independently trusted caller."""
    if type(data) is not bytes or not 0 < len(data) <= MAX_BYTES:
        raise ValueError('Invalid session bytes or size')
    if type(expected_sha256) is not str or digest(data) != expected_sha256:
        raise ValueError('Session digest mismatch')
    verify_sources()
    try:
        doc = contract.strict_load(data.decode('utf-8'))
        exact(doc,'schema engine anchor mapping_session components publication_authorized')
        s,a = doc['mapping_session'],doc['anchor']
        renderer = s['preset']['renderer']
        if renderer=='centric-evolution-b':
            import centric_session as c
            return c.load(data,doc)
        if doc['schema'] != SCHEMA or doc['engine'] != engine(renderer) or doc['publication_authorized'] is not False:
            raise ValueError('Incompatible schema, engine or publication flag')
        if renderer == 'studio37':
            runtime_hashes()
        resolve_input(s,a)
        if doc['components'] != components(s,a) or canonical(doc) != data:
            raise ValueError('Invalid component digest or canonical form')
    except _INVALID as e:
        raise ValueError('Invalid session') from e
    return doc


def plan(data, *, expected_sha256):
    """Studio37 input and prior state only; no rendering or state advancement."""
    doc = load(data,expected_sha256=expected_sha256)
    a = doc['anchor']
    if doc['engine']['renderer']=='centric-evolution-b':
        import centric_session as c
        return c.plan(doc,data)
    if doc['engine']['renderer'] != 'studio37':
        raise ValueError('Plan requires Studio37')
    target,values,mapped = resolve_input(doc['mapping_session'],a)
    return {'input':target, 'previous':deepcopy(a['state']), 'values':values, 'mapped':mapped,
            'receipt':{'schema':'digest-lab-render-plan/0.1','session_sha256':digest(data),
                       'anchor_sha256':doc['components']['anchor'], 'input_sha256':digest(canonical(target)),
                       'previous_state_sha256':a['state_sha256'],'renderer':'studio37',
                       'publication_authorized':False}}


_XML_RENDER_LOCK = RLock()
_SVG_NS = 'http://www.w3.org/2000/svg'

@contextmanager
def _svg_namespace_scope(*, bars=False):
    """Preserve historical D1 SVG bytes across mixed renderer calls.

    The frozen Studio37 vectorizer registers a default SVG namespace globally.
    The frozen Bars mapping reparses namespaced XML and historically emits ns0.
    ElementTree has no public unregister/snapshot API. Confine the CPython
    namespace table access to this candidate dispatch, restore even on failure,
    and serialize cooperating D1 renders in this process. No renderer changes.
    """
    from xml.etree import ElementTree as ET
    with _XML_RENDER_LOCK:
        table=getattr(ET,'_namespace_map',None)
        if type(table) is not dict:
            raise RuntimeError('Unsupported ElementTree namespace registry')
        prior=table.copy()
        try:
            if bars:table.pop(_SVG_NS,None)
            yield
        finally:
            table.clear();table.update(prior)


def preview(data, *, expected_sha256):
    """Common pure preview; full Studio37 runtime verified before use. No persistence."""
    doc = load(data,expected_sha256=expected_sha256)
    renderer = doc['engine']['renderer']
    if renderer=='centric-evolution-b':
        import centric_session as c
        return c.preview(doc,data)
    if renderer == 'signal-bars':
        with _svg_namespace_scope(bars=True):
            out = mapping.preview(doc['mapping_session'])
        if out['renderer'] != renderer or out['state'] is not None or out['publication_authorized'] is not False:
            raise ValueError('Unexpected renderer result')
        svg,state,values,mapped = out['svg'],None,out['values'],out['mapped']
        receipt = {'schema':'digest-lab-preview/0.1','session_sha256':digest(data),
                   'mapping_session_sha256':out['session_sha256'],'svg_sha256':digest(svg),
                   'renderer':renderer,'state_sha256':None,'publication_authorized':False}
    else:
        p = plan(data,expected_sha256=expected_sha256)
        verify_runtime()
        with _svg_namespace_scope():
            result = registry.render(renderer,p['input'],p['previous'])
        if result.checkpoint is None or result.report.get('publication_authorized') is not False:
            raise ValueError('Unexpected renderer result')
        svg,state,report = contract.read_bundle(result.checkpoint)
        if svg != result.svg or state != result.state or report != result.report:
            raise ValueError('Renderer bundle mismatch')
        check_state(p['input'],state)
        values,mapped = p['values'],p['mapped']
        receipt = {**p['receipt'],'schema':'digest-lab-preview/0.1',
                   'mapping_session_sha256':digest(canonical(doc['mapping_session'])),
                   'svg_sha256':digest(svg),'state_sha256':digest(canonical(state))}
    return {'svg':svg,'state':state,'values':values,'mapped':mapped,'receipt':receipt}
