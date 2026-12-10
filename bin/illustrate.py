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

The plain essay is never written to. The run fails, naming the figure, if an
anchor is missing or matches more than one paragraph, or would put a figure
in the header, the bibliography or the footnotes: fix the data file then.

The essay must start with "# Title", a blank line, and a one-paragraph byline.
They are copied unchanged (bin/build_pages.sh turns them into the page header).
The [front] settings (css, colophon) go to a YAML file named like the output
(e.g. TrinitarianMeditationIllustrated.yaml), which bin/build_pages.sh hands
to pandoc; kept out of the markdown, they don't clutter GitHub's view of it.
"""

import html
import re
import sys
import tomllib
from pathlib import Path

LAYOUTS = ("wide", "center", "left", "right")
ANCHOR_WORDS = 10  # words copied into a new anchor (more if not unique)
MAX_WIDTH = 66  # no picture wider than this share of the text column


def die(msg):
    sys.exit(f"illustrate: {msg}")


def norm(s):
    return " ".join(s.split())


# --- reading the essay ------------------------------------------------------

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


# --- the data file ----------------------------------------------------------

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


# --- images -----------------------------------------------------------------

def image_size(path):
    data = path.read_bytes()
    if path.suffix.lower() == ".svg":
        m = re.search(rb'viewBox="\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)', data)
        if m:
            return round(float(m[1])), round(float(m[2]))
        w = re.search(rb'<svg[^>]*\swidth="([\d.]+)', data)
        h = re.search(rb'<svg[^>]*\sheight="([\d.]+)', data)
        if w and h:
            return round(float(w[1])), round(float(h[1]))
        die(f"can't read the size of {path}")
    if data[:2] == b"\xff\xd8":  # JPEG: find the start-of-frame segment
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                break
            marker = data[i + 1]
            if marker == 0xFF:
                i += 1
                continue
            if marker == 0xD8 or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            seg = int.from_bytes(data[i + 2:i + 4], "big")
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                          0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h = int.from_bytes(data[i + 5:i + 7], "big")
                w = int.from_bytes(data[i + 7:i + 9], "big")
                return w, h
            i += 2 + seg
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    die(f"can't read the size of {path} (use .jpg, .png or .svg)")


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


# --- main -------------------------------------------------------------------

def main():
    args = sys.argv[1:]
    check = "--check" in args
    args = [a for a in args if a != "--check"]
    if len(args) != 1:
        die("usage: bin/illustrate.py [--check] path/to/illustrations.toml")
    data_path = Path(args[0])
    data_text = data_path.read_text()
    try:
        data = tomllib.loads(data_text)
    except tomllib.TOMLDecodeError as e:
        die(f"{data_path}: {e}")
    base = data_path.parent
    src_path, out_path = base / data["source"], base / data["output"]
    meta_path = out_path.with_suffix(".yaml")
    front = data.get("front", {})
    figs = data.get("figure", [])

    lines = src_path.read_text().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    blocks = paragraphs(lines)
    first, last = body_limits(lines, blocks, front.get("stop_at", "Bibliography"))
    body_blocks = [b for b in blocks if b[0] >= first and b[1] <= last and placeable(lines, b)]
    texts = {b: norm(" ".join(lines[b[0] - 1:b[1]])) for b in body_blocks}

    head, chunks = figure_chunks(data_text)
    if len(chunks) != len(figs):
        die(f"{data_path}: every [[figure]] header must be on a line of its own")

    errors, placed = [], []
    for n, (fig, chunk) in enumerate(zip(figs, chunks), 1):
        name = f"figure {n} ({fig.get('file', 'no file')})"
        for key in ("file", "alt", "caption"):
            if not fig.get(key):
                errors.append(f"{name}: missing `{key}`")
        fig.setdefault("layout", "center")
        if fig["layout"] not in LAYOUTS:
            errors.append(f"{name}: layout must be one of {', '.join(LAYOUTS)}")
        width = fig.get("width")
        if width is not None and not (re.fullmatch(r"\d+(\.\d+)?%", str(width))
                                      and 0 < float(str(width)[:-1]) <= MAX_WIDTH):
            errors.append(f'{name}: width must be a percentage of the column, at most {MAX_WIDTH}%')
        where = fig.get("where", "after")
        if where not in ("after", "before"):
            errors.append(f'{name}: where must be "after" or "before"')
        anchor = norm(fig.get("anchor", ""))
        if anchor:
            hits = [b for b in body_blocks if anchor in texts[b]]
            if len(hits) != 1:
                old = fig.get("line")
                was = f" (Before this change it followed line {old}.)" if isinstance(old, int) else ""
                if not hits and any(anchor in norm(" ".join(lines[b[0] - 1:b[1]])) for b in blocks):
                    errors.append(f"{name}: the anchor is outside the essay body "
                                  "(header, bibliography or notes)")
                elif not hits:
                    errors.append(f"{name}: anchor not found; its paragraph was edited or "
                                  f"removed, so copy a new anchor from the essay.{was}")
                else:
                    errors.append(f"{name}: anchor matches {len(hits)} paragraphs "
                                  f"(lines {', '.join(str(b[0]) for b in hits)}); make it longer")
                continue
            block = hits[0]
        elif isinstance(fig.get("line"), int):
            at = fig["line"] + (1 if where == "before" else 0)
            found = [b for b in body_blocks if b[0] <= at <= b[1]]
            if not found:
                errors.append(f"{name}: line {fig['line']} is not in a body paragraph")
                continue
            block = found[0]
            words = texts[block].split()
            k = ANCHOR_WORDS
            while k < len(words) and sum(" ".join(words[:k]) in texts[b] for b in body_blocks) > 1:
                k += 1
            anchor = " ".join(words[:k])
            chunk = set_key(chunk, "anchor", toml_str(anchor), after="line")
        else:
            errors.append(f"{name}: give an `anchor` (or a `line` to take one from)")
            continue
        line = block[1] if where == "after" else block[0] - 1
        if fig.get("line") != line:
            if isinstance(fig.get("line"), int):
                print(f"illustrate: {name}: line {fig['line']} -> {line}")
            chunk = set_key(chunk, "line", str(line))
        chunks[n - 1] = chunk
        img = base / fig.get("file", "")
        if fig.get("file") and not img.is_file():
            errors.append(f"{name}: no such image {img}")
            continue
        placed.append((line, n, fig, img))
    if errors:
        die("\n  ".join([f"{data_path}: {len(errors)} problem(s):"] + errors))

    # the illustrated copy: header, settings, then the body with its figures
    out = lines[:first - 1]
    out += [f"<!-- GENERATED by bin/illustrate.py from {data['source']} and "
            f"{data_path.name}: do not edit. -->", ""]
    inserts = {}
    for line, n, fig, img in sorted(placed, key=lambda p: (p[0], p[1])):
        inserts.setdefault(line, []).append(figure_html(fig, image_size(img), eager=n == 1))
    for fig_lines in inserts.get(first - 1, []):  # before the first body paragraph
        out += fig_lines + [""]
    for i in range(first, len(lines) + 1):
        out.append(lines[i - 1])
        for fig_lines in inserts.get(i, []):
            if out[-1].strip():
                out.append("")
            out.extend(fig_lines)
            if i < len(lines) and lines[i].strip():
                out.append("")
    out_text = "\n".join(out) + "\n"
    meta = [f"{key}: {toml_str(norm(front[key]))}" for key in ("css", "colophon") if front.get(key)]
    meta_text = ("\n".join([f"# GENERATED by bin/illustrate.py from {data_path.name}: do not edit."]
                           + meta) + "\n") if meta else None
    new_data = head + "".join(chunks)

    stale = []
    if new_data != data_text:
        stale.append(str(data_path))
    if not out_path.exists() or out_path.read_text() != out_text:
        stale.append(str(out_path))
    if meta_text is not None and (not meta_path.exists() or meta_path.read_text() != meta_text):
        stale.append(str(meta_path))
    if check:
        if stale:
            die("out of date: " + ", ".join(stale) + " (run `make pages`)")
        return
    if new_data != data_text:
        data_path.write_text(new_data)
    if str(meta_path) in stale:
        meta_path.write_text(meta_text)
    if str(out_path) in stale:
        out_path.write_text(out_text)
        print(f"illustrate: wrote {out_path} ({len(placed)} figures)")


if __name__ == "__main__":
    main()
