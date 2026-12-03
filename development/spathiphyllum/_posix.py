"""Private persistence mechanics for cooperating POSIX callers.

Not an authority boundary. The caller must own the lock and validate the
transition before invoking replacement. No journal schema or pathname policy.
"""
import os
from pathlib import Path
import tempfile


class UncertainCommit(OSError):
    """A visible replacement may not have been durably acknowledged."""


def sync_directory(root):
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def replace_checked(root, target, raw, *, previous, read, validate,
                    fault=None, index=0, prefix='.digest-stage-', sync=None):
    """Replace once, with exact staged bytes, CAS and postcheck under caller lock.

    Return only on acknowledged success. No retry, restore or implicit recovery.
    `read` and `validate` belong to the schema-specific adapter. The optional
    fault hook exists solely for synthetic qualification. A schema adapter may
    supply its own directory-sync routine to retain its durability contract.
    """
    root, target = Path(root), Path(target)
    if target.parent != root or type(raw) is not bytes:
        raise ValueError('REPLACE_TARGET')
    name = None
    replaced = False
    try:
        stage, name = tempfile.mkstemp(prefix=prefix, dir=root)
        with os.fdopen(stage, 'wb') as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        if fault:
            fault('before', index)
        staged = Path(name).read_bytes()
        if staged != raw:
            raise ValueError('STAGED_BYTES')
        validate(staged)
        if read() != previous:
            raise ValueError('CAS')
        os.replace(name, target)
        replaced = True
        if fault:
            fault('after', index)
        if sync is None:
            sync_directory(root)
        else:
            sync()
        if read() != raw:
            raise ValueError('POSTCHECK')
    except Exception as exc:
        if replaced:
            raise UncertainCommit('STOP; inspect and explicitly reconcile') from exc
        raise
    finally:
        if name is not None:
            try:
                Path(name).unlink(missing_ok=True)
            except OSError as exc:
                if replaced:
                    raise UncertainCommit('STOP; stage cleanup uncertain') from exc
                raise
