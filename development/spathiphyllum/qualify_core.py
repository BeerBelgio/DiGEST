"""Optional FC compatibility check against a verified 0.14.0 core checkout.

Copy only the public manifest inventory and its exact local font resources to
an isolated temporary directory. Replace the internal storage mechanism in
that copy only. Never run against a work directory or modify the checkout.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
CORE = HERE.parents[1] / 'application/core'
FONT_DIR = Path('runtime/resources/assets/fonts/m-plus-rounded-1c')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(ok, message):
    if not ok:
        raise ValueError(message)


def read(root, rel):
    p = root / rel
    need(not rel.is_absolute() and '..' not in rel.parts and p.is_file()
         and p.resolve(strict=True) == p, 'Unapproved source path: ' + str(rel))
    return p.read_bytes()


def qualify(core):
    core = core.resolve(strict=True)
    manifest = read(core, Path('SHA256SUMS.txt'))
    need(sha(manifest) == 'b7c160745cfc34cf8b8fe71e548f14dc21f477e58fdab29250453f40b699c836', 'Core manifest revision differs')
    entries = {}
    for line in manifest.decode().splitlines():
        digest, name = line.split('  ', 1)
        rel = Path(name)
        need(re.fullmatch('[a-f0-9]{64}', digest) and rel not in entries, 'Manifest shape')
        raw = read(core, rel)
        need(sha(raw) == digest, 'Core drift: ' + name)
        entries[rel] = raw
    entries[Path('SHA256SUMS.txt')] = manifest
    fonts = json.loads(entries[FONT_DIR / 'manifest.json'])['files']
    for name, info in fonts.items():
        need(Path(name).name == name, 'Font name')
        rel = FONT_DIR / name
        raw = read(core, rel)
        need(len(raw) == info['bytes'] and sha(raw) == info['sha256'], 'Font drift: ' + name)
        entries[rel] = raw
    need(len(entries) == 165, 'Core inventory')
    with tempfile.TemporaryDirectory(prefix='digest-fc-core-') as tmp:
        root = Path(tmp).resolve()
        for rel, raw in entries.items():
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        (root / '_fc_posix.py').write_bytes((HERE / '_posix.py').read_bytes())
        store = root / 'digest_store.py'
        source = store.read_text()
        start = source.index('    def _replace(self,raw):')
        end = source.index('    def save(', start)
        store.write_text(source[:start] + '''    def _replace(self,raw):
        import _fc_posix as shared
        try:
            shared.replace_checked(self.directory,self.path,raw,
                                   previous=self._read(),read=self._read,
                                   validate=parse,prefix='.digest-save-',
                                   sync=self._sync_directory)
        except shared.UncertainCommit as e:
            raise UncertainCommit(str(e)) from e

''' + source[end:])
        (root / '_home').mkdir()
        (root / '_tmp').mkdir()
        env = dict(os.environ, HOME=str(root / '_home'), TMPDIR=str(root / '_tmp'),
                   PYTHONPATH=os.pathsep.join((str(root), str(root / 'tests'))),
                   PYTHONDONTWRITEBYTECODE='1')
        print('FC bridge: 165 verified input files; scratch-only replacement', flush=True)
        result = subprocess.run([sys.executable, '-B', '-m', 'unittest', '-v',
                                 'test_digest_store', 'test_digest_durable',
                                 'test_digest_confirmation_contract'], cwd=root, env=env,
                                timeout=180, check=False)
        for rel, raw in entries.items():
            need(read(core, rel) == raw, 'Source changed: ' + str(rel))
        print('FC bridge: source inventory unchanged', flush=True)
        return result.returncode


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--core', type=Path, default=CORE,
                        help='Verified public 0.14.0 core, with local fonts restored')
    raise SystemExit(qualify(parser.parse_args().core))
