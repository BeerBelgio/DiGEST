"""Public aggregate table. Only the bytes between two unique lines are managed."""
from memory import require
from patrimony.projection import LABELS, GAUGES, count
from patrimony.checkpoint import validate

REPORT = 'ABOUT-GARDEN.md'
BEGIN = b'<!-- garden:begin -->'
END = b'<!-- garden:end -->'
LIMIT = 128 * 1024


def split_report(raw):
    require(type(raw) is bytes and 0 < len(raw) <= LIMIT and b'\0' not in raw,
            'invalid Garden report')
    raw.decode('utf-8')
    require(raw.count(BEGIN) == raw.count(END) == 1, 'Garden report markers')
    left, _, rest = raw.partition(BEGIN)
    body, _, right = rest.partition(END)
    require((not left or left.endswith(b'\n')) and END in rest and
            body.startswith(b'\n') and body.endswith(b'\n') and
            (not right or right.startswith(b'\n')), 'Garden report boundaries')
    return left + BEGIN, body, END + right


def update_report(raw, doc, record):
    left, _, right = split_report(raw)
    observation = validate(record)['observation']
    detail = observation['detail']
    totals = {'SOURCE FILES': detail['source']['files'], 'LOC': detail['source']['loc_total'],
              'DOCS': detail['documentation']['files']}
    rows = ['| Metric | Garden count | Before deduplication |', '| --- | ---: | ---: |']
    for key in LABELS:
        value = observation['metrics'][key] if key in GAUGES else doc['metrics'][key]['value']
        require(count(value), 'missing exact Garden count')
        if key not in totals:
            continue
        name = 'Lines of code' if key == 'LOC' else key.capitalize()
        total = format(totals[key], ',') if key in totals else '—'
        rows.append(f'| {name} | {value:,} | {total} |')
    result = left + ('\n' + '\n'.join(rows) + '\n').encode() + right
    require(len(result) <= LIMIT, 'Garden report too large')
    return result
