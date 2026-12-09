#!/usr/bin/env python3
"""Check a plant-model/0.1 file (see MODEL-FORMAT.md). Standard library only.

    python3 model/check_model.py model/model.json [--library DIR]

With --library, every quote is looked up in the source file it cites: CSV and text files
directly, PDFs through read_pdf.py (next to this file; `pdftotext` only for a PDF it cannot read).
A quote in a PDF that neither can read fails: it cannot be traced. Exit code 1 when anything fails.
"""
import argparse
import csv
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import read_pdf  # noqa: E402

NODE_TYPES = ["EquipmentClass", "FailureMode", "FunctionalLocation", "MaintenanceTask", "Sensor", "Signal"]
REL_TYPES = {  # type: (from node type, to node type)
    "part_of": ("FunctionalLocation", "FunctionalLocation"),
    "instance_of": ("FunctionalLocation", "EquipmentClass"),
    "depends_on": ("FunctionalLocation", "FunctionalLocation"),
    "measures": ("Sensor", "FunctionalLocation"),
    "wired_via": ("Sensor", "FunctionalLocation"),
    "read_by": ("Sensor", "FunctionalLocation"),
    "published_as": ("Sensor", "Signal"),
    "describes": ("Signal", "FunctionalLocation"),
    "affects": ("FailureMode", "EquipmentClass"),
    "detected_by": ("FailureMode", "Signal"),
    "addresses": ("MaintenanceTask", "FailureMode"),
    "applies_to": ("MaintenanceTask", "FunctionalLocation"),
}
REVIEW = {"proposed", "accepted", "rejected"}
MAX_QUOTE_WORDS = 25


def squash(text):
    return re.sub(r"\s+", " ", text).strip()


