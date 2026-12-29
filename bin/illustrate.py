#!/usr/bin/env python3
"""Make the illustrated (GitHub Pages) copy of a plain-text essay.

    bin/illustrate.py Trinity/illustrations.toml          # update and write
    bin/illustrate.py --check Trinity/illustrations.toml  # exit 1 if stale

The data file names the plain essay (`source`), the illustrated copy to write
(`output`), and one [[figure]] table per picture. Each figure is placed by its
`anchor`, a phrase copied from the essay: the figure goes after the paragraph
containing it (or before, with where = "before"). Line breaks and runs of
spaces don't matter, so re-wrapping the essay in vim doesn't move anything.

`line` is the essay line the figure follows. The script keeps it up to date:
on every run it re-finds each anchor and rewrites `line` in the data file,
leaving everything else there (comments included) alone. To add a figure you
may give just a `line`: the script then copies the start of that paragraph
into a new `anchor`.

A figure with omit = true stays in the data file, its line still kept up to
date, but is left out of the illustrated copy (and only warned about if its
anchor goes missing): a way to set a picture aside for later.

The plain essay is never written to. The run fails, naming the figure, if an
anchor is missing or matches more than one paragraph, or would put a figure
in the header, the bibliography or the footnotes: fix the data file then.

The essay must start either with YAML front matter (title, author) or with
"# Title", a blank line, and a one-paragraph byline. Either is copied unchanged
(bin/build_pages.sh turns it into the page header).
With decorated_words = true in [front], the first word of the essay and of
each section is drawn as an inline SVG in the manner of the Book of Kells (see
kells_word below). The [front] settings (css, colophon) go to a YAML file
named like the output (e.g. TrinitarianMeditationIllustrated.yaml), which
bin/build_pages.sh hands to pandoc; kept out of the markdown, they don't
clutter GitHub's view of it.
"""

import html
import math
import random
import re
import sys
import tomllib
from collections import namedtuple
from dataclasses import dataclass
from pathlib import Path

LAYOUTS = ("wide", "center", "left", "right")
ANCHOR_WORDS = 10  # words copied into a new anchor (more if not unique)
MAX_WIDTH = 66  # no picture wider than this share of the text column (diagrams excepted)


def die(msg):
    sys.exit(f"illustrate: {msg}")


def norm(s):
    return " ".join(s.split())


# --- reading the essay -------------------------------------------------------

def paragraphs(lines):
    """Blocks of consecutive non-blank lines, as (first, last) 1-based lines."""
    blocks, start = [], None
    for i, line in enumerate(lines + [""], 1):
        if line.strip() and start is None:
            start = i
        elif not line.strip() and start is not None:
            blocks.append((start, i - 1))
            start = None
    return blocks


def body_limits(lines, blocks, stop_heading):
    """First and last lines a figure may sit beside: after the header and
    before the stop heading (e.g. Bibliography) or the first footnote."""
    if lines and lines[0].strip() == "---":  # YAML front matter holds title and author
        end = next((i for i, line in enumerate(lines[1:], 2) if line.strip() == "---"), None)
        if end is None:
            die("the essay's YAML front matter has no closing ---")
        first = next((b[0] for b in blocks if b[0] > end), len(lines) + 1)
    elif len(blocks) >= 2 and lines[0].startswith("# "):
        first = blocks[2][0] if len(blocks) > 2 else len(lines) + 1
    else:
        die('the essay must begin with YAML front matter, or with "# Title", '
            'a blank line, and the byline')
    last = len(lines)
    stop = re.compile(r"^#{1,6}\s+" + re.escape(stop_heading) + r"\s*$") if stop_heading else None
    for i, line in enumerate(lines, 1):
        if i >= first and ((stop and stop.match(line)) or re.match(r"^\[\^[^\]]+\]:", line)):
            last = i - 1
            break
    return first, last


def placeable(lines, block):
    """True for an ordinary paragraph (not a heading, quote, note, comment...)."""
    text = lines[block[0] - 1]
    return not re.match(r"^(#|>|\[\^|<!--|<|\||```|~~~|\s{4})", text)


def block_text(lines, block):
    return norm(" ".join(lines[block[0] - 1:block[1]]))


@dataclass
class Essay:
    """The plain essay. Blocks are paragraphs as (first, last) line numbers;
    figures may go beside the body blocks, which lie between lines first and
    last."""
    lines: list
    blocks: list
    first: int
    last: int
    body_blocks: list
    texts: dict  # each body block's text, its whitespace normalized


def read_essay(path, stop_heading):
    lines = path.read_text().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    blocks = paragraphs(lines)
    first, last = body_limits(lines, blocks, stop_heading)
    body = [b for b in blocks
            if b[0] >= first and b[1] <= last and placeable(lines, b)]
    texts = {b: block_text(lines, b) for b in body}
    return Essay(lines, blocks, first, last, body, texts)


# --- the data file -----------------------------------------------------------

def figure_chunks(text):
    """Split the data file's text at each [[figure]] header line."""
    parts = re.split(r"(?m)^(?=\[\[figure\]\]\s*$)", text)
    return parts[0], parts[1:]


def toml_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def set_key(chunk, key, value, after=None):
    """Replace `key = ...` in a figure chunk, or add it (after `after`)."""
    pat = re.compile(rf"(?m)^{key}\s*=.*$")
    new = f"{key} = {value}"
    if pat.search(chunk):
        return pat.sub(lambda m: new, chunk, count=1)
    anchor_at = re.search(rf"(?m)^{after}\s*=.*$", chunk) if after else None
    if anchor_at:
        pos = anchor_at.end()
        return chunk[:pos] + "\n" + new + chunk[pos:]
    head = chunk.index("\n") + 1
    return chunk[:head] + new + "\n" + chunk[head:]


