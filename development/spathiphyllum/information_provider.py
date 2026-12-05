"""Shared pinned DataBrag information admission. No local private binding."""
from pathlib import Path
import hashlib
import json
import fc08_github_writer as provider
import operational_snapshot as operational
import fc08_admission as admission

DATABRAG_COMMIT = '507a708ea9794ae1be118500c9c772ddd9e7f789'
BLOBS = {
    'fc08_github_writer.py': '74e0eb72261484dfdf72d4cf63f0068ebe2d9c2f',
    'operational_snapshot.py': '38907d975ab7182227e94a8ecaecc27a74f21d75',
    'fc08_admission.py': 'bfaee4b62755c2d6f9935565389ecfd587231cc9',
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canon(doc):
    return (json.dumps(doc, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def require(ok, label):
    if not ok:
        raise ValueError(label)


def git_blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def _bind_provider():
    root = Path(provider.__file__).resolve().parent
    for module, name in ((provider, 'fc08_github_writer.py'),
                         (operational, 'operational_snapshot.py'),
                         (admission, 'fc08_admission.py')):
        p = Path(module.__file__).resolve()
        require(p == root / name and git_blob(p.read_bytes()) == BLOBS[name],
                'Provider source binding: ' + name)
    require(provider._informational.__module__ == provider.__name__, 'Provider entrypoint')
    require(provider._validate is operational._validate and provider.parse is operational.parse
            and provider._semantic is operational._semantic, 'Provider shared primitives')


def validate_informational(raw, pin):
    _bind_provider()
    return provider._informational(raw, pin)
