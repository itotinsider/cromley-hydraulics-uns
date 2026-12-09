#!/usr/bin/env python3
"""Read the text of a PDF from the document library. Standard library only.

    python3 model/read_pdf.py library/drwpa/drawings/<file>.pdf            # every page
    python3 model/read_pdf.py library/drwpa/drawings/<file>.pdf --page 4   # one page (a drawing sheet)
    python3 model/read_pdf.py library/supplier/<file>.pdf --grep "Element B"

The checker (check_model.py) looks every quote up in exactly this text, so a quote copied from
this output is a quote the checker finds. Line breaks and repeated spaces don't matter: both sides
are reduced to single spaces before they are compared.

It reads what the library's PDFs are made of: text drawn with the standard fonts (WinAnsi), in
page content streams that are plain, Flate or ASCII85 + Flate. It does not read scanned pages,
embedded (subset) fonts or encrypted files; for those it raises CannotRead and says why.

On a drawing, the text comes out in the order it was drawn: a table row by row and cell by cell,
labels one per line. What a line on the drawing connects is not in the text: look at the sheet.
"""
import argparse
import base64
import re
import sys
import zlib

OBJ = re.compile(rb"(\d+)\s+(\d+)\s+obj\b(.*?)\bendobj", re.S)
REF = re.compile(rb"(\d+)\s+\d+\s+R")
WHITE = b" \t\r\n\x0c\x00"
DELIM = b"()<>[]{}/%"
ESCAPES = {ord("n"): b"\n", ord("r"): b"\r", ord("t"): b"\t", ord("b"): b"\b", ord("f"): b"\f",
           ord("("): b"(", ord(")"): b")", ord("\\"): b"\\"}
SHOW = {b"Tj", b"'", b'"', b"TJ"}                 # operators that draw text
MOVE = {b"Td", b"TD", b"Tm", b"T*", b"ET", b"'", b'"'}   # operators that start a new line


class CannotRead(Exception):
    pass


def _objects(data):
    if b"/Encrypt" in data[-4096:]:
        raise CannotRead("the file is encrypted")
    objs = {}
    for m in OBJ.finditer(data):
        objs[int(m.group(1))] = m.group(3)     # a later copy of an object replaces the earlier one
    if not objs:
        raise CannotRead("no PDF objects found")
    return objs


def _dict_part(body):
    return body.split(b"stream", 1)[0]


def _stream(body):
    """The decoded bytes of a stream object."""
    head, _, rest = body.partition(b"stream")
    raw = rest.lstrip(b"\r").removeprefix(b"\n")
    end = raw.rfind(b"endstream")
    raw = raw[:end] if end >= 0 else raw
    m = re.search(rb"/Filter\s*(\[[^\]]*\]|/\w+)", head)
    for name in re.findall(rb"/(\w+)", m.group(1)) if m else []:
        if name in (b"ASCII85Decode", b"A85"):
            raw = raw.strip()
            raw = raw[2:] if raw.startswith(b"<~") else raw
            raw = raw[:-2] if raw.endswith(b"~>") else raw
            raw = base64.a85decode(raw)
        elif name in (b"FlateDecode", b"Fl"):
            raw = zlib.decompress(raw.strip(b"\r\n") if raw[:1] not in (b"x",) else raw)
        else:
            raise CannotRead(f"stream filter {name.decode()} is not supported")
    return raw


def _page_ids(objs, data):
    roots = re.findall(rb"/Root\s+(\d+)\s+\d+\s+R", data)
    if not roots or int(roots[-1]) not in objs:
        raise CannotRead("no document catalog (the file may use object streams)")
    m = re.search(rb"/Pages\s+(\d+)\s+\d+\s+R", objs[int(roots[-1])])
    if not m:
        raise CannotRead("the catalog has no page tree")
    pages, todo, seen = [], [int(m.group(1))], set()
    while todo:
        oid = todo.pop(0)
        if oid in seen or oid not in objs:
            continue
        seen.add(oid)
        head = _dict_part(objs[oid])
        kids = re.search(rb"/Kids\s*\[(.*?)\]", head, re.S)
        if kids:
            todo = [int(k) for k in REF.findall(kids.group(1))] + todo
        elif re.search(rb"/Type\s*/Page\b", head):
            pages.append(oid)
    return pages


def _contents(objs, page_id):
    head = _dict_part(objs[page_id])
    m = re.search(rb"/Contents\s*(\[[^\]]*\]|\d+\s+\d+\s+R)", head)
    if not m:
        return b""
    out = []
    for ref in REF.findall(m.group(1)):
        body = objs.get(int(ref), b"")
        if b"stream" not in body:                      # an indirect array of content streams
            out += [_stream(objs[int(r)]) for r in REF.findall(body) if int(r) in objs]
        else:
            out.append(_stream(body))
    return b"\n".join(out)