@dataclass
class Job:
    """The data file: its path and settings, and its text split into the head
    and one chunk per figure (place_figures updates the chunks)."""
    data_path: Path
    data: dict
    head: str
    chunks: list

    @property
    def base(self):  # the data file's paths are relative to its folder
        return self.data_path.parent

    @property
    def front(self):
        return self.data.get("front", {})

    @property
    def figs(self):
        return self.data.get("figure", [])

    @property
    def out_path(self):
        return self.base / self.data["output"]

    @property
    def meta_path(self):
        return self.out_path.with_suffix(".yaml")

    def new_text(self):
        return self.head + "".join(self.chunks)


def load_job(data_path):
    data_text = data_path.read_text()
    try:
        data = tomllib.loads(data_text)
    except tomllib.TOMLDecodeError as e:
        die(f"{data_path}: {e}")
    head, chunks = figure_chunks(data_text)
    return Job(data_path, data, head, chunks)


# --- images ------------------------------------------------------------------

JPEG_FRAMES = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
               0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}  # start-of-frame markers
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _uint(data, i, j):
    return int.from_bytes(data[i:j], "big")


def _svg_size(data):
    """(width, height) from an SVG's viewBox, or its width and height; or None."""
    m = re.search(rb'viewBox="\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)', data)
    if m:
        return round(float(m[1])), round(float(m[2]))
    w = re.search(rb'<svg[^>]*\swidth="([\d.]+)', data)
    h = re.search(rb'<svg[^>]*\sheight="([\d.]+)', data)
    if w and h:
        return round(float(w[1])), round(float(h[1]))
    return None


def _jpeg_size(data):
    """(width, height) from a JPEG's start-of-frame segment, or None."""
    i = 2
    while i + 9 < len(data) and data[i] == 0xFF:
        marker = data[i + 1]
        if marker == 0xFF:  # padding
            i += 1
        elif marker == 0xD8 or 0xD0 <= marker <= 0xD7:  # markers with no length
            i += 2
        elif marker in JPEG_FRAMES:
            return _uint(data, i + 7, i + 9), _uint(data, i + 5, i + 7)
        else:
            i += 2 + _uint(data, i + 2, i + 4)
    return None


def image_size(path):
    """(width, height) of a .jpg, .png or .svg image, in pixels or SVG units."""
    data = path.read_bytes()
    if path.suffix.lower() == ".svg":
        size = _svg_size(data)
        if not size:
            die(f"can't read the size of {path}")
        return size
    size = _jpeg_size(data) if data[:2] == b"\xff\xd8" else None
    if not size and data[:8] == PNG_SIGNATURE:
        size = _uint(data, 16, 20), _uint(data, 20, 24)
    if not size:
        die(f"can't read the size of {path} (use .jpg, .png or .svg)")
    return size


def figure_html(fig, size, eager):
    w, h = size
    classes = (["illustration", fig["layout"]] + (["diagram"] if fig.get("diagram") else [])
               + (["portrait"] if h > 1.25 * w else []))  # tall: floated narrower
    attrs = (f'src="{html.escape(fig["file"])}" alt="{html.escape(norm(fig["alt"]))}" '
             f'width="{w}" height="{h}"' + ("" if eager else ' loading="lazy"'))
    caption = norm(fig["caption"])
    if fig.get("credit"):
        caption += f' <span class="credit">{norm(fig["credit"])}</span>'
    style = f' style="--fig-width: {fig["width"]}"' if fig.get("width") else ""
    return [f'<figure class="{" ".join(classes)}"{style}>',
            f'<a href="{html.escape(fig["file"])}"><img {attrs}></a>', "<figcaption>", "",
            caption, "", "</figcaption>", "</figure>"]


# --- Book of Kells opening words ---------------------------------------------
#
# The first word of the essay and of each section is drawn as an inline SVG in
# the manner of an insular manuscript: a great first letter filled with gold
# interlace, the rest of the word in coloured display capitals, a halo of red
# dots (as in the Lindisfarne Gospels), and a few beasts — a serpent, a bird, a
# monkey — with a triquetra, the Celtic Trinity knot. The letters are set in
# the page's Uncial Antiqua; the advance widths and bounding boxes below are
# that font's (in units of 1/2048 em), so the drawing needs no font at build
# time. The word itself stays in the text for screen readers and copying.

UNCIAL = {  # letter: (xMin, xMax, yMax)
    "A": (-4, 1741, 1452), "B": (68, 1509, 1434), "C": (98, 1417, 1438),
    "D": (90, 1731, 2019), "E": (98, 1417, 1438), "F": (68, 1335, 1434),
    "G": (98, 1659, 1438), "H": (68, 1726, 1841), "I": (80, 750, 1434),
    "J": (-57, 737, 1434), "K": (68, 1700, 1841), "L": (68, 1288, 1841),
    "M": (102, 2519, 1470), "N": (82, 1608, 1434), "O": (96, 1665, 1454),
    "P": (68, 1616, 1434), "Q": (100, 1649, 1434), "R": (80, 1567, 1434),
    "S": (104, 1362, 1458), "T": (2, 1470, 1434), "U": (94, 1753, 1499),
    "V": (-68, 1622, 1434), "W": (-63, 2257, 1434), "X": (-10, 1548, 1466),
    "Y": (-78, 1530, 1434), "Z": (59, 1374, 1434),
}
INK, GOLD, PALE, RED = "#1c120a", "#d4a537", "#f3d98a", "#b1321f"
COLOURS = ["#26457a", "#3f6f52", "#a3301f", "#7a3f8a"]  # lapis, verdigris, vermilion, purple
BEASTS = [("serpent", "bird", "knot"), ("monkey", "bird"), ("serpent", "monkey"),
          ("bird", "serpent", "knot"), ("monkey", "bird", "knot")]
