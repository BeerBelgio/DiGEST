"""FC08 first production candidate. Read-only, no publication or scheduler.

An independently trusted decision digest binds immutable source and previous
candidate. The caller must receive it through DES/owner authority, not from
the snapshot repository or a self-issued checksum.
"""
import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from . import information_provider as I
from memory import instant
from snapshot_output import _Writer, REF, PATH

REPOSITORY = "BeerBelgio/DataBrag"
URL = "https://github.com/BeerBelgio/DataBrag.git"
PROFILE = "REAL_INFORMATIONAL_PRODUCTION_CANDIDATE"
PROVIDER_TREE = "e1b06442f6afa6546e62aba9c2cd9e97e66e24fd"
MAX_BYTES = 1_048_576


def decision(raw, trusted_pin):
    # This is an authority envelope, not a second snapshot contract.
    a = I.operational.parse(raw, trusted_pin, limit=16384)
    I.require(type(a) is dict and set(a) == {
        "operation", "repository", "ref", "path", "commit", "tree",
        "snapshot_sha256", "snapshot_bytes", "validator_commit",
        "previous_pin", "review_svg_sha256", "digest_commit", "digest_tree"}, "Authority inventory")
    I.require((a["operation"],a["repository"],a["ref"],a["path"],a["validator_commit"]) ==
              (PROFILE,REPOSITORY,REF,PATH,I.DATABRAG_COMMIT), "Authority scope")
    for k,n in (("commit",40),("tree",40),("digest_commit",40),("digest_tree",40),("snapshot_sha256",64),
                ("previous_pin",64),("review_svg_sha256",64)):
        v = a[k]
        if k in ("previous_pin","review_svg_sha256") and v is None:
            continue
        I.require(type(v) is str and re.fullmatch("[0-9a-f]{%d}" % n,v)
                  and v != "0"*n, "Authority pin: "+k)
    I.require(type(a["snapshot_bytes"]) is int and 0 < a["snapshot_bytes"] <= MAX_BYTES,
              "Authority size")
    # First bootstrap must match independently approved offline artwork.
    I.require(a["previous_pin"] is not None or a["review_svg_sha256"] is not None,
              "Bootstrap review pin required")
    return a


def _git(work, *args):
    env = {"HOME": str(work), "PATH": "/usr/bin:/bin", "LC_ALL": "C",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
           "GIT_TERMINAL_PROMPT": "0", "GIT_ALLOW_PROTOCOL": "https"}
    p = subprocess.run(["/usr/bin/git", "-c", "http.followRedirects=false",
                        "-c", "core.hooksPath=/dev/null", "-c", "credential.helper=",
                        "-c", "fetch.fsckObjects=true", "-C", str(work), *args],
                       env=env, capture_output=True, timeout=60)
    I.require(p.returncode == 0, "Read-only Git rejected or uncertain; stop")
    return p.stdout


def _checkout_tree(root, commit, tree, label):
    # Trusted fresh checkout; verify every tracked blob, not just HEAD.
    I.require(_git(root,"rev-parse","HEAD").decode().strip() == commit,
              label + " checkout commit")
    I.require(_git(root,"rev-parse","HEAD^{tree}").decode().strip() == tree,
              label + " checkout tree")
    rows = _git(root,"ls-tree","-r","-z","HEAD").split(b"\0")
    for row in rows:
        if not row:
            continue
        meta, name = row.decode().split("\t",1)
        mode, kind, oid = meta.split()
        p = root/name
        I.require(mode in ("100644","100755") and kind == "blob" and
                  p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(root) and
                  I.git_blob(p.read_bytes()) == oid, label + " checkout blob")


def _provider_tree():
    _checkout_tree(Path(I.provider.__file__).resolve().parent,
                   I.DATABRAG_COMMIT, PROVIDER_TREE, "Provider")
    I._bind_provider()


def _digest_tree(a):
    root = Path(__file__).resolve().parents[2]
    _checkout_tree(root, a["digest_commit"], a["digest_tree"], "DiGEST")
    font_manifest = root/"runtime/resources/assets/fonts/m-plus-rounded-1c/manifest.json"
    return I.sha(font_manifest.read_bytes())


def _read_at(work, a):
    # Reuse only the read-only ref and output allowlist of DataBrag's
    # existing Git primitive. No writer transition/prepare/publish invoked.
    reader = _Writer(REF, _git)
    I.require(reader.ref(work, URL) == a["commit"], "Stale output ref")
    _git(work, "fetch", "--no-tags", "--depth=1", URL, a["commit"])
    I.require(_git(work,"rev-parse","FETCH_HEAD^{commit}").decode().strip() == a["commit"],
              "Fetched commit mismatch")
    I.require(_git(work,"rev-parse",a["commit"]+"^{tree}").decode().strip() == a["tree"],
              "Fetched tree mismatch")
    rows = _git(work,"ls-tree","-r",a["commit"]).decode().splitlines()
    I.require(len(rows)==1 and rows[0].startswith("100644 blob ") and
              rows[0].endswith("\t"+PATH), "Output tree allowlist")
    size = int(_git(work,"cat-file","-s",a["commit"]+":"+PATH))
    I.require(size == a["snapshot_bytes"], "Snapshot byte length")
    raw = reader.output_file(work,a["commit"])
    I.require(len(raw)==size and I.sha(raw)==a["snapshot_sha256"], "Snapshot bytes mismatch")
    I.require(reader.ref(work,URL)==a["commit"], "Output ref changed during read")
    return raw


