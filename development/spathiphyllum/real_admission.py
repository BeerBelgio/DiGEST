"""One exact DES-authorized informational snapshot; local review only.

This is NOT a second validator, a production reader, or an authority issuer.
The offline launcher first verifies the exact source trees and isolates imports.
No acquisition, transport, writer, or credential entrypoint is invoked.
"""
from dataclasses import dataclass
import json
from memory import instant
from .information_provider import (provider, operational, admission, DATABRAG_COMMIT,
                                   BLOBS, sha, canon, require, git_blob, _bind_provider,
                                   validate_informational)

# Owner-controlled, untracked, fixed-name local binding. No default, environment
# override, or inference from the payload. The trusted launcher must verify its
# exact bytes independently before import, as for the original private kit.
from ._fc08_local_binding import SNAPSHOT_PIN, DECISION_PIN, SNAPSHOT_BYTES, SNAPSHOT_CUTOFF

DIGEST_COMMIT = '851e72032929f813c30219a4ed476684236e4fd4'
PROFILE = 'REAL_INFORMATIONAL_REVIEW_NON_LIVE'


def validate_exact(raw, decision_raw):
    require(type(decision_raw) is bytes and sha(decision_raw) == DECISION_PIN,
            'DES decision transcript pin')
    require(type(raw) is bytes and len(raw) == SNAPSHOT_BYTES and sha(raw) == SNAPSHOT_PIN,
            'Exact authorized snapshot required')
    # The original DataBrag validator performs canonicalization, schema,
    # semantic mode/quality/identity checks and the exact four-source scope.
    doc = validate_informational(raw, SNAPSHOT_PIN)
    # A decision binding, not a reconstruction or a schema validator.
    require(doc['cutoff'] == SNAPSHOT_CUTOFF, 'DES decision cutoff')
    return doc


def _validated_receipt(doc, raw):
    return {'status': 'VALIDATED_EXACT_OFFLINE', 'scope': PROFILE,
            'snapshot_sha256': sha(raw), 'snapshot_bytes': len(raw),
            'decision_transcript_sha256': DECISION_PIN,
            'provider_validator_commit': DATABRAG_COMMIT,
            'provider_validator_blobs': BLOBS,
            'validator': 'fc08_github_writer._informational',
            'semantic_sha256': operational._semantic(doc),
            'digest_base_commit': DIGEST_COMMIT,
            'snapshot_output_commit': None,
            'snapshot_origin': 'DES-authorized reconstructed-exact local copy',
            'snapshot_schema': doc['schema'], 'policy': doc['policy'],
            'synthetic': doc['synthetic'], 'cutoff': doc['cutoff'],
            'metrics': doc['metrics'], 'sources': doc['sources'],
            'projects': doc['projects'], 'credit_delta': 0,
            'publication_authorized': False}


def validation_receipt(raw, decision_raw):
    return _validated_receipt(validate_exact(raw, decision_raw), raw)


@dataclass(frozen=True)
class RealCandidate:
    snapshot: bytes
    svg: bytes
    receipt: bytes

    @property
    def pin(self):
        return sha(canon([sha(self.snapshot), sha(self.svg), sha(self.receipt)]))


def prepare_real(raw, decision_raw, *, last_good=None, previous_pin=None):
    from . import snapshot_garden as G
    doc = validate_exact(raw, decision_raw)
    if last_good is None:
        require(previous_pin is None, 'Missing real last-good')
    else:
        require(type(last_good) is RealCandidate and last_good.pin == previous_pin,
                'Real last-good binding/profile mismatch')
        old = validate_exact(last_good.snapshot, decision_raw)
        prior = json.loads(last_good.receipt)
        expected = _validated_receipt(old, last_good.snapshot)
        require(last_good.receipt == canon(prior) and
                all(prior.get(k) == v for k,v in expected.items()) and
                prior.get('svg_sha256') == sha(last_good.svg) and
                prior.get('publication_authorized') is False,
                'Real last-good integrity')
        a = {(s['source_id'],s['kind']): instant(s['cutoff']) for s in old['sources']}
        b = {(s['source_id'],s['kind']): instant(s['cutoff']) for s in doc['sources']}
        require(a.keys() == b.keys() and all(b[k] >= a[k] for k in a), 'Stale or changed source scope')
        # _semantic is never called on an unvalidated document.
        if operational._semantic(doc) == operational._semantic(old):
            return last_good
        require(False, 'New snapshot requires new DES authority; no implicit successor')
    svg, mapping, display, layout = G._render_doc(doc, centric=True,
                                                  profile=G.E._ReviewProfile.REAL_INFORMATIONAL)
    receipt = _validated_receipt(doc, raw)
    receipt.update({'schema': 'digest-fc08-real-review/1', 'artwork': 'spatophillium-snapshot-a',
                    'mode': 'A_STATELESS', 'mapping_policy': G.POLICY,
                    'shape_default': 'neutral geometry; not observed age',
                    'layout': layout, 'mapping': mapping, 'display': display,
                    'svg_sha256': sha(svg), 'artistic_acceptance': False})
    return RealCandidate(raw, svg, canon(receipt))
