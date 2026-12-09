#!/usr/bin/env python3
"""Make a page to browse a plant model: one HTML file with the model inside, opened from disk.

    python3 modelling-demo/model/view_model.py                      # model.json -> model.html, next to it
    python3 modelling-demo/model/view_model.py model.example.json   # another model (-> model.example.html)
    python3 modelling-demo/model/view_model.py my.json --out /tmp/my.html

The page (viewer.html, in this folder) is read-only: an equipment tree and a search on the left,
what the selected item is linked to in the middle, its properties and evidence on the right, a
view of the `depends_on` chains and the open questions. Standard library only.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PLACEHOLDER = '"__MODEL__"'


def page(model, template):
    """The viewer with the model in it. `</` is escaped so that no text in the model can close
    the script element."""
    if template.count(PLACEHOLDER) != 1:
        raise ValueError("viewer.html must contain the placeholder %s exactly once" % PLACEHOLDER)
    data = json.dumps(model, ensure_ascii=False, separators=(",", ":"))
    data = data.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    return template.replace(PLACEHOLDER, data)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Make an HTML page to browse a plant model.")
    ap.add_argument("model", nargs="?", default="model.json", help="the model (default: model.json in this folder)")
    ap.add_argument("--out", help="the page to write (default: next to the model, .html)")
    args = ap.parse_args(argv)

    path = args.model if os.path.exists(args.model) else os.path.join(HERE, args.model)
    if not os.path.exists(path):
        print("No model at %s. Generate one first (see modelling-demo/README.md), or name a file." % args.model, file=sys.stderr)
        return 1
    with open(path, encoding="utf-8") as f:
        model = json.load(f)
    with open(os.path.join(HERE, "viewer.html"), encoding="utf-8") as f:
        template = f.read()
    out = args.out or os.path.splitext(path)[0] + ".html"
    with open(out, "w", encoding="utf-8") as f:
        f.write(page(model, template))
    print("%d nodes, %d relationships, %d open questions" % (
        len(model.get("nodes", [])), len(model.get("relationships", [])), len(model.get("open_questions", []))))
    print("Open: file://" + os.path.abspath(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