def _read(a):
    with tempfile.TemporaryDirectory(prefix="fc08-production-read-") as tmp:
        work = Path(tmp)
        _git(work,"init","--bare","--template=")
        return _read_at(work,a)


@dataclass(frozen=True)
class ProductionCandidate:
    snapshot: bytes
    svg: bytes
    receipt: bytes

    @property
    def pin(self):
        return I.sha(I.canon([I.sha(self.snapshot), I.sha(self.svg), I.sha(self.receipt)]))


def _previous(a, last_good, doc):
    if last_good is None:
        I.require(a["previous_pin"] is None, "Missing production last-good")
        return False
    I.require(type(last_good) is ProductionCandidate and
              last_good.pin == a["previous_pin"], "Production last-good binding")
    r = json.loads(last_good.receipt)
    old = I.validate_informational(last_good.snapshot, I.sha(last_good.snapshot))
    I.require(I.canon(r)==last_good.receipt and r["scope"]==PROFILE and
              r["provider_validator_commit"]==I.DATABRAG_COMMIT and
              r["snapshot_sha256"]==I.sha(last_good.snapshot) and
              r["svg_sha256"]==I.sha(last_good.svg) and
              r["semantic_sha256"]==I.operational._semantic(old) and
              r["publication_authorized"] is False and
              all(r[k]==old[k] for k in ("metrics","projects","sources","cutoff","policy")),
              "Production last-good integrity")
    a0={(s["source_id"],s["kind"]):instant(s["cutoff"]) for s in old["sources"]}
    b0={(s["source_id"],s["kind"]):instant(s["cutoff"]) for s in doc["sources"]}
    I.require(a0.keys()==b0.keys() and all(b0[k]>=a0[k] for k in a0), "Stale or changed source scope")
    if I.operational._semantic(doc)==I.operational._semantic(old):
        return True
    I.require(instant(doc["cutoff"])>instant(old["cutoff"]), "Conflicting or obsolete snapshot")
    return False


def prepare(authority_raw, trusted_authority_pin, *, last_good=None):
    a=decision(authority_raw,trusted_authority_pin)
    _provider_tree()
    font_manifest_pin=_digest_tree(a)
    raw=_read(a)
    doc=I.validate_informational(raw,a["snapshot_sha256"])
    if _previous(a,last_good,doc):
        # Do not relabel old provenance; no output replacement.
        return "NOOP",last_good
    from . import snapshot_garden as G
    svg,mapping,display,layout=G._render_doc(doc,centric=True,profile=G.E._ReviewProfile.PRODUCTION)
    proof=layout.pop("profile_equivalence")
    if a["review_svg_sha256"] is not None:
        I.require(proof["review_svg_sha256"]==a["review_svg_sha256"],
                  "Approved review SVG binding mismatch")
    r={"schema":"digest-fc08-production-candidate/1","scope":PROFILE,
       "artwork":"spatophillium-snapshot-a","mode":"A_STATELESS",
       "mapping_policy":G.POLICY,"shape_default":"neutral geometry; not observed age",
       "provider_validator_commit":I.DATABRAG_COMMIT,"provider_validator_tree":PROVIDER_TREE,
       "provider_validator_blobs":I.BLOBS,"validator":"fc08_github_writer._informational",
       "authority_sha256":trusted_authority_pin,"digest_commit":a["digest_commit"],
       "digest_tree":a["digest_tree"],"font_manifest_sha256":font_manifest_pin,
       "repository":REPOSITORY,"ref":REF,"path":PATH,
       "snapshot_output_commit":a["commit"],"snapshot_output_tree":a["tree"],
       "snapshot_sha256":I.sha(raw),"snapshot_bytes":len(raw),
       "semantic_sha256":I.operational._semantic(doc),"snapshot_schema":doc["schema"],
       "metrics":doc["metrics"],"sources":doc["sources"],"projects":doc["projects"],
       "cutoff":doc["cutoff"],"policy":doc["policy"],"synthetic":doc["synthetic"],
       "mapping":mapping,"display":display,"layout":layout,"profile_equivalence":proof,
       "svg_sha256":I.sha(svg),"previous_pin":a["previous_pin"],
       "credit_delta":0,"publication_authorized":False,"artistic_acceptance":False}
    return "CANDIDATE",ProductionCandidate(raw,svg,I.canon(r))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authority",type=Path,required=True)
    parser.add_argument("--trusted-authority-sha256",required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    # Explicit first-bootstrap CLI only; no automatic state loading.
    if args.out.exists() or args.out.is_symlink():
        raise ValueError("Fresh output directory required")
    status,c=prepare(args.authority.read_bytes(),args.trusted_authority_sha256)
    I.require(status=="CANDIDATE","Bootstrap did not render")
    args.out.mkdir(exist_ok=False,mode=0o700)
    (args.out/"spatophillium.svg").write_bytes(c.svg)
    (args.out/"receipt.json").write_bytes(c.receipt)
    (args.out/"snapshot.json").write_bytes(c.snapshot)
    print(json.dumps({"status":status,"candidate_pin":c.pin,"svg_sha256":I.sha(c.svg),
                      "publication_authorized":False}))


if __name__=="__main__":
    main()
