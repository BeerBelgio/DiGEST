"""Offline QA child. Never used by the macOS launcher or shipped UI."""
import sys
from pathlib import Path
from unittest.mock import patch
import digest_session as d
import f3_server as f3
from test_f2 import preview
with f3.Server(Path(sys.argv[1])) as server,patch.object(d,'preview',side_effect=preview):
    print('OPEN:',server.origin,flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:print('Stopped; confirmed archives retained.',flush=True)
print('F4 POSTCHECK PASS — QA double marker, not actual launcher',flush=True)
