from pathlib import Path
import re,base64,hashlib,sys
root=Path(__file__).resolve().parent
src=Path(sys.argv[1]).read_text()
live=re.search(r'src="(data:image/svg\+xml;base64,[A-Za-z0-9+/=]+)"',src).group(1)
assert hashlib.sha256(base64.b64decode(live.split(',')[1])).hexdigest()=='3d1336df0ba8cecbd3dfc72b79525bd30e8caaf521dffaa23abbb3d58912d666'
s=(root/'template.html').read_text()
for marker,name in [('__CSS__','style.css'),('__ENGINE__','engine.js'),('__UI__','ui.js')]:s=s.replace(marker,(root/name).read_text())
s=s.replace('__LIVE__',live)
(root/'PLAYGROUND.html').write_text(s)