BIG, SMALL = 150 / 2048, 74 / 2048  # scale of the great letter and of the rest
TOP_PAD, LEFT_PAD = 64, 26  # room above the letters (for beasts) and to the left
BASE = TOP_PAD + 1434 * BIG  # the baseline
# a letter as drawn: its character and scale, where its text is set (tx), and
# its ink's left edge, width and top
Glyph = namedtuple("Glyph", "char scale tx x width top")


def _f(x):
    return f"{x:.1f}".rstrip("0").rstrip(".")


def _interlace(pid):
    """A 40-unit tile of gold plait on black, the strands passing alternately
    over and under one another."""
    t = 40
    strands = [((0, 0), (t, t)), ((t, 0), (0, t)), ((t / 2, 0), (t, t / 2)),
               ((0, t / 2), (t / 2, t)), ((t / 2, 0), (0, t / 2)), ((t, t / 2), (t / 2, t))]
    out = [f'<pattern id="{pid}" width="{t}" height="{t}" patternUnits="userSpaceOnUse">',
           f'<rect width="{t}" height="{t}" fill="{INK}"/>']

    def band(a, b):
        return (f'<path d="M{_f(a[0])},{_f(a[1])}L{_f(b[0])},{_f(b[1])}" stroke="{INK}" stroke-width="9"/>'
                f'<path d="M{_f(a[0])},{_f(a[1])}L{_f(b[0])},{_f(b[1])}" stroke="{GOLD}" stroke-width="5"/>')
    out += [band(a, b) for a, b in strands]
    # at each crossing, redraw a short piece of the strand that passes over
    for cx, cy, down in ((t / 2, t / 2, True), (t / 4, t / 4, False), (3 * t / 4, 3 * t / 4, False),
                         (3 * t / 4, t / 4, True), (t / 4, 3 * t / 4, True)):
        d = 5
        a, b = ((cx - d, cy - d), (cx + d, cy + d)) if down else ((cx + d, cy - d), (cx - d, cy + d))
        out.append(band(a, b).replace('stroke-width="9"', 'stroke-width="9" stroke-linecap="butt"'))
    out.append("</pattern>")
    return "".join(out)


# The beasts are drawn as by a careful hand that is not a trained one: each
# shape is an irregular outline (a smooth curve through hand-placed points,
# each nudged a little at random), its colour laid on in a second pass that
# doesn't quite keep to the line, with a fine ink outline, heavier on the
# shadow side, and short strokes for fur, feathers and scales. The random
# nudges are seeded from the word's place on the page, so every build draws
# the same beasts, but no two of them are drawn quite alike.

def _pt(p):
    return f"{_f(p[0])},{_f(p[1])}"


def _curve(pts, closed=False, corners=()):
    """The Bezier segments of a smooth curve through pts (a Catmull-Rom
    spline); the curve comes to a point at each index in corners."""
    n = len(pts)

    def at(i):
        return pts[i % n] if closed else pts[min(max(i, 0), n - 1)]

    def tangent(i):
        if i % n in corners:
            return (0, 0)
        (ax, ay), (bx, by) = at(i - 1), at(i + 1)
        return ((bx - ax) / 6, (by - ay) / 6)
    segs = []
    for i in range(n if closed else n - 1):
        (px, py), (qx, qy), (sx, sy), (tx, ty) = at(i), at(i + 1), tangent(i), tangent(i + 1)
        segs.append(f"C{_pt((px + sx, py + sy))} {_pt((qx - tx, qy - ty))} {_pt((qx, qy))}")
    return segs


def _by_hand(rng, pts, wobble):
    """pts, each nudged by up to `wobble` in x and y."""
    return [(x + rng.uniform(-wobble, wobble), y + rng.uniform(-wobble, wobble)) for x, y in pts]


def _shape(rng, pts, fill, ink=0.7, wobble=0.3, corners=(), heavy=None, open_end=False):
    """A closed shape: a wash of colour, then its ink outline (left open
    between the last point and the first if open_end), drawn over again more
    heavily between the indices in `heavy` (the shadow side)."""
    wash, line = _by_hand(rng, pts, wobble * 1.6), _by_hand(rng, pts, wobble)
    segs = _curve(line, True, corners)
    outline = "".join(segs[:-1]) if open_end else "".join(segs) + "Z"
    out = [f'<path d="M{_pt(wash[0])}{"".join(_curve(wash, True, corners))}Z" fill="{fill}"/>',
           f'<path d="M{_pt(line[0])}{outline}" fill="none" stroke="{INK}" '
           f'stroke-width="{_f(ink)}" stroke-linejoin="round" stroke-linecap="round"/>']
    if heavy:
        a, b = heavy
        out.append(f'<path d="M{_pt(line[a])}{"".join(segs[a:b])}" fill="none" stroke="{INK}" '
                   f'stroke-width="{_f(ink * 1.5)}" stroke-linecap="round"/>')
    return out


def _strokes(rng, lines, width, colour=INK, wobble=0.15):
    """Short pen strokes (for fur, feathers, scales), each a smooth curve
    through its points; all in one path."""
    d = ""
    for pts in lines:
        pts = _by_hand(rng, pts, wobble)
        d += f"M{_pt(pts[0])}" + "".join(_curve(pts))
    return [f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="{_f(width)}" '
            'stroke-linecap="round" stroke-linejoin="round"/>']


def _dot(x, y, r, colour=INK):
    return f'<circle cx="{_f(x)}" cy="{_f(y)}" r="{_f(r)}" fill="{colour}"/>'


