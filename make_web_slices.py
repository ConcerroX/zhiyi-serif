"""Slice one font variant into per-bucket WOFF2 subsets + a unicode-range CSS.

Buckets come from google_buckets.json (cp -> "LOCALE:index", priority HK>TC>
JP>SC>KR). Every codepoint the font has maps to its Google bucket; buckets
holding fewer than --min-bucket of the font's chars are merged into the extras
pool (avoids tiny 1-char slices from sparsely-represented buckets). Codepoints
with no bucket entry (mostly CJK Ext-A/B) also go to extras. Extras are chunked
into --extras-chunk pieces.

For each slice the variant TTF is subset to that slice's codepoints and written
as <outdir>/<label>.woff2; the family CSS (label -> unicode-range) is written to
<outdir>/<name>.css. Single-item slices are produced in parallel processes.

Usage:
  python make_web_slices.py <variant.ttf> <family> <outdir> \
         [--buckets google_buckets.json] [--extras-chunk 400] \
         [--min-bucket 30] [--workers N]
"""

import argparse
import io
import json
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

_DATA = b""
_OUT = ""


def load_buckets(path):
    return json.load(open(path, encoding="utf-8"))["buckets"]


def assign(cmap_cps, bucketmap, extras_chunk, min_bucket):
    by_key = {}
    extras = []
    for cp in cmap_cps:
        key = bucketmap.get(str(cp))
        if key is None:
            extras.append(cp)
        else:
            by_key.setdefault(key, []).append(cp)

    slices = []
    for key, cps in by_key.items():
        if len(cps) < min_bucket:
            extras.extend(cps)
        else:
            slices.append((key.replace(":", "-"), sorted(cps)))
    slices.sort()

    extras.sort()
    for i in range(0, len(extras), extras_chunk):
        slices.append((f"X-{i // extras_chunk:03d}", extras[i:i + extras_chunk]))
    return slices


def subset_woff2(ttf_bytes, unicodes):
    font = TTFont(io.BytesIO(ttf_bytes))
    options = subset.Options()
    options.flavor = "woff2"
    subsetter = subset.Subsetter(options=options)
    subsetter.populate(unicodes=unicodes)
    subsetter.subset(font)
    buf = io.BytesIO()
    font.flavor = "woff2"
    font.save(buf)
    return buf.getvalue()


def ur_format(cps):
    cps = sorted(cps)
    parts = []
    i = 0
    while i < len(cps):
        a = b = cps[i]
        while i + 1 < len(cps) and cps[i + 1] == b + 1:
            i += 1
            b = cps[i]
        parts.append(f"U+{a:X}" if a == b else f"U+{a:X}-{b:X}")
        i += 1
    return ",".join(parts)


def _init(data, out):
    global _DATA, _OUT
    _DATA = data
    _OUT = out


def _worker(slice_item):
    label, cps = slice_item
    data = subset_woff2(_DATA, cps)
    (Path(_OUT) / f"{label}.woff2").write_bytes(data)
    return label, cps, len(data)


def slice_variant(ttf_path, family, outdir, buckets="google_buckets.json",
                  extras_chunk=400, min_bucket=30, workers=None):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    name = out.name

    ttf_bytes = Path(ttf_path).read_bytes()
    cmap_cps = set(TTFont(io.BytesIO(ttf_bytes)).getBestCmap())
    slices = assign(cmap_cps, load_buckets(buckets), extras_chunk, min_bucket)
    print(f"{name}: {len(slices)} slices, {len(cmap_cps)} cps", flush=True)

    if workers is None:
        workers = os.cpu_count() or 1
    workers = max(1, min(workers, len(slices)))

    results = []
    if workers == 1:
        _init(ttf_bytes, str(out))
        iterator = map(_worker, slices)
        for n, r in enumerate(iterator, 1):
            results.append(r)
            if n % 50 == 0 or n == len(slices):
                print(f"  {n}/{len(slices)}", flush=True)
    else:
        with ProcessPoolExecutor(max_workers=workers, initializer=_init,
                                 initargs=(ttf_bytes, str(out))) as ex:
            for n, r in enumerate(ex.map(_worker, slices, chunksize=4), 1):
                results.append(r)
                if n % 90 == 0 or n == len(slices):
                    print(f"  {n}/{len(slices)}", flush=True)

    css = []
    total = 0
    for label, cps, size in results:
        total += size
        css.append(
            f"@font-face{{font-family:'{family}';font-style:normal;"
            f"font-weight:400;font-display:swap;"
            f"src:url('{label}.woff2') format('woff2');"
            f"unicode-range:{ur_format(cps)};}}"
        )
    (out / f"{name}.css").write_text("\n".join(css) + "\n", encoding="utf-8")
    print(f"{name}: total woff2 {total / 1024 / 1024:.1f} MB across {len(slices)} slices")
    return len(slices), total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ttf")
    ap.add_argument("family")
    ap.add_argument("outdir")
    ap.add_argument("--buckets", default="google_buckets.json")
    ap.add_argument("--extras-chunk", type=int, default=400)
    ap.add_argument("--min-bucket", type=int, default=30)
    ap.add_argument("--workers", type=int, default=None)
    a = ap.parse_args()
    slice_variant(a.ttf, a.family, a.outdir, a.buckets, a.extras_chunk,
                  a.min_bucket, a.workers)


if __name__ == "__main__":
    main()
