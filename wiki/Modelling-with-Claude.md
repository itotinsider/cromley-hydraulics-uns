# Modelling with Claude: from documents to a plant model

> **Disclaimer.** This code is part of the [IT/OT Academy](https://itot.academy), offered by
> [The IT/OT Insider](https://itotinsider.com). It is a generated, vibe-coded system made **only for
> demo purposes**. It may not be used for anything other than demonstration or training: not in
> production, not connected to real equipment, and not as the basis for any real control, quality
> or maintenance decision.
>
> **Important: using your own company's data. This demo runs on public cloud services (Claude,
> GitHub). Before you repeat the exercise with real data from your own company, check that your
> company allows the service you want to use, and under which plan or contract. Know which data you
> may take out of company systems, and how to export, transfer and store it securely. Never upload
> or publish documents, data or results you are not authorised to share, such as confidential,
> personal, customer or export-controlled information. When in doubt, ask your IT, data or
> information security team before you start.**

Every plant sits on a pile of documents that already describe it: an asset register, drawings,
manuals, a FMECA, a maintenance plan. This demo lets an AI agent (Claude Code) read that pile for
Copper Canyon Dam and draft one **plant model** from it: which equipment exists, how it relates,
what measures it and what can go wrong with it. A person reviews the draft, and
a checker refuses anything that cannot be traced back to a source.

It uses the document library of the [RCA demo](RCA-demo-walkthrough). The files are in
[`modelling-demo/`](https://github.com/itotinsider/cromley-hydraulics-uns/tree/main/modelling-demo).

> **Status:** the ground rules, the format, the checker and a hand-made example are there. No
> agent run has been recorded yet, so this page has no scores. Expect to adjust the rules after
> the first runs.

## Why a model, and why this way

- **A tree is not enough.** The asset register is a hierarchy. But the turbine guide bearing also
  depends on a cooling circuit, is measured by two RTD elements that go to two different systems,
  and has failure modes that show up in topics of both trees. Those are relationships across the
  hierarchy: a graph.
- **Modelling by hand stalls.** It takes many people and a lot of time. Most of the context is
  already written down somewhere, and an agent is good at reading it and connecting the dots.
- **A confident wrong model is worse than none.** So the agent only drafts. Every entry carries a
  citation, uncertain links become questions, and a person decides what is accepted.

## What is in the folder

| File | What |
| --- | --- |
| [`bot/CLAUDE.md`](https://github.com/itotinsider/cromley-hydraulics-uns/blob/main/modelling-demo/bot/CLAUDE.md) | The agent's ground rules |
| [`model/MODEL-FORMAT.md`](https://github.com/itotinsider/cromley-hydraulics-uns/blob/main/modelling-demo/model/MODEL-FORMAT.md) | The format of `model.json` and its closed vocabulary |
| [`model/check_model.py`](https://github.com/itotinsider/cromley-hydraulics-uns/blob/main/modelling-demo/model/check_model.py) | The checker (Python standard library only) |
| [`model/read_pdf.py`](https://github.com/itotinsider/cromley-hydraulics-uns/blob/main/modelling-demo/model/read_pdf.py) | Prints the text of a library PDF, page by page (standard library only): what the agent quotes from and what the checker checks against |
| [`model/model.example.json`](https://github.com/itotinsider/cromley-hydraulics-uns/blob/main/modelling-demo/model/model.example.json) | A hand-made example: the Unit 1 turbine guide bearing and what touches it |
| [`workspace.sh`](https://github.com/itotinsider/cromley-hydraulics-uns/blob/main/modelling-demo/workspace.sh) | Builds an isolated workspace for the agent |

## The ground rules

The agent reads them from `CLAUDE.md` at the start of every session. In short:

| Rule | Why |
| --- | --- |
| The agent drafts, a person decides | Nothing is master data until a person accepted it |
| This folder only | No web, and no general knowledge presented as site fact |
| Every node and relationship cites its evidence | Source, place and a quote of at most 25 words, copied exactly |
| Stated or derived | *Stated*: the source says it. *Derived*: the agent matched two things the sources don't equate. Reviewers read the derived ones first |
| Flag, don't guess | A doubt becomes an open question, not an entry |
| Record what the source says, also when it looks wrong | Data is never repaired silently |
| Keep the site's identifiers | Functional locations, FMECA ids, task ids, instrument tags from the P&IDs and topics are the node ids |
| Read a drawing twice | The text (`read_pdf.py`) for tags, tables and notes to quote; the picture for what a line connects. A table row or a note *states* a link, a line only shows it: that one is *derived* |
| Types and instances | A failure mode belongs to the equipment class, not to one of three identical units |
| Master data, not transactions | Work orders and oil samples are not nodes; the model points to the file and the join column |
| Never touch what a person decided | Accepted and rejected items are frozen for the agent |
| Closed vocabulary | A new node or relationship type is proposed in a question, not invented |

## The model file

One JSON file with five parts: `meta`, `sources`, `nodes`, `relationships` and `open_questions`.
The full description is in `MODEL-FORMAT.md`. A relationship looks like this:

```json
{
  "type": "read_by",
  "from": "U1-TE-341A",
  "to": "CCD-CTL",
  "basis": "derived",
  "reasoning": "The asset register has no separate location for the Unit 1 controller; CCD-CTL holds the unit controllers.",
  "evidence": [
    { "source": "om-manual", "where": "section 4.4",
      "quote": "Element A is wired to the owner's unit controller and used for unit protection." },
    { "source": "asset-register", "where": "functional_location=CCD-CTL, column notes",
      "quote": "Unit protection on bearing element A, governor oil pressure, overspeed" }
  ],
  "review": "proposed"
}
```

The format is a working format for drafting and reviewing in Git, not a standard. It borrows its
vocabulary: equipment class versus equipment from ISA-95, taxonomy levels and failure coding from
ISO 14224 (the asset register and the FMECA already use them), and the nodes-and-relationships
shape of a property graph. Standards such as the Asset Administration Shell, B2MML or an
i3X-capable platform are where an accepted model could go next; none of them is made for a cited
draft that people review line by line.

## The example: one bearing pad, two elements, two trees

`model.example.json` models the Unit 1 turbine guide bearing by hand, from the real library rows.
It shows what a tree cannot:

- Pad 1 carries a dual-element Pt100, tagged `TE-341A` and `TE-341B` on the P&IDs. **Element A**
  goes to the owner's unit controller and shows up as `v1.0/DRWPA/CopperCanyon/Powerhouse/Unit1/TurbineGuideBearingTemp`. **Element B** goes
  through junction box JB-U1-04 to the CH monitoring PLC and shows up as
  `v1.0/CH/Fleet/DRWPA/CopperCanyon/CH-FR-1987-0042/Bearings/TGB/PadTemp01`. One pad, two
  sensors, two signals in two trees (see
  [Customer data vs. machine-builder data](Customer-data-vs-machine-builder-data)).
- The bearing `depends_on` cooling circuit TB, which sits in another branch of the hierarchy.
- Failure mode FM-01 `affects` the equipment class and is `detected_by` both signals.

And it shows what a draft should leave open. Three questions, all from the documents:

| Question | Why it matters |
| --- | --- |
| The asset register puts every maintainable item directly under the unit, also where a matching subunit exists. Is that meant? | The model keeps the stated parent, so the hierarchy is flatter than the naming suggests |
| The FMECA assumes quarterly oil sampling for FM-01, the PM plan samples every 182 days. Which is right? | The detection score rests on an interval the plant no longer keeps |
| May the model use the CH monitoring PLC's instrument tags from the P&IDs as sensor ids? | The P&IDs say those tags exist on the drawing only, and the CH PLC publishes by topic |

## Run it

You need [Claude Code](https://claude.com/claude-code) and Python 3. The stack does not have to
run: the agent reads files, not the broker.

```bash
modelling-demo/workspace.sh
```

The script builds a workspace outside the repo (`~/ccd-model/<timestamp>/`) with the library, the
topic inventory, the ground rules, the format and the checker. Web access and the repo itself are
denied in its `.claude/settings.json`. It prints how to start and two prompts:

1. **A first look:** *"Read library/drwpa/records/asset-register.csv, the unit schematics and the P&IDs. List
   the equipment hierarchy of Unit 1 and what you think is missing."* Check the answer against
   what you know before you go on.
2. **The model:** *"Draft the plant model for Unit 1."*

Later, to compare the documents with the broker: *"Map every topic in inventory/topics.csv for
Unit 1 to a node in the model. List the topics you could not place."*

## Check it

```bash
python3 modelling-demo/model/check_model.py modelling-demo/model/model.example.json --library rca-demo
```

The checker fails on an unknown type, a relationship whose ends don't exist or have the wrong
type, a missing citation, a derived relationship without reasoning, a duplicate, a wrong sort
order, and **a quote that is not in the cited source**. CSV and text files are read directly,
PDFs through `read_pdf.py`, a small reader in the same folder that needs nothing but Python. The
agent uses the same reader to quote from manuals and drawings, so what it copies is what the
checker finds. A quote from a PDF the reader cannot open (a scan, for example) fails. The agent
runs the checker itself before it finishes and may not edit it.

## Review it like a colleague's draft

1. Copy the agent's `model/model.json` to `modelling-demo/model/model.json` and run the checker
   (the script prints both commands). The model is output you generate yourself: Git ignores the
   file, the repo only holds the hand-made example. The file is sorted, so comparing two runs
   (`diff`) only shows the lines that changed.
2. Read the **derived** relationships first, then the open questions. `python3 modelling-demo/model/view_model.py`
   makes a page to browse the model: see below.
3. Spot-check a few citations: open the source at the place given and read the quote in context.
4. Set what you agree with to `"review": "accepted"` and what is wrong to `"rejected"`, with the
   fix, in that file. The next workspace starts from it, and the agent leaves those items alone.

## Browse the model

```bash
python3 modelling-demo/model/view_model.py                      # your model.json -> model.html
python3 modelling-demo/model/view_model.py model.example.json   # the hand-made example
```

The script writes one HTML page with the model inside and prints its address; open it in a
browser. It needs nothing but Python, and the page works from disk.

- **Left:** the equipment tree (from the `part_of` links), the other node types, and a search on
  id, tag, name and topic.
- **Middle, Neighbourhood:** what the selected item is linked to, one step away: what points to it
  on the left, what it points to on the right, grouped by relationship. Click a box to move
  there. A **dashed** line is a derived link: click it to read the reasoning and the evidence.
- **Middle, Dependencies:** the `depends_on` chains, all the way: what an item needs and what
  needs it (which bearings lose cooling when the strainer blocks).
- **Middle, Open questions:** every question with its evidence and the items it is about.
- **Right:** the properties, the evidence quotes with source and place, the review status.

The page is read-only: you still set `accepted` and `rejected` in `model.json`, and run the
script again to see the change.

See also [RCA with Claude: a guide for engineers](RCA-guide-for-engineers) and
[Example Unified Namespace](Example-Unified-Namespace).