def _ribbon(centre, widths):
    """The outline of a band along the line `centre`, `widths` wide at its
    points: down one side and back up the other."""
    left, right = [], []
    for i, ((x, y), w) in enumerate(zip(centre, widths)):
        (ax, ay), (bx, by) = centre[max(i - 1, 0)], centre[min(i + 1, len(centre) - 1)]
        d = math.hypot(bx - ax, by - ay) or 1
        nx, ny = -(by - ay) / d * w / 2, (bx - ax) / d * w / 2
        left.append((x + nx, y + ny))
        right.append((x - nx, y - ny))
    return left + right[::-1]


def _leaf(base, tip, w):
    """A narrow leaf (or feather) shape from base to tip, w wide; its tip is
    point 3."""
    (bx, by), (tx, ty) = base, tip
    d = math.hypot(tx - bx, ty - by)
    nx, ny = -(ty - by) / d, (tx - bx) / d

    def side(t, k):
        return (bx + (tx - bx) * t + nx * k, by + (ty - by) * t + ny * k)
    return [base, side(0.35, w / 2), side(0.75, w * 0.32), tip, side(0.75, -w * 0.32), side(0.35, -w / 2)]


SNAKE, SNAKE_DARK = "#3f6f52", "#24402f"


def _serpent_line(rng, x0, x1, y):
    """The serpent's spine: the tail curling up at the left, a few uneven
    waves along the foot of the word, the neck rising at the right."""
    n = max(2, round((x1 - x0) / 34))
    cuts = [x0] + [x0 + (x1 - x0) * (k + rng.uniform(-0.12, 0.12)) / n for k in range(1, n)] + [x1]
    pts = [(x0 - 11, y - 14), (x0 - 10, y - 8), (x0 - 6, y - 2.5)]
    for k in range(n):
        a, b, amp = cuts[k], cuts[k + 1], rng.uniform(5, 7.5) * (1 if k % 2 == 0 else -1)
        pts += [(a + (b - a) * t / 5, y + amp * math.sin(math.pi * t / 5)) for t in range(5)]
    return pts + [(x1, y), (x1 + 4, y - 2), (x1 + 7.5, y - 5)]


def _serpent_widths(rng, spine):
    """How thick the serpent is along its spine: a fine tail swelling over
    the first third, then about 7 to the neck."""
    run = [0.0]
    for (ax, ay), (bx, by) in zip(spine, spine[1:]):
        run.append(run[-1] + math.hypot(bx - ax, by - ay))
    widths = [0.5 + 6.3 * min(1, s / (0.35 * run[-1])) ** 0.8 + rng.uniform(-0.25, 0.25) for s in run]
    return widths[:-2] + [6, 5.6]


def _serpent_marks(rng, spine, widths):
    """Scutes across its belly and dark chevrons down its back."""
    belly, back = [], []
    for i in range(3, len(spine) - 2):
        (ax, ay), (bx, by), w = spine[i - 1], spine[i + 1], widths[i]
        d = math.hypot(bx - ax, by - ay) or 1
        ux, uy = (bx - ax) / d, (by - ay) / d
        x, y = spine[i]
        belly.append([(x - uy * w * 0.08, y + ux * w * 0.08), (x - uy * w * 0.44, y + ux * w * 0.44)])
        if i % 2:  # a chevron on the upper half, pointing towards the head
            cx, cy, k = x + uy * w * 0.2, y - ux * w * 0.2, w * 0.2
            back.append([(cx - ux + uy * k, cy - uy - ux * k), (cx + ux * 1.4, cy + uy * 1.4),
                         (cx - ux - uy * k, cy - uy + ux * k)])
    return _strokes(rng, belly, 0.45) + _strokes(rng, back, 0.9, SNAKE_DARK)


def _serpent(rng, x0, x1, y):
    """A serpent along the foot of the word, tail at the left, head raised at
    the right."""
    spine = _serpent_line(rng, x0, x1, y)
    widths = _serpent_widths(rng, spine)
    n = len(spine)
    out = _shape(rng, _ribbon(spine, widths), SNAKE, ink=0.9, wobble=0.25, heavy=(4, n - 2))
    out += _serpent_marks(rng, spine, widths)
    (ax, ay), (bx, by) = spine[-2], spine[-1]
    return "".join(out) + _serpent_head(rng, bx, by, math.degrees(math.atan2(by - ay, bx - ax)))


def _serpent_head(rng, x, y, angle):
    """The serpent's head, its neck at (x, y), pointing at `angle`: a flat
    wedge with a heavy brow, a small eye and a forked tongue."""
    head = [(-2, -2.2), (3, -3.8), (8, -4.1), (11.6, -2.7), (14.2, -0.5), (13.6, 1.3), (9, 2.5), (3, 3), (-2, 2.2)]
    out = [f'<g transform="translate({_f(x)},{_f(y)}) rotate({_f(angle)}) scale(1.3)">']
    out += _strokes(rng, [[(14, 0.4), (17, 0.5)], [(17, 0.5), (19.2, -1)], [(17, 0.5), (19.2, 2)]], 0.5, RED)
    out += _shape(rng, head, SNAKE, ink=0.7, wobble=0.2, corners={4}, heavy=(5, 8), open_end=True)
    out += _strokes(rng, [[(13.8, 0.5), (10.5, 1), (7.4, 0.7)], [(4.5, -3.4), (5.6, -1.6)]], 0.45)
    out += _strokes(rng, [[(7.6, -3.1), (9.6, -3.3), (11.2, -2.5)]], 0.75)
    out += [_dot(9.5, -1.7, 0.75), _dot(12.8, -1.1, 0.3), "</g>"]
    return "".join(out)