def _literal(s, i):
    """A (literal string) starting at s[i] == '('. Returns (bytes, index after it)."""
    out, depth, i = bytearray(), 1, i + 1
    while i < len(s):
        c = s[i]
        if c == 0x5C:                                   # backslash
            i += 1
            c = s[i] if i < len(s) else 0
            if c in ESCAPES:
                out += ESCAPES[c]
            elif 0x30 <= c <= 0x37:                     # up to three octal digits
                j = i
                while j < len(s) and j < i + 3 and 0x30 <= s[j] <= 0x37:
                    j += 1
                out.append(int(s[i:j], 8) & 0xFF)
                i = j - 1
            elif c in (0x0A, 0x0D):                     # line continuation
                if c == 0x0D and s[i + 1:i + 2] == b"\n":
                    i += 1
            else:
                out.append(c)
        elif c == 0x28:
            depth += 1
            out.append(c)
        elif c == 0x29:
            depth -= 1
            if depth == 0:
                return bytes(out), i + 1
            out.append(c)
        else:
            out.append(c)
        i += 1
    return bytes(out), i


def _page_text(stream):
    """Text of one content stream: text shown without a move in between is joined as it is,
    every move of the text position starts a new line."""
    out, strings, in_array, i, n = [], [], False, 0, len(stream)
    hex_text = False
    while i < n:
        c = stream[i]
        if c in WHITE:
            i += 1
        elif c == 0x25:                                 # % comment
            while i < n and stream[i] not in (0x0A, 0x0D):
                i += 1
        elif c == 0x28:
            text, i = _literal(stream, i)
            strings.append(text.decode("cp1252", errors="replace"))
        elif c == 0x3C and stream[i + 1:i + 2] != b"<":  # <hex string>: an embedded font
            j = stream.find(b">", i)
            hex_text = hex_text or j > i + 1
            i = (j if j >= 0 else n) + 1
        elif c == 0x5B:
            in_array, i = True, i + 1
        elif c == 0x5D:
            in_array, i = False, i + 1
        elif c in DELIM:
            if c == 0x2F:                               # /Name
                i += 1
                while i < n and stream[i] not in WHITE and stream[i] not in DELIM:
                    i += 1
            else:
                i += 1
        else:
            j = i
            while j < n and stream[j] not in WHITE and stream[j] not in DELIM:
                j += 1
            token = stream[i:j]
            i = j
            if in_array:
                # a number inside a TJ array is kerning; a large gap stands for a space
                try:
                    if float(token) < -200:
                        strings.append(" ")
                except ValueError:
                    pass
                continue
            if token in MOVE:
                out.append("\n")
            if token in SHOW:
                out.append("".join(strings))
            if token and not token[:1].isdigit() and token[:1] not in (b"-", b".", b"+"):
                strings = []                            # operands belong to one operator
    text = "".join(out).replace("\x7f", "•")
    text = "\n".join(line.strip() for line in text.splitlines())
    text = re.sub(r"\n{2,}", "\n", text).strip()
    if hex_text and not text:
        raise CannotRead("the text uses an embedded font (hex strings), which this reader does not decode")
    return text


def read_pages(path):
    """The text of every page of the PDF at `path`, as a list of strings."""
    with open(path, "rb") as f:
        data = f.read()
    if not data.startswith(b"%PDF"):
        raise CannotRead("not a PDF file")
    objs = _objects(data)
    pages = [_page_text(_contents(objs, pid)) for pid in _page_ids(objs, data)]
    if not pages:
        raise CannotRead("no pages found")
    if not any(pages):
        raise CannotRead("no text found (scanned pages or an unsupported font)")
    return pages


def read_text(path):
    """The text of the whole PDF, pages separated by a form feed."""
    return "\f".join(read_pages(path))


def main():
    ap = argparse.ArgumentParser(description="Print the text of a PDF, page by page.")
    ap.add_argument("pdf")
    ap.add_argument("--page", type=int, help="only this page (1 = first)")
    ap.add_argument("--grep", help="only lines that contain this text (case-insensitive), with their page")
    args = ap.parse_args()
    try:
        pages = read_pages(args.pdf)
    except (CannotRead, OSError, zlib.error, ValueError) as e:
        print(f"cannot read {args.pdf}: {e}", file=sys.stderr)
        return 1
    if args.page and not 1 <= args.page <= len(pages):
        print(f"{args.pdf} has {len(pages)} pages", file=sys.stderr)
        return 1
    for no, text in enumerate(pages, 1):
        if args.page and no != args.page:
            continue
        if args.grep:
            for line in text.splitlines():
                if args.grep.lower() in line.lower():
                    print(f"p{no}: {line}")
        else:
            print(f"=== page {no} of {len(pages)} ===")
            print(text)
            print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
