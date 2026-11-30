"""Measure ink bounding boxes of representative CJK glyphs.

U+4E00 (one horizontal stroke) -> vertical ink extent approximates stroke thickness.
U+4E28 (one vertical stroke)   -> horizontal ink extent approximates stroke thickness.
"""

import sys

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

GLYPHS = {
    "U+4E00 (yi, horizontal)": 0x4E00,
    "U+4E28 (gun, vertical)": 0x4E28,
}


def measure(path):
    font = TTFont(path)
    cmap = font.getBestCmap()
    glyph_set = font.getGlyphSet()
    upem = font["head"].unitsPerEm
    print(f"\n{path}")
    print(f"  unitsPerEm = {upem}")
    for label, cp in GLYPHS.items():
        name = cmap.get(cp)
        if name is None:
            print(f"  {label}: MISSING")
            continue
        pen = BoundsPen(glyph_set)
        glyph_set[name].draw(pen)
        if pen.bounds is None:
            print(f"  {label}: no ink")
            continue
        xmin, ymin, xmax, ymax = pen.bounds
        print(
            f"  {label}: bbox=({xmin},{ymin},{xmax},{ymax}) "
            f"w={xmax - xmin} h={ymax - ymin}"
        )
    font.close()


if __name__ == "__main__":
    for p in sys.argv[1:]:
        measure(p)
