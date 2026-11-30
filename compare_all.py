"""Full-face comparison: emboldened vs the author's bolded variant.

Aligns glyphs by Unicode codepoint (both fonts share the same cmap), then
reports the distribution of per-side ink-bbox residuals (|ours - author|) and
the worst offenders, grouped by Unicode block.
"""

import argparse
import statistics
import sys

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont


def bbox_cache(font):
    gs = font.getGlyphSet()
    cmap = font.getBestCmap()
    cache = {}

    def get(cp):
        if cp in cache:
            return cache[cp]
        name = cmap.get(cp)
        if name is None:
            cache[cp] = None
            return None
        pen = BoundsPen(gs)
        try:
            gs[name].draw(pen)
        except Exception:
            cache[cp] = None
            return None
        cache[cp] = pen.bounds
        return pen.bounds

    return get


def block_of(cp):
    if cp <= 0x7F:
        return "ASCII/Latin basic"
    if 0xA0 <= cp <= 0xFF:
        return "Latin-1 Supplement"
    if 0x2000 <= cp <= 0x206F:
        return "General Punctuation"
    if 0x3000 <= cp <= 0x303F:
        return "CJK Symbols/Punct"
    if 0x3040 <= cp <= 0x30FF:
        return "Kana"
    if 0x3400 <= cp <= 0x4DBF:
        return "CJK Ext-A"
    if 0x4E00 <= cp <= 0x9FFF:
        return "CJK Unified"
    if 0xAC00 <= cp <= 0xD7AF:
        return "Hangul"
    if 0xFF00 <= cp <= 0xFFEF:
        return "Fullwidth/Halfwidth"
    if 0xF900 <= cp <= 0xFAFF:
        return "CJK Compat"
    if 0x20000 <= cp <= 0x2FFFF:
        return "CJK Ext-B+"
    return "Other"


def pct(vals, q):
    if not vals:
        return 0.0
    s = sorted(vals)
    i = min(len(s) - 1, int(q * (len(s) - 1)))
    return s[i]


def main(ours_path, reg_path, author_path, top):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    except Exception:
        pass
    ours = TTFont(ours_path)
    reg = TTFont(reg_path)
    auth = TTFont(author_path)
    go, gr, ga = bbox_cache(ours), bbox_cache(reg), bbox_cache(auth)
    common = sorted(set(ours.getBestCmap()) & set(auth.getBestCmap())
                    & set(reg.getBestCmap()))

    mags = []
    per_side = {"left": [], "right": [], "bottom": [], "top": []}
    worst = []
    block_stats = {}
    skipped = 0

    for cp in common:
        ob, ab, rb = go(cp), ga(cp), gr(cp)
        if ob is None or ab is None:
            skipped += 1
            continue
        rl = abs(ob[0] - ab[0])
        rr = abs(ob[2] - ab[2])
        rb_ = abs(ob[1] - ab[1])
        rt = abs(ob[3] - ab[3])
        mag = max(rl, rr, rb_, rt)
        mags.append(mag)
        per_side["left"].append(rl)
        per_side["right"].append(rr)
        per_side["bottom"].append(rb_)
        per_side["top"].append(rt)
        # how much the AUTHOR moved the glyph vs source, and how much WE did
        auth_d = max(abs(ab[0] - rb[0]), abs(ab[2] - rb[2]),
                     abs(ab[1] - rb[1]), abs(ab[3] - rb[3])) if rb else 0
        ours_d = max(abs(ob[0] - rb[0]), abs(ob[2] - rb[2]),
                     abs(ob[1] - rb[1]), abs(ob[3] - rb[3])) if rb else 0
        worst.append((mag, cp, rl, rr, rb_, rt, auth_d, ours_d))

        blk = block_of(cp)
        st = block_stats.setdefault(blk, [0, 0.0, 0, 0.0])  # n, sum_mag, n_le1, max
        st[0] += 1
        st[1] += mag
        if mag <= 1.0:
            st[2] += 1
        if mag > st[3]:
            st[3] = mag

    n = len(mags)
    print(f"compared {n} codepoints, skipped(empty/missing) {skipped}")
    print(f"per-glyph max-side residual (font units):")
    print(f"  mean={statistics.mean(mags):.2f}  median={statistics.median(mags):.2f}  "
          f"p90={pct(mags,0.90):.1f}  p95={pct(mags,0.95):.1f}  "
          f"p99={pct(mags,0.99):.1f}  max={max(mags):.1f}")
    for thr in (0.5, 1, 2, 3, 5, 10):
        c = sum(1 for m in mags if m <= thr)
        print(f"  <= {thr:>4} units: {c:6d}  ({c/n*100:5.2f}%)")
    print("per-side mean |residual|:")
    for k, v in per_side.items():
        print(f"  {k:>6}: mean={statistics.mean(v):.3f}  p99={pct(v,0.99):.1f}  max={max(v):.1f}")

    print("\nby Unicode block (n, mean_max, %<=1, max):")
    for blk, (bn, bsum, ble1, bmax) in sorted(block_stats.items(),
                                              key=lambda kv: -kv[1][0]):
        print(f"  {blk:<22} n={bn:6d}  mean={bsum/bn:6.2f}  "
              f"<=1: {ble1/bn*100:5.2f}%  max={bmax:.1f}")

    worst.sort(reverse=True)
    print(f"\nworst {top} glyphs (mag char |dL dR dB dT| authorMove ourMove):")
    for mag, cp, rl, rr, rb_, rt, ad, od in worst[:top]:
        print(f"  U+{cp:05X} {ascii(chr(cp)):>10}  mag={mag:5.1f}  "
              f"|{rl:.0f} {rr:.0f} {rb_:.0f} {rt:.0f}|  authMove={ad:.0f} ourMove={od:.0f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("ours")
    ap.add_argument("regular")
    ap.add_argument("author")
    ap.add_argument("--top", type=int, default=30)
    a = ap.parse_args()
    main(a.ours, a.regular, a.author, a.top)
