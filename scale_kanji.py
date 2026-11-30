"""Scale Han + Kana glyphs uniformly about the em-box centre.

Reproduces the author's `_報刊版`: every Han/Kana glyph is scaled by ~1.015
(+1.5%) about the em-box centre; Latin, punctuation, fullwidth and everything
else are left untouched. The centre is (advance/2, (usWinAscent-usWinDescent)/2)
-- for this font (1024, 615.5). Advance widths are kept; LSB is reset to the new
left edge. Only simple glyphs are scaled; composites inherit scaled components.
"""

import argparse
import math

from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates


def is_han_kana(cp):
    # Han ideographs (all planes incl. Ext G/H)
    if (0x3400 <= cp <= 0x4DBF or 0x4E00 <= cp <= 0x9FFF
            or 0xF900 <= cp <= 0xFAFF or 0x20000 <= cp <= 0x3FFFF):
        return True
    # Kana letters only (the author skips combining marks 3099-309C,
    # iteration marks 309D-309E / 30FD-30FE, 30A0, 30FB, 30FC, 30FF)
    if 0x3041 <= cp <= 0x3096 or cp == 0x309F or 0x30A1 <= cp <= 0x30FA:
        return True
    if 0x31F0 <= cp <= 0x31FF or 0x1B000 <= cp <= 0x1B16F:   # kana ext
        return True
    # CJK radicals / Kangxi / supplements / strokes
    if 0x2E80 <= cp <= 0x2FD5 or 0x31C0 <= cp <= 0x31E5:
        return True
    # a few CJK symbols the author scales (々 〆 ヽ marks etc.)
    if cp in (0x3005, 0x3006, 0x303B, 0x303D):
        return True
    # enclosed / circled / squared ideographic forms
    if 0x2460 <= cp <= 0x24FF or 0x2776 <= cp <= 0x277F or 0x3200 <= cp <= 0x33FF:
        return True
    return False


def em_center(font):
    os2 = font["OS/2"]
    upem = font["head"].unitsPerEm
    ax = upem / 2.0
    ay = (os2.usWinAscent - os2.usWinDescent) / 2.0
    return ax, ay


def scale_font(src, dst, scale):
    font = TTFont(src)
    glyf = font["glyf"]
    hmtx = font["hmtx"]
    cmap = font.getBestCmap()
    ax, ay = em_center(font)

    # glyphs to scale: those reachable from a Han/Kana codepoint
    targets = set()
    for cp, name in cmap.items():
        if is_han_kana(cp):
            targets.add(name)

    done = 0
    skipped_comp = 0
    for name in targets:
        if name not in glyf:
            continue
        glyph = glyf[name]
        if glyph.isComposite():
            skipped_comp += 1
            continue
        if glyph.numberOfContours <= 0:
            continue
        new = []
        for x, y in glyph.coordinates:
            nx = ax + (x - ax) * scale
            ny = ay + (y - ay) * scale
            new.append((int(round(nx)), int(round(ny))))
        glyph.coordinates = GlyphCoordinates(new)
        try:
            glyph.recalcBounds(glyf)
        except Exception:
            pass
        advance = hmtx[name][0]
        hmtx.metrics[name] = (advance, min(x for x, _ in new))
        done += 1

    font.save(dst)
    print(f"scaled {done} Han/Kana glyphs by {scale} about ({ax:.1f},{ay:.1f}), "
          f"skipped {skipped_comp} composites -> {dst}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--scale", type=float, default=1.015)
    a = ap.parse_args()
    scale_font(a.src, a.dst, a.scale)
