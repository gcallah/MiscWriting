"""Draw the Sieve of Eratosthenes three ways: in words, on paper, in Python.

Writes ../graphics/sieve-three-implementations.svg (a figure in the illustrated
essay). Run: python3 Trinity/diagrams/sieve.py
"""
from pathlib import Path
from xml.sax.saxutils import escape
W, H = 1000, 430
INK, SOFT, ACC, GOLD, PAPER, RULE = "#22201c", "#5c564b", "#7a1f1f", "#a8842c", "#fbf8f0", "#d6ccb3"
SERIF = "'EB Garamond', Georgia, 'Times New Roman', serif"
MONO = "Menlo, Consolas, 'DejaVu Sans Mono', monospace"
out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
       f'role="img" aria-labelledby="t">',
       '<title id="t">The Sieve of Eratosthenes implemented three ways: described in words, '
       'carried out on paper for the numbers 2 to 50, and written in Python</title>',
       f'<rect width="{W}" height="{H}" rx="10" fill="{PAPER}"/>']
def text(x, y, s, size=15, fill=INK, family=SERIF, anchor="start", weight="normal", style="normal"):
    out.append(f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" fill="{fill}" '
               f'text-anchor="{anchor}" font-weight="{weight}" font-style="{style}" '
               f'xml:space="preserve" style="white-space:pre">{escape(s)}</text>')
cols = [(15, 290), (315, 285), (610, 375)]
heads = ["In words", "On paper", "In Python"]
for (x, w), h in zip(cols, heads):
    text(x + w / 2, 38, h, size=22, fill=ACC, anchor="middle")
    out.append(f'<line x1="{x + 30}" y1="50" x2="{x + w - 30}" y2="50" stroke="{GOLD}" stroke-width="1"/>')
for x in (305, 600):
    out.append(f'<line x1="{x}" y1="25" x2="{x}" y2="{H - 25}" stroke="{RULE}" stroke-width="1"/>')
# 1. in words
words = ["Write down the numbers from 2", "up to the limit.", "",
         "Take the first number not yet", "crossed out: it is prime.", "",
         "Cross out every multiple of it,", "starting from its square.", "",
         "Repeat until the square of the", "next prime exceeds the limit.", "",
         "Whatever remains is prime."]
for i, s in enumerate(words):
    text(28, 84 + i * 22, s, size=16.5)
# 2. on paper: 2..50 in a 7-wide grid, composites struck through, primes ringed
x0, y0, cw, ch = 328, 72, 37, 37
primes = {n for n in range(2, 51) if all(n % d for d in range(2, int(n ** .5) + 1))}
for i, n in enumerate(range(2, 51)):
    cx, cy = x0 + (i % 7) * cw + cw / 2, y0 + (i // 7) * ch + ch / 2
    if n in primes:
        out.append(f'<circle cx="{cx}" cy="{cy - 1}" r="14" fill="none" stroke="{ACC}" stroke-width="1.6"/>')
        text(cx, cy + 5, str(n), size=16, fill=INK, anchor="middle", weight="bold")
    else:
        text(cx, cy + 5, str(n), size=16, fill=SOFT, anchor="middle")
        out.append(f'<line x1="{cx - 12}" y1="{cy + 8}" x2="{cx + 12}" y2="{cy - 10}" '
                   f'stroke="{GOLD}" stroke-width="1.6"/>')
text(x0 + 3.5 * cw, y0 + 7 * ch + 28, "the primes up to 50 remain", size=15, fill=SOFT, anchor="middle", style="italic")
# 3. in Python
code = ["def sieve(limit):",
        "    is_prime = [True] * (limit + 1)",
        "    is_prime[0:2] = [False, False]",
        "    n = 2",
        "    while n * n <= limit:",
        "        if is_prime[n]:",
        "            for m in range(n * n,",
        "                           limit + 1, n):",
        "                is_prime[m] = False",
        "        n += 1",
        "    return [n for n in range(limit + 1)",
        "            if is_prime[n]]"]
out.append(f'<rect x="622" y="68" width="362" height="{len(code) * 24 + 24}" rx="6" fill="#f1ebdc"/>')
for i, s in enumerate(code):
    text(636, 96 + i * 24, s, size=13, family=MONO, fill=INK)
text(803, H - 34, "sieve(50) → [2, 3, 5, 7, … 47]", size=15, fill=SOFT, anchor="middle", style="italic")
out.append("</svg>")
open(Path(__file__).parent.parent / "graphics" / "sieve-three-implementations.svg", "w").write("\n".join(out) + "\n")
