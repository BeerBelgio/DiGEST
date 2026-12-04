"""Use only provider's exact fictional test harness for additional review snapshots."""
from pathlib import Path
from test_operational_snapshot import MultiMock, config, run, T2, T3
from snapshot_provider import sha
from operational_snapshot import decode


def generate(n=None, *, cutoffs=None, zero=False):
    mock = MultiMock()
    clocks = cutoffs or {"101":T2,"102":T3}
    reg, auth = config(mock,clocks)
    if n is not None:
        # Fictional catalog input to DataBrag, not consumer-side counter edits.
        auth["projects"] = [{"id":f"demo-garden-{i:02}","state":("ACTIVE","HOLD","COMPLETED")[i%3],
                             "collaboration":(None,False,True)[i%3]} for i in range(n)]
    if zero:
        auth["activities"] = []
    raw = run(mock,reg,auth,clocks)
    decode(raw,sha(raw))
    return raw
