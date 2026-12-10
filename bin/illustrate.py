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

The essay must start with "# Title", a blank line, and a one-paragraph byline.
They are copied unchanged (bin/build_pages.sh turns them into the page header).
With decorated_words = true in [front], the first word of the essay and of
each section is drawn as an inline SVG in the manner of the Book of Kells (see
kells_word below). The [front] settings (css, colophon) go to a YAML file
named like the output (e.g. TrinitarianMeditationIllustrated.yaml), which
bin/build_pages.sh hands to pandoc; kept out of the markdown, they don't
clutter GitHub's view of it.
"""

import html
import math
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
    """First and last lines a figure may sit beside: after the byline and
    before the stop heading (e.g. Bibliography) or the first footnote."""
    if len(blocks) < 2 or not lines[0].startswith("# "):
        die('the essay must begin with "# Title", a blank line, and the byline')
    first = blocks[2][0] if len(blocks) > 2 else len(lines) + 1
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


def _serpent(x0, x1, y):
    """A serpent along the foot of the word, tail at the left, head raised at
    the right, its body banded in green and gold."""
    n = max(2, round((x1 - x0) / 34))
    step = (x1 - x0) / n
    d = f"M{_f(x0)},{_f(y - 3)}"
    for k in range(n):
        dy = 7 if k % 2 == 0 else -7
        d += f" q{_f(step / 2)},{_f(dy * 2)} {_f(step)},0"
    hx, hy = x1 + 10, y - 9
    d += f" q8,0 {_f(hx - x1)},{_f(hy - y)}"
    body = (f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="11" stroke-linecap="round"/>'
            f'<path d="{d}" fill="none" stroke="#3f6f52" stroke-width="7" stroke-linecap="round"/>'
            f'<path d="{d}" fill="none" stroke="{GOLD}" stroke-width="3" stroke-dasharray="3 6"/>')
    tail = (f'<path d="M{_f(x0)},{_f(y - 3)} q-9,-2 -12,-12" fill="none" stroke="{INK}" '
            f'stroke-width="4" stroke-linecap="round"/>'
            f'<path d="M{_f(x0)},{_f(y - 3)} q-9,-2 -12,-12" fill="none" stroke="#3f6f52" '
            f'stroke-width="2" stroke-linecap="round"/>')
    return tail + body + _serpent_head(hx, hy)


def _serpent_head(x, y):
    """The serpent's head, raised at (x, y), its forked tongue out."""
    return (f'<g transform="translate({_f(x)},{_f(y)}) rotate(-35) scale(1.35)">'
            f'<path d="M10,0 l7,-3 M10,0 l7,3" stroke="{RED}" stroke-width="1.4" fill="none"/>'
            f'<ellipse cx="2" cy="0" rx="9" ry="6" fill="#3f6f52" stroke="{INK}" stroke-width="2"/>'
            f'<circle cx="4" cy="-2" r="2.2" fill="{PALE}" stroke="{INK}" stroke-width="0.8"/>'
            f'<circle cx="4.5" cy="-2" r="1" fill="{INK}"/></g>')


def _bird(x, y, flip=False):
    """A long-necked bird perched with its feet at (x, y)."""
    s = ' scale(-1,1)' if flip else ''
    return (f'<g transform="translate({_f(x)},{_f(y)}) scale(1.55){s}">'
            f'<path d="M-3,0 l1,-7 M3,0 l-1,-7" stroke="{INK}" stroke-width="1.6"/>'
            f'<path d="M-5,0 h4 M1,0 h5" stroke="{INK}" stroke-width="1.6" stroke-linecap="round"/>'
            # tail feathers
            f'<path d="M-10,-12 l-16,-2 l14,6 l-14,3 z" fill="{RED}" stroke="{INK}" stroke-width="1.2"/>'
            # body
            f'<path d="M-12,-10 C-10,-22 8,-24 13,-14 C10,-6 -4,-4 -12,-10 z" fill="{GOLD}" stroke="{INK}" stroke-width="1.6"/>'
            # wing, scaled like feathers
            f'<path d="M-9,-13 C-4,-20 6,-20 8,-14 C2,-10 -4,-10 -9,-13 z" fill="#26457a" stroke="{INK}" stroke-width="1.2"/>'
            f'<path d="M-4,-14 q2,2 4,0 M1,-15 q2,2 4,0" stroke="{PALE}" stroke-width="0.9" fill="none"/>'
            # neck and head, looking back over the word
            f'<path d="M9,-17 C14,-24 14,-30 8,-33" fill="none" stroke="{INK}" stroke-width="5" stroke-linecap="round"/>'
            f'<path d="M9,-17 C14,-24 14,-30 8,-33" fill="none" stroke="{GOLD}" stroke-width="2.6" stroke-linecap="round"/>'
            f'<circle cx="7" cy="-34" r="4.6" fill="{GOLD}" stroke="{INK}" stroke-width="1.4"/>'
            f'<path d="M3,-35 l-8,1.5 l8,1.8 z" fill="{RED}" stroke="{INK}" stroke-width="0.9"/>'
            f'<circle cx="6.4" cy="-35" r="1.3" fill="{INK}"/>'
            f'<path d="M9,-38 q4,-4 8,-2" stroke="{RED}" stroke-width="1.4" fill="none"/>'
            '</g>')


