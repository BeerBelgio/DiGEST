"""FC08 shared synthetic consumer. DataBrag owns validation and aggregates.

No acquisition, historical state, new wire format or publication.
The renderer input below is the existing internal Signal Bars contract.
"""
import argparse
import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from operational_snapshot import decode
from renderer_registry import render

PROVIDER_COMMIT = "0e0f23ad2c41fd40b579bf7bb0ac3cfe7e6a060a"
FIXTURE_PIN = "d60828562db13cb03f5a5a3136849c13e4ee2143216e8d8826d03934fdbec355"
LABELS = ("RELEASES", "COMMITS", "MERGES", "BUILDS", "REVISIONS",
          "TEST SESSIONS", "PROJECTS", "ACTIVITIES")
NS = {"s": "http://www.w3.org/2000/svg"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def metric_id(label):
    return label.lower().replace(" ", "-")


def prepare(raw, *, expected):
    # Reuse the exact provider validator, including its synthetic-only guard.
    doc = decode(raw, expected)
    rows = [{"id": metric_id(label), "value": doc["metrics"][label]["value"]}
            for label in LABELS]
    # Do not sum, infer or alter provider values. Unsupported renderer
    # magnitudes fail closed in the original Signal Bars validator.
    result = render("signal-bars", {"schema": "aglab-metrics/0.1",
                                   "source": "synthetic", "metrics": rows})
    if result.state is not None or result.checkpoint is not None:
        raise ValueError("Unexpected stateful output")
    if result.report["publication_authorized"] is not False:
        raise ValueError("Unexpected publication authority")
    root = ET.fromstring(result.svg)
    texts = [n.text for n in root.findall("s:text", NS)]
    expected_text = []
    for row in sorted(rows, key=lambda x: x["id"]):
        expected_text.extend((row["id"], "N/A" if row["value"] is None
                              else str(row["value"])))
    if root.tag != "{http://www.w3.org/2000/svg}svg" or texts != expected_text:
        raise ValueError("SVG metrics mismatch")

    # Review receipt, not a second consumer contract or a persistent archive.
    receipt = {"schema": "digest-fc08-synthetic-review/1",
               "scope": "SYNTHETIC_NOT_LIVE", "mode": "A_STATELESS",
               "renderer": "signal-bars", "artistic_acceptance": False,
               "spathiphyllum": "DEFERRED_ARTISTIC_ADAPTER",
               "provider_commit": PROVIDER_COMMIT,
               "snapshot_sha256": expected,
               "snapshot_schema": doc["schema"], "policy": doc["policy"],
               "cutoff": doc["cutoff"], "sources": doc["sources"],
               "metrics": doc["metrics"], "projects": doc["projects"],
               "svg_sha256": sha(result.svg),
               "publication_authorized": False, "credit_delta": 0}
    return result.svg, receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    # Hosted invocation accepts only the independently pinned common fixture.
    svg, receipt = prepare(args.snapshot.read_bytes(), expected=FIXTURE_PIN)
    out = Path("fc08-shared-output")
    out.mkdir(exist_ok=False)
    (out / "signal-bars-synthetic.svg").write_bytes(svg)
    (out / "receipt.json").write_text(
        json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False) + "\n",
        encoding="utf-8")
    print(json.dumps({"snapshot_sha256": receipt["snapshot_sha256"],
                      "svg_sha256": receipt["svg_sha256"],
                      "provider_commit": PROVIDER_COMMIT,
                      "renderer": receipt["renderer"],
                      "publication_authorized": False, "credit_delta": 0},
                     sort_keys=True))


if __name__ == "__main__":
    main()
