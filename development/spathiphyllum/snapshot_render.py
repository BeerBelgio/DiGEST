"""FC08 internal synthetic renderer candidate. Not a DataBrag wire contract.

The caller supplies the existing Studio37 lab input after artistic mapping.
Revision is a test-harness ordinal, not a provider revision. No real inputs,
network, persistent botanical memory, publisher or historical work access.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import json
import sys

RUNTIME = Path(__file__).resolve().parents[2] / "runtime"
sys.path.insert(0, str(RUNTIME))
from contract import canonical, digest, strict_load, validate, read_bundle
from standalone_cli import generate


@dataclass(frozen=True)
class Candidate:
    revision: int
    input_sha256: str
    bundle: bytes

    @property
    def pin(self):
        return digest(canonical({"revision": self.revision,
                                 "input_sha256": self.input_sha256,
                                 "bundle_sha256": digest(self.bundle)}))


def prepare(raw, *, trusted_input_sha256, revision, last_good=None, expected=None):
    """Pure candidate selection; caller retains last-good on any failure.

    The expected pin protects the supplied baseline, not a remote mutable ref.
    Actual publication/CAS between independent runs is deliberately absent.
    """
    if type(raw) is not bytes or len(raw) > 1024 * 1024:
        raise ValueError("Invalid input bytes")
    if digest(raw) != trusted_input_sha256:
        raise ValueError("Input digest mismatch")
    if type(revision) is not int or revision < 1:
        raise ValueError("Invalid synthetic ordinal")
    doc = strict_load(raw)
    counts, *_ = validate(doc)
    if last_good is None:
        if expected is not None:
            raise ValueError("Missing last-good")
    else:
        if not isinstance(last_good, Candidate) or last_good.pin != expected:
            raise ValueError("Last-good pin mismatch")
        read_bundle(last_good.bundle)
        if revision < last_good.revision:
            raise ValueError("Obsolete synthetic ordinal")
        if revision == last_good.revision:
            if trusted_input_sha256 != last_good.input_sha256:
                raise ValueError("Conflicting synthetic ordinal")
            return last_good
        if trusted_input_sha256 == last_good.input_sha256:
            return Candidate(revision, trusted_input_sha256, last_good.bundle)

    # A: do not hydrate state from another render or from historical G3b.
    bundle = generate(doc, previous=None)
    svg, state, report = read_bundle(bundle)
    if report["counts"] != counts or report["publication_authorized"] is not False:
        raise ValueError("Render result binding")
    if not svg or len(state["projects"]) != counts["PROJECTS"]:
        raise ValueError("Incomplete render result")
    return Candidate(revision, trusted_input_sha256, bundle)


def fixture(name):
    if name not in ("initial", "advance"):
        raise ValueError("Only existing synthetic fixtures")
    raw = (RUNTIME / "fixtures" / (name + ".json")).read_bytes()
    # Trusted only within an independently pinned synthetic checkout.
    return raw, digest(raw)


def main():
    # Fixed output directory; no arbitrary work paths and no persistent state.
    raw, pin = fixture("advance")
    result = prepare(raw, trusted_input_sha256=pin, revision=2)
    svg, _, report = read_bundle(result.bundle)
    out = Path("fc08-synthetic-output")
    out.mkdir(exist_ok=False)
    (out / "spathiphyllum-synthetic.svg").write_bytes(svg)
    receipt = {"mode": "A_STATELESS", "scope": "SYNTHETIC_NOT_LIVE",
               "input_sha256": pin, "svg_sha256": digest(svg),
               "candidate_pin": result.pin, "counts": report["counts"],
               "publication_authorized": False, "credit_delta": 0}
    (out / "receipt.json").write_bytes(canonical(receipt))
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