BIRD_BODY = [(-11, -14), (-5, -19), (2, -21), (6, -24.5), (6.2, -29), (4, -32.6), (1, -34.4), (-0.8, -35.4),
             (-0.2, -37.4), (2.6, -38.8), (6.5, -37.6), (9.6, -33.5), (10.2, -28.5), (11.4, -23), (13, -17.5),
             (11.5, -11.5), (6, -8), (-1, -7.4), (-6, -9), (-10, -11)]
BIRD_WING = [(10, -19), (5, -21.2), (-2, -20), (-8, -17.5), (-14, -14), (-7, -12.4), (0, -11.4), (6, -12.5),
             (9.5, -15)]
BIRD_TAIL = [((-9, -13), (-27, -17), "#a3301f"), ((-9, -12), (-28, -10), SNAKE), ((-9, -11), (-25, -4), "#a3301f")]


def _bird(rng, x, y):
    """A long-necked bird perched with its feet at (x, y), looking back over
    the word."""
    out = [f'<g transform="translate({_f(x)},{_f(y)}) scale(1.5)">']
    out += _bird_tail(rng) + _bird_legs(rng)
    out += _shape(rng, [(-0.4, -37), (-9.5, -35.6), (-0.6, -35.3)], "#9c6b23", ink=0.5, wobble=0.1, corners={0, 1, 2})
    out += _shape(rng, BIRD_BODY, GOLD, heavy=(14, 18))
    out += _bird_wing(rng) + _bird_head(rng)
    return "".join(out + ["</g>"])


def _bird_tail(rng):
    """Three long tail feathers, each with its shaft."""
    out = []
    for base, tip, colour in BIRD_TAIL:
        out += _shape(rng, _leaf(base, tip, 3.6), colour, ink=0.6, wobble=0.2, corners={3})
    shafts = [[base, ((base[0] + 4 * tip[0]) / 5, (base[1] + 4 * tip[1]) / 5)] for base, tip, _ in BIRD_TAIL]
    return out + _strokes(rng, shafts, 0.4)


def _bird_legs(rng):
    """Thin legs, the toes gripping the letter."""
    return _strokes(rng, [[(-1.5, -8), (-2, -4), (-2.5, -0.5)], [(2.5, -8), (2.6, -4), (2.2, -0.5)],
                          [(-2.5, -0.5), (0, -0.2), (1.6, 0.4)], [(-2.5, -0.5), (-4.6, 0.2)],
                          [(2.2, -0.5), (4.6, -0.2), (6.2, 0.4)], [(2.2, -0.5), (0.4, 0.3)]], 0.7)


def _bird_wing(rng):
    """The folded wing: the edge of the coverts, a few small feathers above
    it, and the long primaries."""
    out = _shape(rng, BIRD_WING, "#26457a", ink=0.6, corners={4})
    coverts = [[(9, -16.4), (5, -15.6), (0.5, -16.8), (-2, -18.6)], [(7.6, -18.8), (7, -17.4)],
               [(4.6, -19.4), (4, -17.8)], [(1.6, -19.2), (1, -17.8)]]
    primaries = [[(-1, -18), (-7, -16), (-12, -14.2)], [(-1, -15.4), (-6.5, -14), (-11, -13.6)],
                 [(0, -13), (-5, -12.6), (-9, -12.8)]]
    return out + _strokes(rng, coverts + primaries, 0.45, PALE)


def _bird_head(rng):
    """Eye, eye-stripe, gape, a few crest feathers, and ticks for the
    feathers of the breast and neck."""
    out = _strokes(rng, [[(2.6, -36.4), (4.8, -36)], [(-0.5, -36.1), (-6, -35.7)]], 0.4)
    out += _strokes(rng, [[(5.5, -38), (8, -41.5), (11, -42.5)], [(6.8, -37.6), (10, -40), (12.6, -40)]], 0.5)
    out += _strokes(rng, [[(11.2, -19.5), (10.4, -18.6)], [(11.6, -15.8), (10.6, -15)], [(9.6, -12.2), (8.8, -11.3)],
                          [(9, -28), (8.4, -27.2)], [(9.4, -24), (8.7, -23.1)]], 0.4)
    return out + [_dot(1.8, -36.6, 0.75)]


MONKEY, MONKEY_FACE = "#8a5530", "#c9a275"
MONKEY_BODY = [(1, -23), (-4, -22), (-8, -18), (-10, -11), (-9.5, -5), (-6, -2), (0, -2), (5, -8), (6, -15),
               (6, -20), (6, -22.5)]
MONKEY_LEG = [(-7, -9), (0, -12.5), (6.5, -14.5), (8.8, -12.5), (6.5, -6), (4, -2.2), (7, -1.4), (10.5, -0.6),
              (11.8, 0.2), (4, 0.4), (-1, 0), (-0.5, -2), (2, -6), (3, -10), (-4, -3), (-8, -4.5)]
MONKEY_ARM = [(-2, -20), (1, -22), (4, -19), (6, -16), (9, -15.2), (11, -14.6), (13, -13), (13.2, -9.8),
              (11.5, -10.5), (10, -12.6), (6, -12.4), (3, -12.5), (0, -15), (-2, -18)]
MONKEY_HEAD = [(1, -23), (0, -27), (1.5, -31), (5, -33), (8.5, -32), (10, -30.2), (10.6, -29), (12.8, -27.8),
               (13.6, -26.2), (13, -24.8), (11.6, -23.6), (8.5, -22.2), (6, -21.5)]


