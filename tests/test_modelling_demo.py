"""The modelling demo: the hand-made example model stays valid against the document library, the
checker really refuses what it should, and the format document and the checker agree."""
import copy
import importlib.util
import json
import os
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
