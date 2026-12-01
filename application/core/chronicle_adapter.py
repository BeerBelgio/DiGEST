"""Independent, offline reader of the documented experimental Chronicle 0.2 format."""
from dataclasses import dataclass
from datetime import datetime
import hashlib
import hmac
import json
import re

SCHEMA = 'chronicle-projection/0.2'
BYTE_CAP = 32 * 1024 * 1024
ITEM_CAP = 100_000
KINDS = frozenset(('repository', 'branch', 'commit', 'pr', 'release', 'run'))
ACTIONS = frozenset(('FIRST_OBSERVED', 'UPDATED', 'REAPPEARED', 'REMOVED', 'UNREACHABLE', 'REVIEW_REQUIRED', 'REMOVAL_WITHOUT_PRIOR_OBSERVATION'))
GAPS = frozenset(('ACCESS_VISIBILITY', 'API_NOT_SNAPSHOT_ISOLATED', 'BETWEEN_POLLS', 'LATE_OUTSIDE_WINDOW'))
BASE_LIMITS = ('NOT_LOSSLESS', 'NOT_AN_IMPORT_FORMAT', 'NO_RAW_EVIDENCE', 'NOT_EXHAUSTIVE_HISTORY', 'NOT_ANONYMOUS')
HEX = re.compile(r'[0-9a-f]{64}\Z')
NUM = r'[1-9][0-9]{0,19}'
UTC = re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z', re.ASCII)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def shaped(obj, *keys):
    check(type(obj) is dict and obj.keys() == set(keys), 'Unexpected fields')


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        check(key not in result, 'Duplicate JSON key')
        result[key] = value
    return result


def decode(raw):
    obj = json.loads(raw.decode('utf-8'), object_pairs_hook=unique_pairs)
    check(canonical(obj) == raw, 'Noncanonical JSON')
    return obj


def ident(value, pattern=HEX):
    check(type(value) is str and re.fullmatch(pattern, value) is not None, 'Invalid identifier')


def time(value):
    check(type(value) is str and UTC.fullmatch(value) is not None, 'Invalid UTC timestamp')
    return datetime.fromisoformat(value[:-1] + '+00:00')


@dataclass(frozen=True, slots=True)
class Snapshot:
    body: bytes
    manifest: bytes
    trusted_digest: str
    source_instance: str

    def documents(self):
        # Return fresh objects. No mutable references into the validated view.
        return decode(self.manifest[:-1]), tuple(decode(r) for r in self.body.split(b'\n')[:-1])


