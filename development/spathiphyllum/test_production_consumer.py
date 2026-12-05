"""Fictional provider inputs and isolated Git only. Never read remote output."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import test_fc08_binding as PTEST
from fc08_admission import admission
from snapshot_provider import encode
from memory import Blocked
from . import production_consumer as P
from . import snapshot_garden as G
from . import information_provider as I


def local_git(work,*args,data=None):
    env={"PATH":"/usr/bin:/bin","HOME":str(work),"LC_ALL":"C",
         "GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":os.devnull,
         "GIT_ALLOW_PROTOCOL":"file","GIT_AUTHOR_NAME":"FC08 Fictional",
         "GIT_AUTHOR_EMAIL":"fictional@example.invalid",
         "GIT_COMMITTER_NAME":"FC08 Fictional",
         "GIT_COMMITTER_EMAIL":"fictional@example.invalid"}
    return subprocess.check_output(["/usr/bin/git","-C",str(work),*args],input=data,env=env)


class Production(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        b=PTEST.BindingTest(); b.setUp()
        b.bind["projects"]=[{"id":"demo-alpha","state":"ACTIVE","collaboration":None},
                            {"id":"demo-beta","state":"HOLD","collaboration":None}]
        b.bind["values"]["PROJECTS"]=2
        raw=encode(b.bind)
        cls.raw=admission(raw,I.sha(raw),b.f,b.c)
        cls.doc=json.loads(cls.raw)
        cls.review,cls.mapping,cls.display,cls.layout=G._render_doc(
            cls.doc,profile=G.E._ReviewProfile.REAL_INFORMATIONAL)
        cls.tmp=tempfile.TemporaryDirectory(prefix="fc08-fictional-")
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root=Path(cls.tmp.name)
        cls.remote=cls.root/"remote"
        cls.remote.mkdir()
        local_git(cls.remote,"init","--bare","--template=")
        cls.digest_root=Path(__file__).resolve().parents[2]
        cls.digest_commit=local_git(cls.digest_root,"rev-parse","HEAD").decode().strip()
        cls.digest_tree=local_git(cls.digest_root,"rev-parse","HEAD^{tree}").decode().strip()
        cls.a=cls.make_commit(cls.raw)
        cls.a["review_svg_sha256"]=I.sha(cls.review)
        cls.binding=Path(__file__).with_name("_fc08_local_binding.py")
        if cls.binding.exists() or cls.binding.is_symlink():
            raise AssertionError("Private binding must be absent")
        cls.status,cls.candidate=cls.run_local(cls.a)

    @classmethod
    def make_commit(cls,raw,extra=False,mode="100644"):
        blob=local_git(cls.remote,"hash-object","-w","--stdin",data=raw).decode().strip()
        sub=local_git(cls.remote,"mktree",data=(mode+" blob "+blob+"\tcurrent.json\n").encode()).decode().strip()
        text="040000 tree "+sub+"\tsnapshots\n"
        if extra:
            text+="100644 blob "+blob+"\tunexpected.json\n"
        tree=local_git(cls.remote,"mktree",data=text.encode()).decode().strip()
        oid=local_git(cls.remote,"commit-tree",tree,data=b"Fictional snapshot\n").decode().strip()
        local_git(cls.remote,"update-ref",P.REF,oid)
        return {"operation":P.PROFILE,"repository":P.REPOSITORY,"ref":P.REF,"path":P.PATH,
                "commit":oid,"tree":tree,"snapshot_sha256":I.sha(raw),"snapshot_bytes":len(raw),
                "validator_commit":I.DATABRAG_COMMIT,"previous_pin":None,"review_svg_sha256":I.sha(cls.review),
                "digest_commit":cls.digest_commit,"digest_tree":cls.digest_tree}

    @classmethod
    def run_local(cls,a,last_good=None):
        # Production tree verification uses actual pinned provider checkout.
        # Only the wire read is isolated: run identical _read_at with a local
        # bare fixture and replace the fixed remote transport in test scope.
        orig=P._git
        def read(d):
            with tempfile.TemporaryDirectory(dir=cls.root) as t:
                w=Path(t);local_git(w,"init","--bare","--template=")
                with patch.object(P,"URL",str(cls.remote)),patch.object(P,"_git",local_git):
                    return P._read_at(w,d)
        raw=I.canon(a)
        with patch.object(P,"_read",side_effect=read):
            return P.prepare(raw,I.sha(raw),last_good=last_good)

    def setUp(self):
        local_git(self.remote,"update-ref",P.REF,self.a["commit"])

    def test_bootstrap_independent_and_equivalent(self):
        self.assertEqual(self.status,"CANDIDATE")
        self.assertFalse(self.binding.exists())
        self.assertNotIn(__package__+".real_admission",sys.modules)
        r=json.loads(self.candidate.receipt)
        self.assertEqual(r["scope"],P.PROFILE)
        self.assertEqual(r["profile_equivalence"]["review_svg_sha256"],I.sha(self.review))
        self.assertEqual(r["profile_equivalence"]["production_svg_sha256"],I.sha(self.candidate.svg))
        self.assertEqual(r["mapping"],self.mapping)
        self.assertEqual(r["display"],self.display)
        self.assertEqual(r["layout"],self.layout)
        for k in ("metrics","projects","sources","cutoff","policy"):
            self.assertEqual(r[k],self.doc[k])
        self.assertFalse(r["publication_authorized"])
        self.assertEqual(r["digest_commit"],self.digest_commit)
        self.assertEqual(r["digest_tree"],self.digest_tree)
        self.assertEqual(r["font_manifest_sha256"],I.sha(
            (self.digest_root/"runtime/resources/assets/fonts/m-plus-rounded-1c/manifest.json").read_bytes()))
        self.assertNotEqual(self.candidate.svg,self.review)
        self.assertEqual(G.E._parse(self.candidate.svg)[0].text,
                         "Spatophillium Snapshot - real informational snapshot")
        self.assertTrue(all(m["collaboration"] is None and not m["variegation"] for m in r["mapping"]))

    def test_determinism(self):
        self.assertEqual(self.run_local(self.a),("CANDIDATE",self.candidate))

    def test_authority_fails_before_read(self):
        with patch.object(P,"_read",side_effect=AssertionError("unexpected read")):
            raw=I.canon(self.a)
            with self.assertRaises((ValueError,Blocked)):
                P.prepare(raw,"0"*64)
            for k,v in (("repository","elsewhere"),("ref","refs/heads/main"),
                        ("path","other.json"),("validator_commit","a"*40),
                        ("commit",None),("tree","0"*40),("review_svg_sha256",None),
                        ("digest_commit","a"*40),("digest_tree","a"*40)):
                a=dict(self.a,**{k:v});raw=I.canon(a)
                with self.assertRaises((ValueError,Blocked)):
                    P.prepare(raw,I.sha(raw))

    def test_reader_ref_tree_digest_length_allowlist(self):
        for k,v in (("commit","a"*40),("tree","a"*40),
                    ("snapshot_sha256","a"*64),("snapshot_bytes",1)):
            with self.assertRaises((ValueError,Blocked)):
                self.run_local(dict(self.a,**{k:v}))
        for extra,mode in ((True,"100644"),(False,"100755")):
            a=self.make_commit(self.raw,extra=extra,mode=mode)
            with self.assertRaises((ValueError,Blocked)):
                self.run_local(a)

    def test_provider_rejects_bad_snapshot(self):
        for raw in (self.raw+b" ", encode(dict(self.doc,synthetic=True))):
            a=self.make_commit(raw)
            with self.assertRaises((ValueError,Blocked)):
                self.run_local(a)

    def test_noop_last_good_and_wrong_review(self):
        c=self.candidate
        with patch.object(G,"_render_doc",side_effect=AssertionError("unexpected render")):
            self.assertEqual(self.run_local(dict(self.a,previous_pin=c.pin),c),("NOOP",c))
            for bad in (dict(self.a,previous_pin="a"*64),dict(self.a,previous_pin=None)):
                with self.assertRaises(ValueError):
                    self.run_local(bad,c)
            other=G.Candidate(c.snapshot,c.svg,c.receipt)
            with self.assertRaises(ValueError):
                self.run_local(dict(self.a,previous_pin=other.pin),other)
            corrupt=P.ProductionCandidate(c.snapshot,c.svg+b" ",c.receipt)
            with self.assertRaises(ValueError):
                self.run_local(dict(self.a,previous_pin=corrupt.pin),corrupt)
        with self.assertRaisesRegex(ValueError,"Approved review"):
            self.run_local(dict(self.a,review_svg_sha256="a"*64))
        self.assertEqual(c.pin,self.candidate.pin)

    def test_stale_and_conflicting_preserve(self):
        c=self.candidate
        # Change only cutoffs / known count in test fixture. Provider must
        # validate the variant; never use an invalid doc to prove stale.
        doc=copy.deepcopy(self.doc)
        # Fixture baseline cutoffs constrain top cutoff: use a future prior
        # variant produced by the same provider shape and keep baseline.
        for s in doc["sources"]:
            s["cutoff"]="2026-12-01T12:00:00Z"
        doc["cutoff"]="2026-12-01T12:00:00Z"
        new=encode(doc)
        I.validate_informational(new,I.sha(new))
        a=self.make_commit(new)
        # Newer unchanged semantics => NOOP, not new artwork.
        a["previous_pin"]=c.pin
        self.assertEqual(self.run_local(a,c),("NOOP",c))
        # Construct a valid prior with later cutoffs and matching receipt;
        # pin is independently supplied by the test authority.
        r=json.loads(c.receipt)
        r.update(sources=doc["sources"],cutoff=doc["cutoff"],snapshot_sha256=I.sha(new),
                 snapshot_bytes=len(new),semantic_sha256=I.operational._semantic(doc))
        prior=P.ProductionCandidate(new,c.svg,I.canon(r))
        local_git(self.remote,"update-ref",P.REF,self.a["commit"])
        with self.assertRaisesRegex(ValueError,"Stale"):
            self.run_local(dict(self.a,previous_pin=prior.pin),prior)
        with patch.object(G,"_render_doc",side_effect=ValueError("injected")):
            with self.assertRaisesRegex(ValueError,"injected"):
                self.run_local(self.a)
        self.assertEqual(c.pin,self.candidate.pin)

    def test_valid_conflict_and_successor(self):
        c=self.candidate
        # A distinct fictional provider admission, same source cutoff.
        b=PTEST.BindingTest(); b.setUp()
        b.bind["projects"]=copy.deepcopy(self.doc["projects"])
        b.bind["projects"][0]["state"]="COMPLETED"
        b.bind["values"]["PROJECTS"]=2
        raw=encode(b.bind)
        changed=admission(raw,I.sha(raw),b.f,b.c)
        doc=I.validate_informational(changed,I.sha(changed))
        self.assertNotEqual(I.operational._semantic(doc),I.operational._semantic(self.doc))
        a=self.make_commit(changed)
        a.update(previous_pin=c.pin,review_svg_sha256=None)
        with patch.object(G,"_render_doc",side_effect=AssertionError("unexpected render")):
            with self.assertRaisesRegex(ValueError,"Conflicting"):
                self.run_local(a,c)
        # Later valid fictional input with changed semantics. No new events
        # are inferred by the consumer; project state stays documentary.
        doc=copy.deepcopy(doc)
        for s in doc["sources"]:
            s["cutoff"]="2026-12-01T12:00:00Z"
        doc["cutoff"]="2026-12-01T12:00:00Z"
        raw=encode(doc)
        I.validate_informational(raw,I.sha(raw))
        a=self.make_commit(raw);a.update(previous_pin=c.pin,review_svg_sha256=None)
        status,next_candidate=self.run_local(a,c)
        self.assertEqual(status,"CANDIDATE")
        self.assertNotEqual(next_candidate.pin,c.pin)
        self.assertEqual(json.loads(next_candidate.receipt)["previous_pin"],c.pin)
        self.assertEqual(json.loads(next_candidate.receipt)["projects"],doc["projects"])
        self.assertEqual(c.pin,self.candidate.pin)

    def test_comparator_rejects_nonfooter_change(self):
        r=json.loads(self.candidate.receipt)["profile_equivalence"]
        root=G.E._parse(self.candidate.svg)
        root.set("width","999")
        with self.assertRaises(ValueError):
            G.E._equivalence(self.review,G.E.ET.tostring(root),r["footer_path"])
        root=G.E._parse(self.candidate.svg)
        node=next(p for p in root.iter(G.E.TAG("path")) if p.get("d"))
        node.set("d","M 0 0 L 1 1")
        with self.assertRaises(ValueError):
            G.E._equivalence(self.review,G.E.ET.tostring(root),r["footer_path"])