def _monkey(rng, x, y):
    """A monkey squatting on the letter at (x, y), in profile, an arm over
    its knee and its tail hanging down over the letter."""
    tail = [(-8, -4), (-12, -2.5), (-14.5, 1.5), (-14.6, 7), (-12, 11.5), (-8.4, 12.4), (-6.6, 9.6), (-8.4, 7.6)]
    out = [f'<g transform="translate({_f(x)},{_f(y)}) scale(1.5)">']
    out += _shape(rng, _ribbon(tail, [2.6 - 2 * k / 7 for k in range(8)]), MONKEY, ink=0.6, wobble=0.15)
    out += _shape(rng, MONKEY_BODY, MONKEY, heavy=(1, 5))
    out += _shape(rng, MONKEY_LEG, MONKEY, corners={8}, heavy=(8, 11))
    out += _shape(rng, MONKEY_ARM, MONKEY, corners={7}, heavy=(7, 11))
    out += _monkey_head(rng) + _monkey_fur(rng)
    return "".join(out + ["</g>"])


def _monkey_head(rng):
    """The head in profile: a jutting muzzle, a paler bare face, a heavy brow
    over a small eye, and an ear."""
    head = _shape(rng, MONKEY_HEAD, MONKEY, heavy=(9, 12))
    face = _shape(rng, [(8, -30.4), (10.4, -29.8), (13.2, -27.4), (13, -24.9), (10.6, -23.4), (8, -24.8),
                        (7.4, -28)], MONKEY_FACE, wobble=0.15)
    out = head[:1] + face[:1] + head[1:]  # the bare face washed in before the head is outlined
    out += _shape(rng, [(2.2, -30), (4.4, -30.4), (5, -28.3), (3.6, -26.4), (2.2, -27.2)], MONKEY_FACE, ink=0.5,
                  wobble=0.15)
    out += _strokes(rng, [[(7.6, -30.3), (9, -30.6), (10.4, -29.8)]], 0.75)
    out += _strokes(rng, [[(13, -24.9), (10.8, -24.6)], [(3, -29.4), (3.9, -28.2), (3.2, -27.2)]], 0.4)
    return out + [_dot(9.2, -28.7, 0.7), _dot(13.1, -26.4, 0.3)]


def _monkey_fur(rng):
    """Short strokes for the fur, along the back, the haunch and the crown."""
    return _strokes(rng, [[(-5, -21), (-6.3, -19.2)], [(-8, -16), (-8.8, -14)], [(-9, -10), (-9.2, -8)],
                          [(-3, -9.4), (-1, -10.4)], [(1, -11.4), (3, -12.2)], [(3, -32), (4.5, -32.4)],
                          [(0.2, -27), (0.9, -25.4)], [(2, -21), (2.6, -19.2)]], 0.4)


def _knot(cx, cy, r):
    """A triquetra interlaced with a circle: the Trinity knot."""
    pts = [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))) for a in (-90, 30, 150)]
    d = ""
    for k in range(3):
        a, b, far = pts[k], pts[(k + 1) % 3], pts[(k + 2) % 3]
        # the arc from tip a to tip b bows across the centre towards the far tip
        ccx, ccy = cx - 0.65 * (far[0] - cx), cy - 0.65 * (far[1] - cy)
        rho = math.hypot(a[0] - ccx, a[1] - ccy)
        d += (f"M{_f(a[0])},{_f(a[1])} " if k == 0 else "") + \
             f"A{_f(rho)},{_f(rho)} 0 0 0 {_f(b[0])},{_f(b[1])} "
    ring = f'<circle cx="{_f(cx)}" cy="{_f(cy)}" r="{_f(r * 0.58)}" fill="none" stroke="{{c}}" stroke-width="{{w}}"/>'
    return (ring.format(c=INK, w=6) + f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/>'
            + ring.format(c=RED, w=2.6) + f'<path d="{d}" fill="none" stroke="{GOLD}" stroke-width="3.2" stroke-linejoin="round"/>')


def _set_letters(letters):
    """Lay the letters along the baseline, the great first letter then the
    rest; return their glyphs and the x where the word ends."""
    glyphs, x = [], LEFT_PAD
    for k, c in enumerate(letters):
        s = BIG if k == 0 else SMALL
        x0, x1, ymax = UNCIAL[c]
        w = (x1 - x0) * s
        glyphs.append(Glyph(c, s, x - x0 * s, x, w, BASE - ymax * s))
        x += w + (6 if k == 0 else 3)
    return glyphs, x


def _text(g, extra):
    """A <text> element setting glyph g, with the attributes in extra."""
    return (f'<text x="{_f(g.tx)}" y="{_f(BASE)}" font-family="Uncial Antiqua, serif" '
            f'font-size="{_f(2048 * g.scale)}" {extra}>{g.char}</text>')


def _halo(pid, width, height, glyphs):
    """The patterns the word uses, and its halo of red dots: a dotted rect
    masked to a band round the letters (a wide stroke less a narrow one)."""
    shapes = "".join(_text(g, "") for g in glyphs)
    size = f'width="{_f(width)}" height="{_f(height)}"'
    return ["<defs>", _interlace(f"{pid}i"),
            f'<pattern id="{pid}d" width="7" height="7" patternUnits="userSpaceOnUse">'
            f'<circle cx="3.5" cy="3.5" r="1.25" fill="{RED}"/></pattern>',
            f'<mask id="{pid}m"><rect {size} fill="black"/>'
            f'<g fill="white" stroke="white" stroke-width="20" stroke-linejoin="round">{shapes}</g>'
            f'<g fill="black" stroke="black" stroke-width="8" stroke-linejoin="round">{shapes}</g>'
            '</mask>',
            "</defs>",
            f'<rect {size} fill="url(#{pid}d)" mask="url(#{pid}m)"/>']


