# Plant model format (`plant-model/0.1`)

One JSON file, `model.json`, holding a property graph: **nodes** (things), **relationships**
(typed, directed links between two nodes), the **sources** they were read from and the **open
questions** the documents could not answer. It is a working format for drafting and reviewing a
model in Git. It is not a standard and not a master data system.

Where the vocabulary comes from: equipment class versus equipment and the role-based hierarchy
from ISA-95, the taxonomy levels and failure coding from ISO 14224 (the asset register and FMECA
already use them), and the nodes-and-edges shape of a property graph.

## Top level

```json
{
  "meta": { "format": "plant-model/0.1", "title": "…", "scope": "…", "status": "draft" },
  "sources": [],
  "nodes": [],
  "relationships": [],
  "open_questions": []
}
```

## Sources

Every file the model was read from, or points to.

| Field | Meaning |
| --- | --- |
| `id` | Short name used in evidence, e.g. `asset-register` |
| `path` | Path in this folder |
| `title` | Document title or what the file is, with revision if it has one |
| `role` | `master`: the model is built from it. `records`: transactions the model points to (work orders, samples, logs) |
| `joins` | Only for `records`: which column matches which node property, e.g. `{"column": "functional_location", "matches": "FunctionalLocation.id"}` |

## Evidence

Used on every node and every relationship, at least once.

```json
{ "source": "om-manual", "where": "section 4.4", "quote": "Element B is wired to the CH monitoring PLC." }
```

- `where`: for a CSV the row's key (`functional_location=CCD-U1-BRG-TGB`), for a document the
  section, for a drawing the sheet and what on it: the note, the table and its row, or the tag
  (`sheet PID-07 (1 of 2), row Ux-TI-304`).
- `quote`: at most 25 words, copied exactly. The checker looks for it in the source file. For a
  PDF that is the text `read_pdf.py` prints: line breaks and repeated spaces don't count, so a
  quote may run over a line break or over neighbouring cells of one table row.

## Nodes

| Field | Meaning |
| --- | --- |
| `id` | The site's own identifier. Unique in the file |
| `type` | One of the node types below |
| `name` | Short description, as the source gives it |
| `properties` | Facts about the node, copied from the source (level, serial, criticality, unit, interval …) |
| `minted_id` | `true` when the id was built by the agent because the sources give none |
| `evidence` | List of evidence |
| `review` | `proposed`, `accepted` or `rejected`. Agents only ever write `proposed` |

| Node type | What | Id |
| --- | --- | --- |
| `FunctionalLocation` | A place in the plant hierarchy: plant, unit, subunit, maintainable item | Functional location, `CCD-U1-BRG-TGB` |
| `EquipmentClass` | A kind of equipment that several locations share | `class/turbine-guide-bearing` |
| `Sensor` | A physical measuring element | Instrument tag from the P&IDs, with the unit filled in: `U1-TE-341B`. Minted from the location only when it has none: `CCD-U1-BRG-TGB/TE-OIL` |
| `Signal` | A published data point | The topic |
| `FailureMode` | A FMECA row | `FM-01` |
| `MaintenanceTask` | A PM plan row | `PM-OIL-BRG` |

## Relationships

| Field | Meaning |
| --- | --- |
| `type`, `from`, `to` | One of the types below, and two node ids. The three together are unique |
| `basis` | `stated` or `derived` (see the ground rules) |
| `reasoning` | One sentence. Required when `basis` is `derived` |
| `properties` | Optional, e.g. `{"kind": "cooling"}` on `depends_on` |
| `evidence` | List of evidence |
| `review` | As for nodes |

| Type | From → to | Reads as |
| --- | --- | --- |
| `part_of` | FunctionalLocation → FunctionalLocation | sits under, in the asset hierarchy |
| `instance_of` | FunctionalLocation → EquipmentClass | is one of this kind |
| `depends_on` | FunctionalLocation → FunctionalLocation | needs it to work (`kind`: cooling, lubrication, power, control) |
| `measures` | Sensor → FunctionalLocation | measures something at |
| `wired_via` | Sensor → FunctionalLocation | is wired through (junction box, cabinet) |
| `read_by` | Sensor → FunctionalLocation | is read by (controller, PLC) |
| `published_as` | Sensor → Signal | its value is published as |
| `describes` | Signal → FunctionalLocation | a signal with no single sensor behind it (state, setpoint, calculated value) |
| `affects` | FailureMode → EquipmentClass | can happen to |
| `detected_by` | FailureMode → Signal | shows up in |
| `addresses` | MaintenanceTask → FailureMode | is done to prevent or detect |
| `applies_to` | MaintenanceTask → FunctionalLocation | is carried out at |

## Open questions

```json
{
  "id": "Q-001",
  "about": ["CCD-U1-CW-TB"],
  "question": "…",
  "why": "…",
  "ask": "Who could answer: a role, not a name",
  "evidence": []
}
```

## Sort order and layout

Two-space indent, UTF-8, one field per line. `sources` and `open_questions` by `id`; `nodes` by
`type`, then `id`; `relationships` by `type`, then `from`, then `to`. A stable order is what makes
a comparison of two versions of this file readable.

## Checking

```bash
python3 model/check_model.py model/model.json --library .
```

The checker fails on: an unknown type, a relationship whose ends don't exist or have the wrong
type, a missing citation, a derived relationship without reasoning, a duplicate, a wrong sort
order, a quote that is not in the cited source, and a quote from a PDF it cannot read.

## Reading PDFs

```bash
python3 model/read_pdf.py library/drwpa/drawings/<file>.pdf --page 4     # one sheet
python3 model/read_pdf.py library/supplier/<file>.pdf --grep "Element B" # lines with their page
```

`read_pdf.py` (standard library only) prints the text of a PDF page by page, and the checker reads
PDFs through it. It reads text drawn with the standard fonts, which is what the library's PDFs
are; it says so when it cannot read a file (a scan, an embedded font, an encrypted file).
