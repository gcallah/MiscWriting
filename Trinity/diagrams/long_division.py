"""Draw a long division worked on squared paper, as learned in grade school.

Writes ../graphics/long-division.svg (a figure in the illustrated essay).
Run: python3 Trinity/diagrams/long_division.py
"""
from pathlib import Path
from xml.sax.saxutils import escape

DIVIDEND, DIVISOR = 9724, 26
CELL = 34                      # one square of the exercise book
X0, Y0 = 46, 20                # top-left corner of the first square used
W, H = 640, 318
PAPER, GRID, MARGIN = "#fdfbf4", "#cddbea", "#e3a3a0"
PENCIL, RED, SOFT = "#34343f", "#b1321f", "#5c564b"
HAND = "'Bradley Hand', 'Segoe Print', Chalkboard, 'Comic Sans MS', cursive"
SERIF = "Georgia, 'Times New Roman', serif"

out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
       'role="img" aria-labelledby="t">',
       f'<title id="t">Long division worked on squared paper: {DIVIDEND} divided by {DIVISOR} '
       f'is {DIVIDEND // DIVISOR}</title>',
       f'<rect width="{W}" height="{H}" rx="8" fill="{PAPER}"/>']
for x in range(X0 % CELL, W, CELL):
    out.append(f'<line x1="{x}" y1="0" x2="{x}" y2="{H}" stroke="{GRID}" stroke-width="1"/>')
for y in range(Y0 % CELL, H, CELL):
    out.append(f'<line x1="0" y1="{y}" x2="{W}" y2="{y}" stroke="{GRID}" stroke-width="1"/>')
out.append(f'<line x1="{X0 - 22}" y1="0" x2="{X0 - 22}" y2="{H}" stroke="{MARGIN}" stroke-width="1.5"/>')


def cell(col, row):
    return X0 + col * CELL + CELL / 2, Y0 + row * CELL + CELL / 2


def digits(s, col, row, fill=PENCIL):
    """Write s one character per square, starting in column col."""
    for k, ch in enumerate(s):
        x, y = cell(col + k, row)
        out.append(f'<text x="{x}" y="{y + 9}" font-family="{HAND}" font-size="27" fill="{fill}" '
                   f'text-anchor="middle">{escape(ch)}</text>')


def rule(col0, col1, row):
    """A pencil line under columns col0..col1 at the foot of row."""
    y = Y0 + (row + 1) * CELL - 2
    out.append(f'<path d="M{X0 + col0 * CELL + 3},{y} L{X0 + (col1 + 1) * CELL - 3},{y + 1}" '
               f'stroke="{PENCIL}" stroke-width="1.8" stroke-linecap="round" fill="none"/>')


def note(row, s):
    x, y = X0 + 8 * CELL + 6, Y0 + row * CELL + CELL / 2 + 6
    out.append(f'<text x="{x}" y="{y}" font-family="{SERIF}" font-size="16" font-style="italic" '
               f'fill="{SOFT}">{escape(s)}</text>')


def bring_down(col, row_from, row_to):
    """A red arrow bringing the digit in column col down to row_to."""
    x, y0 = cell(col, row_from)
    _, y1 = cell(col, row_to)
    out.append(f'<path d="M{x + 13},{y0 + 4} C{x + 24},{y0 + 30} {x + 24},{y1 - 30} {x + 13},{y1 - 13}" '
               f'stroke="{RED}" stroke-width="1.6" stroke-dasharray="4 3" fill="none"/>'
               f'<path d="M{x + 7},{y1 - 19} L{x + 13},{y1 - 12} L{x + 17},{y1 - 21}" '
               f'stroke="{RED}" stroke-width="1.6" fill="none" stroke-linecap="round"/>')


# the sum: 26 ) 9724 with the quotient 374 above
quotient = str(DIVIDEND // DIVISOR)
digits(str(DIVISOR), 0, 1)
digits(str(DIVIDEND), 3, 1)
digits(quotient, 4, 0)
bx, by = X0 + 3 * CELL - 4, Y0 + CELL + 2
out.append(f'<path d="M{bx - 6},{by + CELL - 2} Q{bx + 6},{by + CELL / 2} {bx - 2},{by} '
           f'L{X0 + 7 * CELL - 4},{by - 1}" stroke="{PENCIL}" stroke-width="2" fill="none" '
           'stroke-linecap="round" stroke-linejoin="round"/>')
note(0, f"{DIVIDEND} ÷ {DIVISOR} = {quotient}")

# each step: divide, multiply, subtract, bring down the next digit
rows = [("78", 3, "26 into 97 goes 3 times: 3 × 26 = 78"),
        ("192", 3, "subtract, and bring down the 2"),
        ("182", 3, "26 into 192 goes 7 times: 7 × 26 = 182"),
        ("104", 4, "subtract, and bring down the 4"),
        ("104", 4, "26 into 104 goes 4 times: 4 × 26 = 104"),
        ("0", 6, "subtract: the remainder is 0")]
for r, (s, col, text) in enumerate(rows, 2):
    if r % 2 == 0:  # a product, to be subtracted
        digits("−", col - 1, r, fill=SOFT)
        digits(s, col, r)
        rule(col - 1, col + len(s) - 1, r)
    else:
        digits(s, col, r)
    note(r, text)
bring_down(5, 1, 3)
bring_down(6, 1, 5)

out.append("</svg>")
(Path(__file__).parent.parent / "graphics" / "long-division.svg").write_text("\n".join(out) + "\n")
