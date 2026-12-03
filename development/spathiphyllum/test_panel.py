"""Opt-in graphics qualification using verified local public-core resources."""
import ast
import io
import os
from pathlib import Path
import unittest

from . import panel as T, preserved as P

CORE = Path(os.environ.get('DIGEST_FC_CORE', str(Path(__file__).resolve().parents[2] / 'application/core')))


class PanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vector, cls.approved, cls.fonts = T._load(CORE)
        cls.ET = T._xml()

    def setUp(self):
        # Arbitrary synthetic counters; no real counter values or botanical state.
        self.old = dict.fromkeys(T.ORDER, 11)
        self.old['PROJECTS'] = 9
        self.new = dict(self.old, RELEASES=2, COMMITS=1234, MERGES=39, BUILDS=204)
        self.raw = self.fixture()

    def fixture(self):
        E = self.ET
        root = E.Element(T.TAG('svg'), nsmap={None: T.NS}, width='1200', height='530', viewBox='0 0 1200 530')
        defs = E.SubElement(root, T.TAG('defs'))
        clip = E.SubElement(defs, T.TAG('clipPath'), id='frame')
        E.SubElement(clip, T.TAG('rect'), x='0', y='0', width='1200', height='530', rx='24')
        frame = E.SubElement(root, T.TAG('g'), attrib={'clip-path': 'url(#frame)'})
        E.SubElement(frame, T.TAG('rect'), x='0', y='0', width='1200', height='530', fill='#F5F2EB')
        # Deliberately artificial independent geometry; no original plant.
        for i in range(9):
            x = 400+i*70
            E.SubElement(frame, T.TAG('path'), d=f'M{x} 350 Q{x+40} 110 {x+50} 300 Z', fill='#52834D')
        parent = E.SubElement(frame, T.TAG('g'), fill='#1C1713')
        for i, label in enumerate(T.ORDER):
            parent.append(T._group(self.vector, self.fonts, i*2, label))
            parent.append(T._group(self.vector, self.fonts, i*2+1, self.old[label]))
        return self.serialize(root)

    def serialize(self, root):
        return self.ET.tostring(root, encoding='utf-8', xml_declaration=True)+b'\n'

    def change(self, raw=None, **kw):
        raw = self.raw if raw is None else raw
        args = dict(expected=P.sha(raw), history=self.old, candidates=self.new, core=CORE)
        args.update(kw)
        return T.transform(raw, **args)

    def test_exact_template(self):
        raw = (CORE / 'runtime/engine/composition.py').read_bytes()
        self.assertEqual(P.sha(raw), 'e23bbfa3d1c8eb92e4e3f07bba854d28c3c53557470ccdb701b14dcc2ed3dcaa')
        nodes = [n for n in ast.parse(raw).body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id=='TEXT_ITEMS' for t in n.targets)]
        template = ast.literal_eval(nodes[0].value)[2:-2]
        for i, (attrs, text) in enumerate(template):
            self.assertEqual(dict(T._spec(i, text)[0].attrib), attrs)
            if i%2==0:
                self.assertEqual(text, T.ORDER[i//2])

    def test_transform_and_raster(self):
        import cairosvg
        from PIL import Image, ImageChops, ImageDraw
        result = self.change()
        self.assertEqual(result.source_sha256, P.sha(self.raw))
        self.assertEqual(result.artifact_sha256, P.sha(result.svg))
        self.assertEqual(set(result.changed), T.CHANGED)
        self.assertFalse(result.publication_authorized)
        self.assertNotEqual(result.svg, self.raw)
        # Independently compare the untouched geometry and labels by position.
        before, after = [T._parse(r, self.approved) for r in (self.raw, result.svg)]
        for doc in (before, after):
            parent = doc[-1][-1]
            for i in sorted([2*T.ORDER.index(k)+1 for k in T.CHANGED], reverse=True):
                del parent[i]
        self.assertEqual(T._canon(before), T._canon(after))
        # Independently compare non-panel raster at 1x and 2x, not just DOM.
        for scale in (1, 2):
            a,b = [Image.open(io.BytesIO(cairosvg.svg2png(bytestring=r, scale=scale))).convert('RGBA') for r in (self.raw,result.svg)]
            # Compare all four channels; PIL RGBA getbbox defaults to alpha.
            diff = ImageChops.difference(a,b)
            rgbdiff = ImageChops.lighter(diff.convert('RGB'), diff.getchannel('A').convert('RGB'))
            diff = rgbdiff
            self.assertIsNotNone(diff.getbbox())
            mask = Image.new('1', a.size, 1)
            draw = ImageDraw.Draw(mask)
            for region in result.regions:
                import math
                x0,y0,x1,y1=region
                draw.rectangle((math.floor(x0*scale)-2,math.floor(y0*scale)-2,math.ceil(x1*scale)+2,math.ceil(y1*scale)+2),fill=0)
            self.assertIsNone(Image.composite(diff, Image.new('RGB',a.size), mask).getbbox())

    def test_original_outline_oracle(self):
        root=self.ET.Element(T.TAG('svg'), nsmap={None:T.NS})
        for i,label in enumerate(k for k in T.ORDER for _ in range(2)):
            node,text,_=T._spec(i,label if i%2==0 else self.old[label])
            self.ET.SubElement(root,T.TAG('text'),attrib=node.attrib).text=text
        self.approved._outlined(root, None)
        for i,g in enumerate(root):
            g.attrib.pop('data-font',None)
            self.assertEqual(T._canon(g), T._canon(T._group(self.vector,self.fonts,i,T.ORDER[i//2] if i%2==0 else self.old[T.ORDER[i//2]])))

    def test_determinism(self):
        self.assertEqual(self.change(), self.change())

    def test_binding_and_scope(self):
        with self.assertRaisesRegex(ValueError,'SOURCE_BINDING'):
            self.change(expected='0'*64)
        for new in (dict(self.new, PROJECTS=10),dict(self.new, ACTIVITIES=5),dict(self.new, RELEASES=self.old['RELEASES']),dict(self.new, BUILDS=True)):
            with self.assertRaises(ValueError):
                self.change(candidates=new)

    def test_overflow(self):
        with self.assertRaisesRegex(ValueError,'PANEL_OVERFLOW'):
            self.change(candidates=dict(self.new, COMMITS=2**63-1))

    def test_duplicate_or_missing(self):
        from copy import deepcopy
        root = T._parse(self.raw,self.approved)
        panel = root[-1][-1]
        panel.append(deepcopy(panel[0]))
        with self.assertRaisesRegex(ValueError,'PANEL_AMBIGUOUS_OR_MISSING'):
            self.change(self.serialize(root))
        panel.remove(panel[-1]);panel.remove(panel[0])
        with self.assertRaisesRegex(ValueError,'PANEL_AMBIGUOUS_OR_MISSING'):
            self.change(self.serialize(root))

    def test_reorder_and_transform(self):
        root = T._parse(self.raw,self.approved)
        panel=root[-1][-1]
        panel.append(panel[0])
        with self.assertRaisesRegex(ValueError,'PANEL_ORDER'):
            self.change(self.serialize(root))
        root=T._parse(self.raw,self.approved);root[-1].set('transform','translate(5 0)')
        with self.assertRaisesRegex(ValueError,'PANEL_ANCESTOR'):
            self.change(self.serialize(root))

    def test_passive_subset(self):
        for tag in ('script','foreignObject','filter','feGaussianBlur','image','use','text'):
            root=T._parse(self.raw,self.approved)
            self.ET.SubElement(root,T.TAG(tag))
            with self.assertRaisesRegex(ValueError,'SVG_ELEMENT'):
                self.change(self.serialize(root))
        for attr,value in [('onload','x'),('fill','url(https://example.invalid/x)'),('style','fill:red'),('clip-path','url(#missing)')]:
            root=T._parse(self.raw,self.approved);root[-1].set(attr,value)
            with self.assertRaises(ValueError):
                self.change(self.serialize(root))
        for markup in (b'<?x y?>', b'<!DOCTYPE svg>',b'<!--x-->'):
            raw=self.raw.split(b'?>',1)[1].lstrip()
            with self.assertRaisesRegex(ValueError,'SVG_MARKUP'):
                self.change(markup+raw)

    def test_encoding_and_recursive_clip(self):
        with self.assertRaisesRegex(ValueError,'SVG_ENCODING'):
            self.change(self.raw.decode().encode('utf-16'))
        root=T._parse(self.raw,self.approved)
        root[0][0][0].set('clip-path','url(#frame)')
        with self.assertRaisesRegex(ValueError,'SVG_REF'):
            self.change(self.serialize(root))

    def test_bad_font_manifest(self):
        import tempfile
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for rel in T.PINS:
                target=root/rel;target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(CORE/rel,target)
            (root/T.MANIFEST).write_text('{}')
            with self.assertRaisesRegex(ValueError,'SOURCE_PIN'):
                self.change(core=root)
