"""The modelling demo: the hand-made example model stays valid against the document library, the
checker really refuses what it should, and the format document and the checker agree."""
import copy
import importlib.util
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = os.path.join(ROOT, "modelling-demo", "model")
CHECKER = os.path.join(MODEL_DIR, "check_model.py")
EXAMPLE = os.path.join(MODEL_DIR, "model.example.json")
LIBRARY = os.path.join(ROOT, "rca-demo")


def _check(model_path):
    return subprocess.run([sys.executable, CHECKER, model_path, "--library", LIBRARY],
                          capture_output=True, text=True)


def _example():
    with open(EXAMPLE, encoding="utf-8") as f:
        return json.load(f)


def _check_changed(tmp_path, change):
    model = copy.deepcopy(_example())
    change(model)
    path = tmp_path / "model.json"
    path.write_text(json.dumps(model), encoding="utf-8")
    return _check(str(path))


def test_example_model_passes_the_checker():
    r = _check(EXAMPLE)
    assert r.returncode == 0, r.stdout + r.stderr


def test_checker_refuses_an_invented_quote(tmp_path):
    def change(m):
        node = next(n for n in m["nodes"] if n["id"] == "CCD")
        node["evidence"][0]["quote"] = "Copper Canyon Dam pumped storage plant"
    r = _check_changed(tmp_path, change)
    assert r.returncode == 1 and "quote not found in asset-register" in r.stdout, r.stdout


def _pdf_evidence(model):
    """The first piece of evidence in the example that cites a PDF, with its source."""
    pdfs = {s["id"]: s for s in model["sources"] if s["path"].endswith(".pdf")}
    for item in model["nodes"] + model["relationships"]:
        for e in item["evidence"]:
            if e["source"] in pdfs:
                return e, pdfs[e["source"]]
    raise AssertionError("the example cites no PDF")


def test_checker_refuses_an_invented_quote_in_a_pdf(tmp_path):
    def change(m):
        _pdf_evidence(m)[0]["quote"] = "Element C is wired to the grid operator."
    r = _check_changed(tmp_path, change)
    assert r.returncode == 1 and "quote not found in" in r.stdout, r.stdout


def test_checker_refuses_a_pdf_it_cannot_read(tmp_path):
    """A quote that cannot be traced fails: here the cited PDF is not a PDF the reader understands."""
    lib = tmp_path / "lib"
    (lib / "library").mkdir(parents=True)
    (lib / "library" / "scan.pdf").write_bytes(b"%PDF-1.4\n% a scan: no text in here\n%%EOF\n")
    model = {"meta": {"format": "plant-model/0.1"}, "relationships": [], "open_questions": [],
             "sources": [{"id": "scan", "path": "library/scan.pdf", "title": "A scan", "role": "master"}],
             "nodes": [{"id": "CCD", "type": "FunctionalLocation", "name": "Plant", "review": "proposed",
                        "evidence": [{"source": "scan", "where": "page 1", "quote": "Copper Canyon Dam"}]}]}
    path = tmp_path / "model.json"
    path.write_text(json.dumps(model), encoding="utf-8")
    r = subprocess.run([sys.executable, CHECKER, str(path), "--library", str(lib)], capture_output=True, text=True)
    if "quote not found" in r.stdout:      # a machine with pdftotext reads the file as empty text
        return
    assert r.returncode == 1 and "cannot be read" in r.stdout, r.stdout