def _painted_letters(pid, n, glyphs):
    """The letters: the first filled with gold interlace, the rest coloured,
    all outlined in ink with a gold line inside."""
    out = []
    for k, g in enumerate(glyphs):
        fill = f"url(#{pid}i)" if k == 0 else COLOURS[(n + k) % len(COLOURS)]
        out.append(_text(g, f'fill="{fill}" stroke="{INK}" stroke-width="{5 if k == 0 else 3.5}" '
                            f'stroke-linejoin="round" paint-order="stroke"'))
        out.append(_text(g, f'fill="none" stroke="{GOLD}" stroke-width="{1.4 if k == 0 else 0.9}"'))
    return out


def _menagerie(n, beasts, glyphs, end):
    """The beasts named in `beasts`, on and around the letters of the n-th
    decorated word."""
    first, last = glyphs[0], glyphs[-1]
    rng = random.Random(n)  # the same hand on every build
    out = []
    if "serpent" in beasts:
        out.append(_serpent(rng, LEFT_PAD + 6, end - 4, BASE + 14))
    if "monkey" in beasts:
        out.append(_monkey(rng, first.x + first.width * 0.42, first.top + 3))
    if "bird" in beasts and len(glyphs) > 1:
        perch = 0.18 if last.char in "HKLD" else 0.5  # on an ascender, or mid-letter
        out.append(_bird(rng, last.x + last.width * perch, last.top + 2))
    elif "bird" in beasts:
        out.append(_bird(rng, first.x + first.width * 0.8, first.top + 2))
    if "knot" in beasts:
        out.append(_knot(end + 32, BASE - 40, 23))
    return out


def kells_word(word, n):
    """The SVG for `word`, the n-th decorated word on the page (None if it has
    no letter that can be drawn)."""
    letters = [c for c in word.upper() if c in UNCIAL]
    if not letters:
        return None
    pid, beasts = f"kw{n}", BEASTS[n % len(BEASTS)]
    glyphs, end = _set_letters(letters)
    width = end + (62 if "knot" in beasts else 14) + 12
    height = BASE + 34
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_f(width)} {_f(height)}" '
           f'width="{_f(width)}" height="{_f(height)}" aria-hidden="true" focusable="false">')
    return "".join([svg] + _halo(pid, width, height, glyphs)
                   + _painted_letters(pid, n, glyphs)
                   + _menagerie(n, beasts, glyphs, end) + ["</svg>"])


# --- placing the figures -----------------------------------------------------

class FigureError(Exception):
    """A problem that stops a figure from being placed."""


def figure_problems(name, fig):
    """Problems with a figure's settings (it is still placed, if it can be)."""
    problems = [f"{name}: missing `{key}`"
                for key in ("file", "alt", "caption") if not fig.get(key)]
    fig.setdefault("layout", "center")
    if fig["layout"] not in LAYOUTS:
        problems.append(f"{name}: layout must be one of {', '.join(LAYOUTS)}")
    width = fig.get("width")
    limit = 100 if fig.get("diagram") else MAX_WIDTH  # diagrams are exempt
    if width is not None and not (re.fullmatch(r"\d+(\.\d+)?%", str(width))
                                  and 0 < float(str(width)[:-1]) <= limit):
        problems.append(f"{name}: width must be a percentage of the column, "
                        f"at most {limit}%")
    if fig.get("where", "after") not in ("after", "before"):
        problems.append(f'{name}: where must be "after" or "before"')
    return problems


def anchored_block(name, fig, anchor, essay):
    """The one body paragraph containing the figure's anchor."""
    hits = [b for b in essay.body_blocks if anchor in essay.texts[b]]
    if len(hits) == 1:
        return hits[0]
    if not hits and any(anchor in block_text(essay.lines, b) for b in essay.blocks):
        raise FigureError(f"{name}: the anchor is outside the essay body "
                          "(header, bibliography or notes)")
    if not hits:
        old = fig.get("line")
        was = (f" (Before this change it followed line {old}.)"
               if isinstance(old, int) else "")
        raise FigureError(f"{name}: anchor not found; its paragraph was edited or "
                          f"removed, so copy a new anchor from the essay.{was}")
    raise FigureError(f"{name}: anchor matches {len(hits)} paragraphs "
                      f"(lines {', '.join(str(b[0]) for b in hits)}); make it longer")


def line_block(name, fig, where, essay):
    """The body paragraph at a figure's `line`, for a figure with no anchor."""
    at = fig["line"] + (1 if where == "before" else 0)
    found = [b for b in essay.body_blocks if b[0] <= at <= b[1]]
    if not found:
        raise FigureError(f"{name}: line {fig['line']} is not in a body paragraph")
    return found[0]


def new_anchor(block, essay):
    """The start of the paragraph, ANCHOR_WORDS words long, or longer if need
    be to find no other paragraph."""
    words = essay.texts[block].split()
    k = ANCHOR_WORDS
    while k < len(words) and sum(" ".join(words[:k]) in essay.texts[b]
                                 for b in essay.body_blocks) > 1:
        k += 1
    return " ".join(words[:k])


def place_figure(name, fig, chunk, essay):
    """The line a figure follows, and its data-file chunk with `line` (and a
    new `anchor`, if it had none) brought up to date."""
    where = fig.get("where", "after")
    anchor = norm(fig.get("anchor", ""))
    if anchor:
        block = anchored_block(name, fig, anchor, essay)
    elif isinstance(fig.get("line"), int):
        block = line_block(name, fig, where, essay)
        chunk = set_key(chunk, "anchor", toml_str(new_anchor(block, essay)), after="line")
    else:
        raise FigureError(f"{name}: give an `anchor` (or a `line` to take one from)")
    line = block[1] if where == "after" else block[0] - 1
    if fig.get("line") != line:
        if isinstance(fig.get("line"), int):
            print(f"illustrate: {name}: line {fig['line']} -> {line}")
        chunk = set_key(chunk, "line", str(line))
    return line, chunk


