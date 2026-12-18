"""Verify the original font files for disposable review runners only."""
import hashlib, json, pathlib, urllib.request
root = pathlib.Path('runtime/resources/assets/fonts/m-plus-rounded-1c')
m = json.loads((root / 'manifest.json').read_bytes())
assert m['source_repository'] == 'BeerBelgio/beerbelgio.github.io'
assert m['source_commit'] == 'a2a6a2d7c5c3f94375ee62a907effc1a64e171bd'
assert m['source_path'] == 'assets/fonts/m-plus-rounded-1c'
base = 'https://raw.githubusercontent.com/BeerBelgio/beerbelgio.github.io/a2a6a2d7c5c3f94375ee62a907effc1a64e171bd/assets/fonts/m-plus-rounded-1c/'
names = {'m-plus-rounded-1c-latin-'+str(w)+'-normal.woff2' for w in (100,300,400,500,700,800,900)}
assert set(m['files']) == names | {'OFL.txt'}
for name, info in m['files'].items():
    p = root / name
    if p.exists():
        data = p.read_bytes()
    else:
        assert name in names
        with urllib.request.urlopen(base+name, timeout=30) as r:
            data = r.read(info['bytes']+1)
    assert len(data) == info['bytes']
    assert hashlib.sha256(data).hexdigest() == info['sha256']
    assert hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest() == info['git_blob']
    if not p.exists():
        p.write_bytes(data)
print('7/7 font binaries and OFL verified')