def _reader():
    spec = importlib.util.spec_from_file_location("read_pdf", os.path.join(MODEL_DIR, "read_pdf.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _library_pdfs():
    out = []
    for folder, _, files in os.walk(os.path.join(LIBRARY, "library")):
        out += [os.path.join(folder, f) for f in files if f.endswith(".pdf")]
    return sorted(out)


def test_pdf_reader_reads_every_library_pdf():
    """Every PDF in the library gives text on every page: a document the reader cannot read would
    make its quotes uncheckable."""
    reader = _reader()
    pdfs = _library_pdfs()
    assert len(pdfs) >= 7, pdfs
    for path in pdfs:
        pages = reader.read_pages(path)
        assert pages and all(len(p) > 200 for p in pages), f"{os.path.basename(path)}: a page without text"


def test_pdf_reader_text_is_what_the_documents_say():
    """Known lines: a sentence with bold in it comes out whole, a wrapped paragraph and a table
    row are found once line breaks are reduced to spaces (as the checker does), and the P&IDs
    come out sheet by sheet."""
    reader = _reader()
    by_name = {os.path.basename(p).split("_")[0]: p for p in _library_pdfs()}

    def flat(text):
        return " ".join(text.split())

    manual = reader.read_pages(by_name["CH-DOC-OM-0101"])
    assert "Element B is wired to the CH monitoring PLC." in manual[2].splitlines()
    assert "Pad 1 of every bearing carries a dual-element Pt100:" in flat(manual[2])
    assert "room therefore sees one pad per bearing; the CH PLC sees all pads" in flat(manual[2])

    pid = reader.read_pages(by_name["DRWPA-DWG-PID-0200"])
    assert len(pid) == 9
    for no, code in enumerate(("PID-00", "PID-01", "PID-02", "PID-03", "PID-04", "PID-05", "PID-06", "PID-07", "PID-07")):
        assert f"{code}   (" in pid[no], f"sheet {no + 1} is not {code}"
    assert "Pt100 TE-341A (pad 1, element A) Powerhouse/Unit<x>/TurbineGuideBearingTemp" in flat(pid[7])
    assert "Ux-TE-341B PID-03 TGB pad 1, element B Bearings/TGB/PadTemp01" in flat(pid[8])
    assert "trip 90 °C, 5 s" in pid[3] and "River flow below minimum < 10 m³/s, 30 s" in flat(pid[6])


def test_viewer_page_holds_the_model(tmp_path):
    """view_model.py writes one self-contained page: the model is in it, text from the model cannot
    close the script element, and the page loads nothing from elsewhere."""
    spec = importlib.util.spec_from_file_location("view_model", os.path.join(MODEL_DIR, "view_model.py"))
    view = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(view)
    with open(os.path.join(MODEL_DIR, "viewer.html"), encoding="utf-8") as f:
        template = f.read()
    assert template.count(view.PLACEHOLDER) == 1
    assert not re.search(r"""(src|href)\s*=\s*["']?(https?:)?//""", template), "the viewer must not load anything from the network"

    out = tmp_path / "example.html"
    assert view.main([EXAMPLE, "--out", str(out)]) == 0
    html = out.read_text(encoding="utf-8")
    with open(EXAMPLE, encoding="utf-8") as f:
        model = json.load(f)
    data = html.split("const MODEL = ", 1)[1].split(";\n</script>", 1)[0]
    assert json.loads(data) == model

    nasty = {"meta": {"title": "</script><script>alert(1)</script>"}, "nodes": [], "relationships": []}
    page = view.page(nasty, template)
    assert page.count("</script>") == template.count("</script>")
    assert view.main([str(tmp_path / "missing.json")]) == 1


def test_workspace_gets_the_pdf_reader():
    with open(os.path.join(ROOT, "modelling-demo", "workspace.sh"), encoding="utf-8") as f:
        assert "read_pdf.py" in f.read()


def test_checker_refuses_a_dangling_relationship(tmp_path):
    r = _check_changed(tmp_path, lambda m: m["relationships"][0].update(to="FM-99"))
    assert r.returncode == 1 and "is not a node in this model" in r.stdout, r.stdout


def test_checker_refuses_a_derived_relationship_without_reasoning(tmp_path):
    def change(m):
        next(r for r in m["relationships"] if r["basis"] == "derived").pop("reasoning")
    r = _check_changed(tmp_path, change)
    assert r.returncode == 1 and "needs 'reasoning'" in r.stdout, r.stdout


def test_model_format_names_the_checkers_vocabulary():
    spec = importlib.util.spec_from_file_location("check_model", CHECKER)
    checker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(checker)
    with open(os.path.join(MODEL_DIR, "MODEL-FORMAT.md"), encoding="utf-8") as f:
        doc = f.read()
    missing = [t for t in list(checker.NODE_TYPES) + list(checker.REL_TYPES) if f"`{t}`" not in doc]
    assert not missing, f"MODEL-FORMAT.md does not name: {missing}"