def load(body, manifest, *, trusted_digest, source_instance):
    """The caller supplies trust digest and a stable, explicit source instance.
    Local identity is archive-local; the caller must not reuse instance across archives.
    """
    try:
        ident(source_instance, r'[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}')
        ident(trusted_digest)
        check(type(body) is bytes and type(manifest) is bytes, 'Bytes required')
        check(len(body) + len(manifest) <= BYTE_CAP, 'Byte budget exceeded')
        check(hmac.compare_digest(sha(manifest), trusted_digest), 'Manifest receipt mismatch')
        check(manifest.endswith(b'\n') and (not body or body.endswith(b'\n')), 'Missing newline')
        doc = decode(manifest[:-1])
        shaped(doc, 'schema','mode','lineage','record_count','data_sha256','coverage','limitations')
        check(doc['schema'] == SCHEMA and doc['mode'] in ('local','pseudonymous'), 'Unsupported format')
        pseudo = doc['mode'] == 'pseudonymous'
        if pseudo:
            ident(doc['lineage'])
        else:
            check(doc['lineage'] is None, 'Local lineage must be null')
        check(doc['limitations'] == list(BASE_LIMITS) + ['PSEUDONYMOUS_NOT_ANONYMOUS' if pseudo else 'LOCAL_REFERENCES_ONLY'], 'Unsupported limitations')
        check(doc['data_sha256'] == sha(body), 'Body digest mismatch')
        check(type(doc['record_count']) is int and 0 <= doc['record_count'] <= ITEM_CAP, 'Record budget')
        check(type(doc['coverage']) is list and 1 <= len(doc['coverage']) <= 1000, 'Scope budget')
        scopes = {}
        window_count = 0
        for entry in doc['coverage']:
            shaped(entry,'scope','kind','revision','cutoff','windows')
            kind, scope, revision = entry['kind'], entry['scope'], entry['revision']
            check(kind in KINDS, 'Unknown scope kind')
            ident(scope, HEX if pseudo else r'repo:' + NUM + ':' + kind)
            check(scope not in scopes, 'Repeated scope')
            cutoff = time(entry['cutoff'])
            check(type(revision) is int and 1 <= revision <= ITEM_CAP - window_count, 'Coverage budget')
            check(type(entry['windows']) is list and len(entry['windows']) == revision, 'Coverage revision gap')
            last = None
            for i, window in enumerate(entry['windows'], 1):
                shaped(window,'revision','scope','quality','gaps','since','until')
                check(type(window['revision']) is int and window['revision'] == i, 'Window sequence')
                check(window['scope'] in ('ENUMERATION','PINNED_MAIN_ANCESTRY','UPDATED_WINDOW'), 'Unsupported window')
                check(window['quality'] == 'OBSERVED_NOT_EXHAUSTIVE_HISTORY', 'Unsupported coverage quality')
                gaps = window['gaps']
                check(type(gaps) is list and all(g in GAPS for g in gaps) and gaps == sorted(set(gaps)), 'Invalid gap declaration')
                end = time(window['until'])
                check(window['since'] is None or time(window['since']) <= end, 'Inverted window')
                check(last is None or last <= end, 'Regressed coverage')
                last = end
            check(last == cutoff, 'Cutoff mismatch')
            scopes[scope] = (kind, cutoff)
            window_count += revision
        check(body.count(b'\n') == doc['record_count'], 'Record count mismatch')
        ids, observations, heads, correction_numbers = set(), {}, {}, {}
        for raw in body.split(b'\n')[:-1]:
            row = decode(raw)
            check(type(row) is dict and row.get('type') in ('observation','correction'), 'Record type')
            observation = row['type'] == 'observation'
            common = ('type','scope','kind','id')
            shaped(row,*common,*('resource','action','observed_at','source_at','previous') if observation else ('target','recorded_at'))
            scope, key = row['scope'], row['id']
            check(scope in scopes and row['kind'] == scopes[scope][0], 'Record outside coverage')
            if pseudo:
                ident(key)
            elif observation:
                ident(key, r'observation:' + NUM)
            else:
                number = correction_numbers.get(scope,0) + 1
                check(key == f'{scope}:correction:{number}', 'Correction ordinal')
                correction_numbers[scope] = number
            check(key not in ids, 'Duplicate record')
            ids.add(key)
            if observation:
                resource = row['resource']
                ident(resource, HEX if pseudo else r'resource:' + NUM)
                check(row['action'] in ACTIONS, 'Unsupported observation')
                observed = time(row['observed_at'])
                check(observed <= scopes[scope][1], 'Observation after cutoff')
                check(row['source_at'] is None or time(row['source_at']) <= observed, 'Source time after observation')
                chain = (scope, resource)
                previous = heads.get(chain)
                check(row['previous'] == previous, 'Broken observation chain')
                if previous is None and not pseudo:
                    check(resource == 'resource:' + key.split(':')[1], 'Local root mismatch')
                if previous is not None:
                    check(observations[previous][1] <= observed, 'Observation order regressed')
                observations[key] = (scope, observed)
                heads[chain] = key
            else:
                time(row['recorded_at'])
                check(type(row['target']) is str and row['target'] in observations and observations[row['target']][0] == scope, 'Unknown/cross-scope correction target')
        return Snapshot(body, manifest, trusted_digest, source_instance)
    except (TypeError, KeyError, UnicodeError, OverflowError, RecursionError, AttributeError) as e:
        raise ValueError('Malformed Chronicle snapshot') from e