def place_one_figure(n, fig, job, essay):
    """Place figure n, updating its chunk in job; return its problems and,
    unless it is omitted or can't be placed, its (line, n, fig, image path)."""
    name = f"figure {n} ({fig.get('file', 'no file')})"
    problems = figure_problems(name, fig)
    try:
        line, job.chunks[n - 1] = place_figure(name, fig, job.chunks[n - 1], essay)
        img = job.base / fig.get("file", "")
        if fig.get("file") and not img.is_file():
            raise FigureError(f"{name}: no such image {img}")
    except FigureError as e:
        return problems + [str(e)], None
    return problems, None if fig.get("omit") else (line, n, fig, img)


def place_figures(job, essay):
    """Place every figure, updating job.chunks, and return those to insert.
    Problems with an omitted figure are only warned about; any others stop
    the run."""
    errors, placed = [], []
    for n, fig in enumerate(job.figs, 1):
        problems, item = place_one_figure(n, fig, job, essay)
        if fig.get("omit"):  # set aside: only warn
            for problem in problems:
                print(f"illustrate: warning: {problem} (omitted, so not an error)")
        errors += [] if fig.get("omit") else problems
        placed += [item] if item else []
    if errors:
        die("\n  ".join([f"{job.data_path}: {len(errors)} problem(s):"] + errors))
    return placed


# --- writing the illustrated copy --------------------------------------------

def figure_inserts(placed):
    """The figures' HTML, by the line each follows (the first loads eagerly)."""
    inserts = {}
    for line, n, fig, img in sorted(placed, key=lambda p: (p[0], p[1])):
        inserts.setdefault(line, []).append(figure_html(fig, image_size(img), eager=n == 1))
    return inserts


def opening_lines(essay):
    """The first line of the essay's first paragraph and of each section's,
    numbered from 0: the paragraphs whose first word is decorated."""
    headings = [h for h in range(essay.first, essay.last + 1)
                if essay.lines[h - 1].startswith("#")]
    starts = [essay.first] + [next((b[0] for b in essay.body_blocks if b[0] > h), None)
                              for h in headings]
    return {start: n for n, start in enumerate(s for s in starts if s)}


def decorate(line, n):
    """The line with its first word drawn as the n-th Kells word, if it can be."""
    m = re.match(r"([A-Za-z]+)(.*)$", line) if n is not None else None
    svg = kells_word(m[1], n) if m else None
    if not svg:
        return line
    return (f'<span class="kells-word">{svg}<span class="kells-text">{m[1]}</span></span>'
            f'{m[2]}')


def illustrated_copy(job, essay, placed):
    """The illustrated essay: its header, a note that it is generated, then
    the body with its figures (and decorated words)."""
    lines, first = essay.lines, essay.first
    openings = opening_lines(essay) if job.front.get("decorated_words") else {}
    inserts = figure_inserts(placed)
    out = lines[:first - 1] + [f"<!-- GENERATED by bin/illustrate.py from {job.data['source']} "
                               f"and {job.data_path.name}: do not edit. -->", ""]
    for fig_lines in inserts.get(first - 1, []):  # before the first body paragraph
        out += fig_lines + [""]
    for i in range(first, len(lines) + 1):
        out.append(decorate(lines[i - 1], openings.get(i)))
        for fig_lines in inserts.get(i, []):
            if out[-1].strip():
                out.append("")
            out.extend(fig_lines)
            if i < len(lines) and lines[i].strip():
                out.append("")
    return "\n".join(out) + "\n"


def front_matter(job):
    """The YAML file of page settings for pandoc, or None if there are none."""
    meta = [f"{key}: {toml_str(norm(job.front[key]))}"
            for key in ("css", "colophon") if job.front.get(key)]
    if not meta:
        return None
    note = f"# GENERATED by bin/illustrate.py from {job.data_path.name}: do not edit."
    return "\n".join([note] + meta) + "\n"


def write_outputs(wanted, check):
    """Write each (path, text) in wanted whose file differs from text; with
    check, write nothing but fail if any does."""
    stale = [(path, text) for path, text in wanted
             if not path.exists() or path.read_text() != text]
    if check:
        if stale:
            die("out of date: " + ", ".join(str(path) for path, _ in stale)
                + " (run `make pages`)")
        return []
    for path, text in stale:
        path.write_text(text)
    return [path for path, _ in stale]


# --- main --------------------------------------------------------------------

def parse_args(args):
    """Whether --check was given, and the data file's path."""
    check = "--check" in args
    args = [a for a in args if a != "--check"]
    if len(args) != 1:
        die("usage: bin/illustrate.py [--check] path/to/illustrations.toml")
    return check, Path(args[0])


def main():
    check, data_path = parse_args(sys.argv[1:])
    job = load_job(data_path)
    essay = read_essay(job.base / job.data["source"], job.front.get("stop_at", "Bibliography"))
    if len(job.chunks) != len(job.figs):
        die(f"{data_path}: every [[figure]] header must be on a line of its own")
    placed = place_figures(job, essay)
    wanted = [(data_path, job.new_text()),
              (job.out_path, illustrated_copy(job, essay, placed))]
    meta_text = front_matter(job)
    if meta_text is not None:
        wanted.append((job.meta_path, meta_text))
    if job.out_path in write_outputs(wanted, check):
        print(f"illustrate: wrote {job.out_path} ({len(placed)} figures)")


if __name__ == "__main__":
    main()
