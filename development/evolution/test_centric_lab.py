import copy,os,unittest
from pathlib import Path
import centric_lab as L
class Continuity(unittest.TestCase):
    def test_real_render_and_transitions(self):
        d=L.reference(Path(os.environ["EVOLUTION_REFERENCE"]).read_bytes())
        d["projects"]=d["projects"][:2];d["metrics"]["PROJECTS"]["value"]=2
        a=L.render(d,"A"); b=L.render(d,"B")
        self.assertEqual(a["svg_sha256"],b["svg_sha256"])
        state=b["state"]
        self.assertEqual(L.render(d,"B",state)["status"],"NOOP")
        x=copy.deepcopy(d);x["projects"].append({"id":"aaa-new-lab","state":"ACTIVE","collaboration":None});x["metrics"]["PROJECTS"]["value"]=3
        nxt=L.render(x,"B",state)
        self.assertEqual(nxt["status"],"READY")
        for k in state["order"]:
            self.assertEqual(state["positions"][k],nxt["state"]["positions"][k])
            self.assertEqual(state["seeds"][k],nxt["state"]["seeds"][k])
        self.assertEqual(nxt["state"]["order"][-1],"aaa-new-lab")
        state=nxt["state"]
        missing=copy.deepcopy(x);missing["metrics"]["COMMITS"]["value"]=None
        self.assertEqual(L.render(missing,"B",state)["status"],"HOLD")
        removed=copy.deepcopy(x);removed["projects"].pop();removed["metrics"]["PROJECTS"]["value"]=2
        self.assertIn("absence",L.render(removed,"B",state)["reason"])
        self.assertIn("artistic policy",L.render(removed,"B",state,verified_removals=["aaa-new-lab"])["reason"])
        corrected=copy.deepcopy(x);corrected["metrics"]["COMMITS"]["value"]-=1
        self.assertEqual(L.render(corrected,"B",state)["status"],"HOLD")
        c=L.render(corrected,"B",state,correction=True)
        self.assertEqual(c["state"]["positions"],state["positions"])
        changed=copy.deepcopy(x);changed["projects"][0]["state"]="HOLD"
        self.assertEqual(L.render(changed,"B",state)["state"]["positions"],state["positions"])
        self.assertEqual(state["revision"],2)
