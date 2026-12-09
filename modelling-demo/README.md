# Modelling demo: from the document library to a draft plant model

An AI agent (Claude Code) reads Copper Canyon Dam's documents and records and drafts one plant
model: which equipment exists, how it relates, what measures it and what can go wrong with it.
Every entry cites its source, a person reviews the draft, and a checker refuses
what cannot be traced back. It uses the same document library as the RCA demo
(`../rca-demo/library/`). Everything is fictional and for training only.

## Folders

| Path | For | Give it to the agent? |
| --- | --- | --- |
| `bot/CLAUDE.md` | The agent's ground rules: it drafts, a person decides; this folder only; a citation for every entry; flag, don't guess; how to read PDFs and the P&IDs | **Yes**, as the workspace's `CLAUDE.md` |
| `model/MODEL-FORMAT.md` | The format of `model.json` (`plant-model/0.1`): nodes, relationships, sources, open questions, the closed vocabulary | **Yes** |
| `model/check_model.py` | The checker: structure, links, citations, sort order and every quote against its source (standard library only) | **Yes** |
| `model/read_pdf.py` | Prints the text of a library PDF page by page (manuals, schematics, P&IDs, RCA reports). The agent quotes from it and the checker reads PDFs through it (standard library only) | **Yes** |
| `model/model.example.json` | A hand-made example: the Unit 1 turbine guide bearing and what touches it. Not agent output | **No**: the agent would copy it |
| `model/model.json` | The model itself: output you generate by running the agent, and then review. Git ignores it | Yes, to continue from |
| `model/view_model.py`, `model/viewer.html` | The viewer: makes `model.html` from a model, one page to browse it (equipment tree, links, dependencies, evidence, open questions). Read-only, Git ignores the page | No |
| `workspace.sh` | Builds an isolated workspace outside the repo and prints how to start | No |

`bot/CLAUDE.md` sits in `bot/` and not at the top of this folder, so that Claude Code does not
load it while working on the repo itself.

## Run it

```bash
modelling-demo/workspace.sh          # builds ~/ccd-model/<timestamp>/ and prints the next steps
```

Check a model against the library, from the repo root:

```bash
python3 modelling-demo/model/check_model.py modelling-demo/model/model.example.json --library rca-demo
python3 modelling-demo/model/read_pdf.py rca-demo/library/drwpa/drawings/*.pdf --page 4   # the text of one P&ID sheet
```

Browse a model in the browser (writes `model.html` next to the model and prints its address):

```bash
python3 modelling-demo/model/view_model.py                      # your model.json
python3 modelling-demo/model/view_model.py model.example.json   # the hand-made example
```

The wiki page [Modelling with Claude](https://github.com/itotinsider/cromley-hydraulics-uns/wiki/Modelling-with-Claude)
walks through the rules, the format and the review.
