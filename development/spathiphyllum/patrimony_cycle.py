"""Admit the optional trio only from the same validated storage commit as MC01."""
from memory import instant, require
from recovery_operational import oid
from patrimony import checkpoint
from patrimony.projection import LABELS, GAUGES


def binding(env):
    value = env.get('PATRIMONY_GARDEN_BINDING', '')
    if not value:
        return 'off'
    db, dg = env['RECOVERY_DB_HEAD'], env['RECOVERY_DG_HEAD']
    oid(db)
    oid(dg)
    mode = value.split(':')[0]
    require(mode in ('active', 'legacy') and value == ':'.join((mode, db, dg)),
            'Patrimony requires both exact revisions')
    return mode


def admitted(files, mode):
    from mc01_prod_milestone import compatibility
    require(mode in ('off', 'legacy', 'active'), 'unknown Garden mode')
    if mode != 'active':
        return None
    _, state = compatibility(files)
    if state is None or checkpoint.KEY not in state:
        return None
    return checkpoint.validate(state[checkpoint.KEY])


def transition(previous, current, mode):
    if previous is not None:
        checkpoint.validate(previous)
        if current is None:
            require(mode == 'legacy', 'explicit rollback required')
        elif current != previous:
            require(instant(current['observed_at']) > instant(previous['observed_at'])
                    and current['observation']['evidence_sha256'] != previous['observation']['evidence_sha256'],
                    'stale or conflicting census')
    return previous != current


def display(doc, record):
    from .snapshot_garden import panel
    legacy = panel(doc)
    gauges = checkpoint.validate(record)['observation']['metrics']
    values = {k: str(gauges[k]) if k in GAUGES else legacy[k] for k in LABELS}
    values['LOC'] = compact_loc(gauges['LOC'])
    return values


PREVIOUS_PANEL_FORMAT = 'loc-k/1'
READABILITY_PANEL_FORMAT = 'loc-k/2'
PANEL_FORMAT = 'loc-k/3'


def needs_layout_upgrade(pointer):
    # Read all previously accepted panel formats; upgrade once at the same census.
    version = pointer.get('panel_format', PREVIOUS_PANEL_FORMAT)
    require(version in (PREVIOUS_PANEL_FORMAT, READABILITY_PANEL_FORMAT, PANEL_FORMAT), 'unknown panel format')
    return version != PANEL_FORMAT


def compact_loc(value):
    # Keep one decimal, truncated, with no floating point conversion.
    return str(value) if value < 1000 else f'{value // 1000}.{value // 100 % 10}K'
