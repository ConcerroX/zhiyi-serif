"""Compare per-side ink-bbox expansion of author-bolded vs Regular.

For each glyph we report the bbox delta on each side (author - regular).
Left/right deltas reflect horizontal (X) expansion; bottom/top reflect
vertical (Y) expansion. If the author applied a uniform/anisotropic outline
offset, these deltas should be roughly constant per axis across glyphs.
"""

import sys

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

# Horizontal-stroke, vertical-stroke, and mixed glyphs.
CHARS = "一丨二三〡十丁王口田中人大木川上下日月田目"


def bbox(glyph_set, name):
    pen = BoundsPen(glyph_set)
    glyph_set[name].draw(pen)
    return pen.bounds


def main(regular_path, author_path):
    reg = TTFont(regular_path)
    auth = TTFont(author_path)
    reg_cmap = reg.getBestCmap()
    reg_set = reg.getGlyphSet()
    auth_set = auth.getGlyphSet()

    xs, ys = [], []
    print(f"{'chr':>3} {'U+':>7}  {'dL':>4} {'dR':>4} {'dB':>4} {'dT':>4}   "
          f"{'|X|':>5} {'|Y|':>5}")
    print("-" * 60)
    for ch in CHARS:
        cp = ord(ch)
        name = reg_cmap.get(cp)
        if name is None:
            print(f"{ch:>3} {cp:>7X}  (missing)")
            continue
        rb = bbox(reg_set, name)
        ab = bbox(auth_set, name)
        if rb is None or ab is None:
            print(f"{ch:>3} {cp:>7X}  (no ink)")
            continue
        rl, rb_, rr, rt = rb
        al, ab_, ar, at = ab
        dl, dr = rl - al, ar - rr   # positive => author expanded outward
        db, dt = rb_ - ab_, at - rt
        mx = (abs(dl) + abs(dr)) / 2
        my = (abs(db) + abs(dt)) / 2
        xs.append(mx)
        ys.append(my)
        print(f"{ch:>3} {cp:>7X}  {dl:>4.1f} {dr:>4.1f} {db:>4.1f} {dt:>4.1f}   "
              f"{mx:>5.2f} {my:>5.2f}")
    print("-" * 60)
    print(f"mean |X| offset = {sum(xs)/len(xs):.3f} units "
          f"({sum(xs)/len(xs)/2048*100:.3f}% em)")
    print(f"mean |Y| offset = {sum(ys)/len(ys):.3f} units "
          f"({sum(ys)/len(ys)/2048*100:.3f}% em)")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