def _monkey(x, y):
    """A monkey squatting on the letter at (x, y), its tail coiled in a spiral."""
    spiral = "M-6,-6 C-16,-2 -18,10 -10,14 C-3,17 2,9 -3,6 C-7,4 -9,9 -6,10"
    return (f'<g transform="translate({_f(x)},{_f(y)}) scale(1.5)">'
            f'<path d="{spiral}" fill="none" stroke="{INK}" stroke-width="4" stroke-linecap="round"/>'
            f'<path d="{spiral}" fill="none" stroke="#9a5b2c" stroke-width="2" stroke-linecap="round"/>'
            # haunches and body
            f'<ellipse cx="0" cy="-9" rx="9" ry="10" fill="#9a5b2c" stroke="{INK}" stroke-width="1.6"/>'
            f'<ellipse cx="-6" cy="-2" rx="5" ry="3" fill="#9a5b2c" stroke="{INK}" stroke-width="1.3"/>'
            f'<ellipse cx="6" cy="-2" rx="5" ry="3" fill="#9a5b2c" stroke="{INK}" stroke-width="1.3"/>'
            # arms hugging the knees
            f'<path d="M-6,-14 q-3,8 2,10 M6,-14 q3,8 -2,10" fill="none" stroke="{INK}" stroke-width="1.4"/>'
            # head
            f'<circle cx="-8" cy="-25" r="3" fill="#9a5b2c" stroke="{INK}" stroke-width="1.2"/>'
            f'<circle cx="8" cy="-25" r="3" fill="#9a5b2c" stroke="{INK}" stroke-width="1.2"/>'
            f'<circle cx="0" cy="-24" r="8" fill="#9a5b2c" stroke="{INK}" stroke-width="1.6"/>'
            f'<ellipse cx="0" cy="-22.5" rx="5.6" ry="5" fill="{PALE}" stroke="{INK}" stroke-width="0.9"/>'
            f'<circle cx="-2.2" cy="-24.5" r="1.1" fill="{INK}"/><circle cx="2.2" cy="-24.5" r="1.1" fill="{INK}"/>'
            f'<path d="M-2,-20.5 q2,1.6 4,0" stroke="{INK}" stroke-width="0.9" fill="none"/>'
            f'<circle cx="0" cy="-34" r="1.6" fill="{RED}"/>'
            '</g>')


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


def _menagerie(beasts, glyphs, end):
    """The beasts named in `beasts`, on and around the letters."""
    first, last = glyphs[0], glyphs[-1]
    out = []
    if "serpent" in beasts:
        out.append(_serpent(LEFT_PAD + 6, end - 4, BASE + 14))
    if "monkey" in beasts:
        out.append(_monkey(first.x + first.width * 0.42, first.top + 3))
    if "bird" in beasts and len(glyphs) > 1:
        perch = 0.18 if last.char in "HKLD" else 0.5  # on an ascender, or mid-letter
        out.append(_bird(last.x + last.width * perch, last.top + 2))
    elif "bird" in beasts:
        out.append(_bird(first.x + first.width * 0.8, first.top + 2))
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
                   + _menagerie(beasts, glyphs, end) + ["</svg>"])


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
