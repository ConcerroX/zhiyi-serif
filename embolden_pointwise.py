"""Point-wise anisotropic embolden for TrueType glyphs.

Unlike a boolean stroke+union, this never rebuilds the outline: it moves every
original contour point to the intersection of its two adjacent *offset* edges.
Point count, contour count, flags (on/off-curve) and topology are preserved, so
no region can be dropped on self-overlapping contours.

Each edge is pushed outward along its left normal by an anisotropic amount:
horizontal edges move by dy, vertical edges by dx, diagonals by (dx*nx, dy*ny).
A vertex is placed where the two offset edges intersect (so a right-angle corner
moves by (+-dx, +-dy) at once). Near-parallel edges fall back to the averaged
offset; an optional miter limit bounds extreme spikes.

Only simple glyphs are modified; composites left untouched inherit the
emboldened shapes of their base glyphs automatically. Assumes the TrueType
winding convention (outer contours clockwise, holes counter-clockwise), which
makes "left normal" point outward for outer contours and into holes.
"""

import argparse
import math

from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates


def left_normal(dx, dy):
    length = math.hypot(dx, dy)
    if length == 0.0:
        return None
    return (-dy / length, dx / length)


def moved_point(prev, cur, nxt, ox, oy):
    ein = (cur[0] - prev[0], cur[1] - prev[1])
    eout = (nxt[0] - cur[0], nxt[1] - cur[1])
    nin = left_normal(*ein)
    nout = left_normal(*eout)
    if nin is None and nout is None:
        return cur
    if nin is None:
        nin = nout
    if nout is None:
        nout = nin
    off_in = (ox * nin[0], oy * nin[1])
    off_out = (ox * nout[0], oy * nout[1])
    p1 = (cur[0] + off_in[0], cur[1] + off_in[1])
    p2 = (cur[0] + off_out[0], cur[1] + off_out[1])
    d = (p2[0] - p1[0], p2[1] - p1[1])
    denom = ein[0] * eout[1] - ein[1] * eout[0]
    if abs(denom) < 1e-9:
        return (cur[0] + (off_in[0] + off_out[0]) * 0.5,
                cur[1] + (off_in[1] + off_out[1]) * 0.5)
    t = (d[0] * eout[1] - d[1] * eout[0]) / denom
    return (p1[0] + t * ein[0], p1[1] + t * ein[1])


def embolden_contour(points, ox, oy, miter_limit):
    n = len(points)
    if n < 3:
        return list(points)
    out = []
    max_off = max(ox, oy)
    for i in range(n):
        prev = points[(i - 1) % n]
        cur = points[i]
        nxt = points[(i + 1) % n]
        try:
            np_ = moved_point(prev, cur, nxt, ox, oy)
        except Exception:
            np_ = cur
        # bound pathological spikes from near-tangent corners
        vx, vy = np_[0] - cur[0], np_[1] - cur[1]
        dist = math.hypot(vx, vy)
        cap = miter_limit * max_off
        if dist > cap and dist > 0:
            scale = cap / dist
            np_ = (cur[0] + vx * scale, cur[1] + vy * scale)
        out.append(np_)
    return out


def embolden_font(src, dst, ox, oy, miter_limit):
    font = TTFont(src)
    glyf = font["glyf"]
    hmtx = font["hmtx"]
    order = font.getGlyphOrder()
    done = 0
    skipped_comp = 0
    for name in order:
        if name not in glyf:
            continue
        glyph = glyf[name]
        if glyph.isComposite():
            skipped_comp += 1
            continue
        if glyph.numberOfContours <= 0:
            continue
        coords = list(glyph.coordinates)
        new_coords = list(coords)
        start = 0
        for end in glyph.endPtsOfContours:
            seg = coords[start:end + 1]
            new_seg = embolden_contour(seg, ox, oy, miter_limit)
            for j, (x, y) in enumerate(new_seg):
                new_coords[start + j] = (int(round(x)), int(round(y)))
            start = end + 1
        glyph.coordinates = GlyphCoordinates(new_coords)
        try:
            glyph.recalcBounds(glyf)
        except Exception:
            pass
        advance = hmtx[name][0]
        xmin = min(x for x, _ in new_coords)
        hmtx.metrics[name] = (advance, xmin)
        done += 1
        if done % 5000 == 0:
            print(f"  ...{done} glyphs", flush=True)
    font.save(dst)
    print(f"emboldened {done} simple glyphs, left {skipped_comp} composites "
          f"(dx={ox}, dy={oy}, miter_limit={miter_limit}) -> {dst}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--dx", type=float, default=2.0)
    ap.add_argument("--dy", type=float, default=6.7)
    ap.add_argument("--miter-limit", type=float, default=2.0)
    a = ap.parse_args()
    embolden_font(a.src, a.dst, a.dx, a.dy, a.miter_limit)
