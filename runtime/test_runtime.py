"""Additional integrated synthetic tests against the extracted runtime."""
import copy, json, os, pathlib, shutil, socket, stat, subprocess, sys, tempfile, unittest, zipfile, hashlib
from lxml import etree as ET
from contract import strict_load,read_bundle,validate,canonical
from standalone_cli import generate
from integration import study37,study37_export
ROOT=pathlib.Path(__file__).resolve().parent
FIX=ROOT/'fixtures'
class Runtime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.initial=strict_load((FIX/'initial.json').read_bytes());cls.advance=strict_load((FIX/'advance.json').read_bytes())
        cls.first=generate(cls.initial);cls.second=generate(cls.advance,read_bundle(cls.first)[1]);cls.svg,cls.state,cls.report=read_bundle(cls.second)
        c,o,e,p,m=validate(cls.advance);cls.counts=c;cls.ids=tuple(o);cls.raw=study37.render_study37(c,o,cls.state,mixed_projects=m)['svg_bytes']
    def test_real_mixed_signal(self):
        off=copy.deepcopy(self.advance);off['nuclei'][0]['mixed']=False
        svg,s,r=read_bundle(generate(off,read_bundle(self.first)[1]))
        self.assertEqual(s,self.state);self.assertEqual(r['mixed_flower_projects'],0);self.assertEqual(self.report['mixed_flower_projects'],1)
        self.assertFalse(ET.fromstring(svg).xpath('.//*[local-name()="filter"]'));self.assertTrue(ET.fromstring(self.svg).xpath('.//*[local-name()="filter"]'));self.assertNotEqual(svg,self.svg)
    def test_young_mixed_does_not_draw(self):
        young=copy.deepcopy(self.initial);young['nuclei'][2]['mixed']=True
        svg,s,r=read_bundle(generate(young));self.assertEqual(svg,read_bundle(self.first)[0]);self.assertEqual(r['mixed_flower_projects'],0)
    def test_svg_attacks(self):
        for kind in ('script','event','external','stale_counter','doctype'):
            root=ET.fromstring(self.raw)
            if kind=='script':ET.SubElement(root,'{http://www.w3.org/2000/svg}script').text='test'
            if kind=='event':root.xpath('.//*[local-name()="path"]')[0].set('onload','test')
            if kind=='external':root.xpath('.//*[local-name()="path"]')[0].set('fill','url(https://example.invalid/x)')
            if kind=='stale_counter':root.xpath('.//*[local-name()="text"]')[1].text='999'
            b=ET.tostring(root)
            if kind=='doctype':b=b'<!DOCTYPE svg [<!ENTITY x "x">]>'+b
            with self.subTest(kind=kind),self.assertRaises(ValueError):study37_export.export_public_svg(b,self.counts,private_ids=self.ids)
    def test_font_tamper(self):
        v=study37_export._legacy_vectorizer()
        with tempfile.TemporaryDirectory() as d:
            dest=pathlib.Path(d)/'fonts';shutil.copytree(v.FONT_DIR,dest);v.FONT_DIR=dest
            file=dest/'m-plus-rounded-1c-latin-400-normal.woff2';data=file.read_bytes();file.write_bytes(data[:-1]+bytes([data[-1]^1]))
            with self.assertRaisesRegex(ValueError,'checksum mismatch'):v.load_fonts()
    def test_corrupt_checkpoint_recovery(self):
        cli=ROOT/'standalone_cli.py'
        with tempfile.TemporaryDirectory() as d:
            d=pathlib.Path(d);bad=d/'bad.zip';bad.write_bytes(b'broken checkpoint');saved=d/'approved.zip';saved.write_bytes(self.first);new=d/'recovered.zip'
            def run(*args):return subprocess.run([sys.executable,'-B',str(cli),*map(str,args)],capture_output=True)
            self.assertNotEqual(run('render',FIX/'advance.json',bad).returncode,0);self.assertEqual(bad.read_bytes(),b'broken checkpoint')
            self.assertNotEqual(run('restore',saved,bad).returncode,0);self.assertEqual(bad.read_bytes(),b'broken checkpoint')
            self.assertEqual(run('restore',saved,new).returncode,0);self.assertEqual(new.read_bytes(),self.first)
            self.assertEqual(run('render',FIX/'advance.json',new).returncode,0);self.assertEqual(new.read_bytes(),self.second)
    def test_raster_and_xml(self):
        import cairosvg,io
        from PIL import Image
        evidence=pathlib.Path(os.environ['EVIDENCE'])
        for name in ('initial','advance'):
            a=(evidence/f'{name}-reference.svg').read_bytes();b=(evidence/f'{name}-standalone.svg').read_bytes()
            self.assertEqual(ET.tostring(ET.fromstring(a),method='c14n'),ET.tostring(ET.fromstring(b),method='c14n'))
            x=cairosvg.svg2png(bytestring=a,output_width=1200,output_height=530);y=cairosvg.svg2png(bytestring=b,output_width=1200,output_height=530)
            self.assertEqual(Image.open(io.BytesIO(x)).convert('RGBA').tobytes(),Image.open(io.BytesIO(y)).convert('RGBA').tobytes());(evidence/f'{name}-standalone.png').write_bytes(y)
if __name__=='__main__':unittest.main(verbosity=2)
