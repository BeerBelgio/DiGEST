"""F4 consolidation/launcher tests. No Mac or browser certification here."""
import hashlib,importlib.util,os,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import acceptance
import digest_session as d
import f2_server
from test_f2 import req,args,pair,run_server,stop_server
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('f4launch',ROOT/'launch.py');l=importlib.util.module_from_spec(spec);spec.loader.exec_module(l)

class F4(unittest.TestCase):
    def test_exact_core(self):
        m=l.manifest((l.CORE/'SHA256SUMS.txt').read_bytes());m['SHA256SUMS.txt']=l.BASE_MANIFEST
        self.assertEqual(len(m),158);self.assertEqual(l.inventory(l.CORE),m);self.assertEqual(l.tree_id(l.CORE,m),l.BASE_TREE)
    def test_verify_from_fresh_process(self):
        r=subprocess.run([sys.executable,'-I','-B',str(ROOT/'launch.py'),'--verify'],cwd='/',capture_output=True,text=True,timeout=30)
        self.assertEqual(r.returncode,0,r.stderr);self.assertIn('CORE PASS '+l.BASE_TREE,r.stdout)
    def test_workspace_guard(self):
        for p in (ROOT,ROOT/'core',ROOT.parent,Path('relative')):
            with self.assertRaises(ValueError):l.workspace(p)
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(l.workspace(Path(td)),Path(td).resolve())
    def test_font_fail_closed(self):
        import shutil
        with tempfile.TemporaryDirectory() as td:
            stage=Path(td)/'core';source=Path(td)/'empty';source.mkdir();shutil.copytree(l.CORE,stage)
            before=l.inventory(stage)
            with self.assertRaises(ValueError):l.copy_fonts(stage,source)
            self.assertEqual(l.inventory(stage),before)
    def test_harness_two_processes_preserves_f2_archive(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);w=root/'existing';w.mkdir();server,thread=run_server(w)
            try:
                n,x=req(server,'create',{'name':'existing-bars',**pair()});self.assertEqual(n,200)
                n,p=req(server,'preview',args(x)|pair()|{'interpret_correction':False});self.assertEqual(n,200);x['status']=p['status']
                n,z=req(server,'confirm',args(x)|{k:p['preview'][k] for k in ('preview_id','receipt_sha256')});self.assertEqual(n,200)
            finally:stop_server(server,thread)
            before=acceptance.audit(w);env=os.pathsep.join(str(Path(x)) for x in sys.path if x and Path(x).is_absolute())
            with patch.dict(os.environ,{'PYTHONPATH':env}):
                result=acceptance.gate(w,root,lambda workspace,fonts:[sys.executable,'-B',str(ROOT/'qa/f4_harness_double.py'),str(workspace)])
            self.assertEqual(result['scope'],'OFFLINE_TRANSPORT_DOUBLE');self.assertEqual(result['existing_confirmed_archives'],1);self.assertEqual(acceptance.audit(w),before)