def source_text(path):
    """The searchable text of a source file, or None when it can't be read here."""
    if path.suffix.lower() == ".pdf":
        try:
            return squash(read_pdf.read_text(path))
        except (read_pdf.CannotRead, ValueError, OSError, read_pdf.zlib.error):
            if not shutil.which("pdftotext"):
                return None
            return squash(subprocess.run(["pdftotext", str(path), "-"], capture_output=True, text=True).stdout)
    raw = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() == ".csv":
        with path.open(newline="", encoding="utf-8", errors="replace") as f:
            raw += "\n" + "\n".join(cell for row in csv.reader(f) for cell in row)
    return squash(raw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--library", help="folder the source paths are relative to; switches on the quote check")
    args = ap.parse_args()

    model = json.loads(Path(args.model).read_text(encoding="utf-8"))
    errors, notes = [], []
    err = errors.append

    for key in ("meta", "sources", "nodes", "relationships", "open_questions"):
        if key not in model:
            err(f"top level: '{key}' is missing")
    if errors:
        return report(errors, notes)
    if model["meta"].get("format") != "plant-model/0.1":
        err("meta.format must be 'plant-model/0.1'")

    # sources
    sources = {}
    for s in model["sources"]:
        sid = s.get("id")
        if not sid or sid in sources:
            err(f"source id missing or duplicate: {sid!r}")
        sources[sid] = s
        if s.get("role") not in ("master", "records"):
            err(f"source {sid}: role must be 'master' or 'records'")
        if s.get("role") == "records" and not s.get("joins"):
            err(f"source {sid}: a records source needs 'joins'")
        if not s.get("path"):
            err(f"source {sid}: 'path' is missing")

    texts = {}

    def check_evidence(owner, evidence):
        if not evidence:
            err(f"{owner}: no evidence")
        for e in evidence or []:
            sid, quote = e.get("source"), e.get("quote", "")
            if sid not in sources:
                err(f"{owner}: evidence cites unknown source {sid!r}")
                continue
            if not e.get("where"):
                err(f"{owner}: evidence from {sid} has no 'where'")
            if not quote:
                err(f"{owner}: evidence from {sid} has no 'quote'")
            elif len(quote.split()) > MAX_QUOTE_WORDS:
                err(f"{owner}: quote from {sid} is longer than {MAX_QUOTE_WORDS} words")
            if args.library and quote:
                if sid not in texts:
                    path = Path(args.library) / sources[sid]["path"]
                    texts[sid] = source_text(path) if path.exists() else False
                    if texts[sid] is False:
                        err(f"source {sid}: file not found: {path}")
                    elif texts[sid] is None:
                        err(f"source {sid}: the PDF cannot be read (see read_pdf.py), so its quotes cannot be checked")
                if texts[sid] and squash(quote) not in texts[sid]:
                    err(f"{owner}: quote not found in {sid}: {quote!r}")

    # nodes
    nodes = {}
    for n in model["nodes"]:
        nid = n.get("id")
        if not nid or nid in nodes:
            err(f"node id missing or duplicate: {nid!r}")
        nodes[nid] = n
        if n.get("type") not in NODE_TYPES:
            err(f"node {nid}: unknown type {n.get('type')!r}")
        if not n.get("name"):
            err(f"node {nid}: 'name' is missing")
        if n.get("review") not in REVIEW:
            err(f"node {nid}: review must be one of {sorted(REVIEW)}")
        check_evidence(f"node {nid}", n.get("evidence"))
    if [(n.get("type"), n.get("id")) for n in model["nodes"]] != sorted((n.get("type"), n.get("id")) for n in model["nodes"]):
        err("nodes are not sorted by type, then id")

    # relationships
    seen = set()
    for r in model["relationships"]:
        key = (r.get("type"), r.get("from"), r.get("to"))
        label = f"relationship {key[1]} -{key[0]}-> {key[2]}"
        if key in seen:
            err(f"{label}: duplicate")
        seen.add(key)
        if key[0] not in REL_TYPES:
            err(f"{label}: unknown type")
        for end in ("from", "to"):
            if r.get(end) not in nodes:
                err(f"{label}: '{end}' is not a node in this model")
        if key[0] in REL_TYPES and key[1] in nodes and key[2] in nodes:
            want = REL_TYPES[key[0]]
            got = (nodes[key[1]].get("type"), nodes[key[2]].get("type"))
            if got != want:
                err(f"{label}: must go {want[0]} -> {want[1]}, not {got[0]} -> {got[1]}")
        if r.get("basis") not in ("stated", "derived"):
            err(f"{label}: basis must be 'stated' or 'derived'")
        if r.get("basis") == "derived" and not r.get("reasoning"):
            err(f"{label}: a derived relationship needs 'reasoning'")
        if r.get("review") not in REVIEW:
            err(f"{label}: review must be one of {sorted(REVIEW)}")
        check_evidence(label, r.get("evidence"))
    keys = [(r.get("type"), r.get("from"), r.get("to")) for r in model["relationships"]]
    if keys != sorted(keys, key=lambda k: tuple(str(x) for x in k)):
        err("relationships are not sorted by type, then from, then to")

    # open questions
    qids = set()
    for q in model["open_questions"]:
        qid = q.get("id")
        if not qid or qid in qids:
            err(f"open question id missing or duplicate: {qid!r}")
        qids.add(qid)
        for field in ("question", "why"):
            if not q.get(field):
                err(f"open question {qid}: '{field}' is missing")
        for nid in q.get("about", []):
            if nid not in nodes:
                err(f"open question {qid}: 'about' names {nid!r}, which is not a node")

    derived = sum(1 for r in model["relationships"] if r.get("basis") == "derived")
    notes.append(f"{len(nodes)} nodes, {len(model['relationships'])} relationships ({derived} derived), "
                 f"{len(model['open_questions'])} open questions, {len(sources)} sources")
    return report(errors, notes)


def report(errors, notes):
    for n in dict.fromkeys(notes):
        print(n)
    for e in errors:
        print("FAIL", e)
    print("OK" if not errors else f"{len(errors)} problem(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
