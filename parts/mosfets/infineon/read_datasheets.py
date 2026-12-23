#!/usr/bin/env python3
"""Pinout and gate voltages out of Infineon MOSFET datasheets. No network, no AI.

    pip install pymupdf opencv-python-headless      (and tesseract, for symbols that are pictures)
    python parts/mosfets/infineon/read_datasheets.py *.pdf
"""
import csv, io, re, subprocess, sys
import cv2
import numpy as np
import pymupdf

DASH = re.compile("[\u00ad\u2010-\u2015\u2212]")
NUM = r"-?\d+(?:\.\d+)?"
ROLE = {"gate": "G", "drain": "D", "source": "S"}


def ocr(page, psm, dpi=300, clip=None, wipe=True):
    """Words of a page picture in the shape of page.get_text("words")."""
    shot = page.get_pixmap(clip=clip, dpi=dpi, colorspace="gray")
    im = np.frombuffer(shot.samples, np.uint8).reshape(shot.height, shot.stride)[:, :shot.width].copy()
    dark = (im < 170).astype(np.uint8)                      # table rules would be read as letters: wipe them
    for size in ((dpi // 5, 1), (1, dpi // 5)) if wipe else ():
        rule = cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones(size[::-1], np.uint8))
        im[cv2.dilate(rule, np.ones((3, 3), np.uint8)) > 0] = 255
    png = cv2.imencode(".png", im)[1].tobytes()
    r = subprocess.run(["tesseract", "-", "-", "--dpi", str(dpi), "--psm", str(psm), "tsv"], input=png,
                       capture_output=True)
    out, k = [], 72 / dpi
    for q in csv.DictReader(io.StringIO(r.stdout.decode()), delimiter="\t", quoting=csv.QUOTE_NONE):
        if q["text"] and q["text"].strip() and float(q["conf"]) > 0:
            x, y, w, h = (int(q[n]) for n in ("left", "top", "width", "height"))
            q["text"] = re.sub(r"^pin[tIl|]$", "Pin1", q["text"], flags=re.I)
            out.append((x * k, y * k, (x + w) * k, (y + h) * k, q["text"],
                        (q["block_num"], q["par_num"]), q["line_num"]))
    return out


def readable(page):
    """False for scans and for fonts whose letters come out as nonsense."""
    return len(re.findall(r"voltage|source|drain|current|package|power", page.get_text(), re.I)) >= 2


def rows(words, slack=3.5):
    """Text rows of a page: words at the same height, left to right."""
    out = []
    for w in sorted(words, key=lambda w: ((w[1] + w[3]) / 2, w[0])):
        mid = (w[1] + w[3]) / 2
        if out and abs(out[-1][0] - mid) < slack:
            out[-1][1].append(w)
        else:
            out.append([mid, [w]])
    return [DASH.sub("-", " ".join(w[4] for w in sorted(r, key=lambda w: w[0]))) for _, r in out]


def numbers(text):
    """The values of a row, without those in conditions such as VDS=VGS, ID=-250 uA."""
    text = re.sub(r"=\s*" + NUM + r"\s*\S*", " ", text)
    return [float(x) for x in re.findall(r"(?<![\w.(])" + NUM + r"(?![\w.)])", text)]


def gate(doc, dpi=300, slack=3.5):
    """(VGS values, VGS(th) values, how, crops to look at when it was OCR)"""
    vgs, vth, look = [], [], []
    scan = not readable(doc[0])
    for page in list(doc)[:5 if scan else 7]:
        for r in rows(ocr(page, 6, dpi) if scan else page.get_text("words"), slack):
            if re.search(r"gate[ -]*source voltage", r, re.I) and not re.search("dynamic|transient|AC", r):
                tail = re.split("voltage", r, maxsplit=1, flags=re.I)[1]
                both = re.search(r"[±]\s*(\d+)", tail) or (scan and re.search(r"(?<![\w.])[+#t]\s?(\d+)\b", tail))
                n = [-float(both[1]), float(both[1])] if both else numbers(tail)
                if len(n) == 2:
                    vgs.append(tuple(n))
                    look.append(page.number)
            elif re.search(r"gate threshold voltage", r, re.I) and not re.search("Typ\\.|Diagram", r):
                n = numbers(re.split("voltage", r, maxsplit=1, flags=re.I)[1])
                if len(n) in (2, 3):
                    vth.append((n[0], n[1] if len(n) == 3 else None, n[-1]))
                    look.append(page.number)
    if not scan and not (vgs and vth) and slack < 5:        # a footnote mark can shift a row
        return gate(doc, dpi, 5.5)
    if scan and not (vgs and vth and all(map(plausible, vth))) and dpi < 600:
        return gate(doc, dpi + 100)
    return vgs, [v for v in vth if plausible(v)], "OCR" if scan else "text", look


def plausible(v):
    """min, typ, max in order, one sign, up to 6 V: a lost minus sign or decimal point fails this."""
    v = [x for x in v if x is not None]
    return (v == sorted(v) or v == sorted(v)[::-1]) and v[0] * v[-1] > 0 and max(map(abs, v)) <= 6


def expand(t):
    pins = [str(i) for a, b in re.findall(r"(\d+)(?:\s*-\s*(\d+))?", t) for i in range(int(a), int(b or a) + 1)]
    return pins + (["tab"] if re.search("tab", t, re.I) else [])


def pins_from_labels(lines):
    """lines = (x0, y0, x1, y1, text): 'Gate' with 'Pin 1' behind or below it."""
    out = {}
    for l in lines:
        m = re.match(r"(gate|drain|source)\b[ ,:]*(.*)$", l[4].strip(), re.I)
        if not m:
            continue
        h = l[3] - l[1]
        near = lambda k: min(k[2], l[2]) - max(k[0], l[0]) > -0.5 * h       # noqa: E731
        t = m[2] if re.match(r"(pin|tab)", m[2], re.I) else next(
            (k[4] for k in sorted(lines, key=lambda k: k[1])
             if 0 < k[1] - l[1] < 1.7 * h and near(k) and re.match(r"\s*(pin|tab)", k[4], re.I)), "")
        if t.rstrip().endswith(","):                        # "pin 1,2," goes on in the next line with "5,6"
            up = next((k for k in lines if k[4].strip() == t.strip() and 0 < k[1] - l[1] < 1.7 * h), l)
            t += next((k[4] for k in lines if 0 < k[1] - up[1] < 1.7 * h and re.fullmatch(r"[\s\d,-]+", k[4])
                       and min(k[2], up[2]) - max(k[0], up[0]) > -2 * h), "")
            if t.rstrip().endswith(","):
                continue
        driver = any(0 < l[1] - k[1] < 1.7 * h and near(k) and re.fullmatch(r"\s*(driver|kelvin)\s*", k[4], re.I)
                     for k in lines)
        for p in expand(t.split("*")[0]):
            out.setdefault(p, set()).add("KS" if driver else ROLE[m[1].lower()])
    return out


def pins_from_words(words):
    group = {}
    for w in words:
        group.setdefault(w[5:7], []).append(w)
    lines = []
    for g in group.values():                                # a wide gap starts a new label
        g.sort(key=lambda w: w[0])
        part = [g[0]]
        for w in g[1:]:
            if w[0] - part[-1][2] > 12:
                lines.append(part)
                part = []
            part.append(w)
        lines.append(part)
    lines = [(min(w[0] for w in g), min(w[1] for w in g), max(w[2] for w in g), max(w[3] for w in g),
              DASH.sub("-", " ".join(w[4] for w in g))) for g in lines]
    out = pins_from_labels(lines)
    if complete(out):
        return out
    out = {}
    for a in words:                                         # "S 1" on the left, "8 D" on the right
        for b in words:
            if a[4] in ("S", "D", "G") and b[4].isdigit() and abs(a[1] - b[1]) < 2 \
                    and 0 < max(b[0] - a[2], a[0] - b[2]) < 8:
                out.setdefault(b[4], set()).add(a[4])
    if complete(out):
        return out
    out, R = {}, rows(words)
    for i, a in enumerate(R):                               # table: Pin 1 | Pin 2/4 | Pin 3 over G | D | S
        head = re.findall(r"pin\s*(\d(?:\s*/\s*\d)?)", a, re.I)
        below = next((m for b in R[i + 1:i + 4] if (m := re.search(r"((?:\b[GDS]\s+){2}[GDS])\s*$", b))), None)
        if len(head) == 3 and below:
            for h, f in zip(head, below[1].split()):
                for p in re.findall(r"\d", h):
                    out.setdefault(p, set()).add(f)
    return out if complete(out) else {}


def pins(page):
    """({pin: role}, how it was read)"""
    top = [w for w in page.get_text("words")]
    if readable(page) and (out := pins_from_words(top)):
        return out, "text"
    for im in page.get_image_info():                        # the symbol is a picture
        x0, y0, x1, y1 = im["bbox"]
        if 40 < x1 - x0 < 260 and 40 < y1 - y0 < 260:
            for wipe in (False, True):
                if out := pins_from_words(ocr(page, 11, 600, im["bbox"], wipe)):
                    return out, "OCR"
    r = page.rect
    for box in ((0.5, 0.1, 1, 0.65), (0.5, 0.35, 1, 0.65), (0.6, 0.4, 0.95, 0.6)):
        clip = pymupdf.Rect(r.width * box[0], r.height * box[1], r.width * box[2], r.height * box[3])
        for dpi, wipe in ((300, False), (300, True), (450, False), (450, True)):
            if out := pins_from_words(ocr(page, 11, dpi, clip, wipe)):
                return out, "OCR"
    return {}, "not found"


def complete(p):
    """All of G, D and S found, no pin has two functions, and the numbers make sense."""
    n = sorted(int(k) for k in p if k.isdigit())
    return {"G", "D", "S"} <= {r for v in p.values() for r in v} and all(len(v) == 1 for v in p.values()) \
        and n[:1] == [1] and n[-1] <= 2 * len(n) + 1        # "pin 1" read as "pin 14" fails this


def main():
    print("file|pinout|read by|VGS min,max|VGS(th) min,typ,max|read by")
    for f in sys.argv[1:]:
        doc = pymupdf.open(f)
        p, how = pins(doc[0])
        if not p and len(doc) > 1 and readable(doc[1]):     # page 1 can be a cover
            p, how = pins(doc[1])
        vgs, vth, by, _ = gate(doc)
        one = lambda v: ",".join("-" if x is None else f"{x:g}" for x in v[0]) if len(set(v)) == 1 else f"CHECK {v}"  # noqa: E731
        order = sorted(p, key=lambda k: (k == "tab", int(k) if k.isdigit() else 0))
        print(f"{f.split('/')[-1]}|{' '.join(f'{k}:{min(p[k])}' for k in order)}|{how}|{one(vgs)}|{one(vth)}|{by}")


if __name__ == "__main__":
    main()
