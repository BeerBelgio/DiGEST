"""Integrated worker regressions. Real renderer, no production mutation."""
import os,unittest
from pathlib import Path
import centric_lab as L
class Integrated(unittest.TestCase):
    def test_selected(self):
        n=int(os.environ["EVOLUTION_N"])
        d=L.reference(Path(os.environ["EVOLUTION_REFERENCE"]).read_bytes())
        d["projects"] += [{"id":f"zz-evolution-lab-{i:03d}","state":"ACTIVE","collaboration":None}
                          for i in range(1,n-len(d["projects"])+1)]
        d["metrics"]["PROJECTS"]["value"]=n
        a=L.render(d,optimized=False)
        b=L.render(d)
        self.assertEqual(a,b)
        expected={12:"e0fd038aa1522b3fbc356a59af604bb9e5f62611b55aabb86ba48ca4df3efa5e",20:"87c29252a421d328c030fd18215713931bf65073385be6b1e69e497e4c042d79",30:"4225dd5ad1118da500ddb89dbe529c4a407609e4c160d9fcfb9a5ee82752f3c0"}
        self.assertEqual(b["svg_sha256"],expected[n])
        from development.spathiphyllum import snapshot_garden as G
        self.assertEqual(G.MAX_NUCLEI,12)
        print("INTEGRATED_RENDERER_PASS",n,b["svg_sha256"],b["bytes"],flush=True)
