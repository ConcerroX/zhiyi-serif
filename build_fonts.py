"""Build every font variant from the (hand-edited) Regular source.

For each variant emit into dist/:
  zhiyisong-<v>.ttf          installable font
  zhiyisong-<v>-web.tar      unicode-range sliced woff2 set + <v>.css

Optional (--whole-woff2): also a single whole-font zhiyisong-<v>.woff2 (brotli
compression of the full CJK font is slow, ~5 min each, so it is off by default;
the web slices in the tar are what browsers actually load).

Variants: regular, print (Han/Kana x1.015), screen (anisotropic bold),
screen-print (bold then scaled).

Run: uv run python build_fonts.py               (fast: TTF + web tars)
     uv run python build_fonts.py --whole-woff2 (also whole-font woff2, slow)
     uv run python build_fonts.py --no-web      (TTF only)
"""

import argparse
import shutil
import tarfile
import time
from pathlib import Path

from fontTools.ttLib import TTFont

import embolden_pointwise as embolden
import make_web_slices as web
import scale_kanji as scaler

DIST = Path("dist")
WORK = DIST / "_work"

FAMILIES = {
    "zhiyisong-regular": "ZhiyiSong",
    "zhiyisong-print": "ZhiyiSong Print",
    "zhiyisong-screen": "ZhiyiSong Screen",
    "zhiyisong-screen-print": "ZhiyiSong ScreenPrint",
}


def find_base():
    for path in sorted(Path(".").glob("*-Regular.ttf")):
        if "_" not in path.stem:
            return path
    raise SystemExit("Regular source TTF not found")


def to_woff2(ttf_path, out_path):
    size_mb = Path(ttf_path).stat().st_size / 1024 / 1024
    print(f"    compressing {ttf_path.name} ({size_mb:.1f} MB) -> woff2 "
          f"(brotli, slow)...", flush=True)
    t0 = time.perf_counter()
    font = TTFont(str(ttf_path))
    font.flavor = "woff2"
    font.save(str(out_path))
    print(f"    done in {time.perf_counter() - t0:.0f}s: {out_path.name} "
          f"{out_path.stat().st_size / 1024 / 1024:.1f} MB", flush=True)


def emit(ttf_path, name, whole_woff2):
    ttf_out = DIST / f"{name}.ttf"
    if Path(ttf_path).resolve() != ttf_out.resolve():
        shutil.copyfile(ttf_path, ttf_out)
    print(f"    {ttf_out.name}: {ttf_out.stat().st_size / 1024 / 1024:.1f} MB",
          flush=True)
    if whole_woff2:
        to_woff2(ttf_path, DIST / f"{name}.woff2")


def make_tar(src_dir, tar_path):
    with tarfile.open(tar_path, "w") as tar:
        for p in sorted(src_dir.iterdir()):
            tar.add(p, arcname=p.name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-web", action="store_true", help="skip web slicing")
    ap.add_argument("--whole-woff2", action="store_true",
                    help="also emit whole-font woff2 (slow)")
    a = ap.parse_args()

    base = find_base()
    DIST.mkdir(exist_ok=True)
    WORK.mkdir(exist_ok=True)

    print(f"[regular] {base.name}", flush=True)
    emit(base, "zhiyisong-regular", a.whole_woff2)

    print("[print = x1.015]", flush=True)
    scaler.scale_font(str(base), str(WORK / "print.ttf"), 1.015)
    emit(WORK / "print.ttf", "zhiyisong-print", a.whole_woff2)

    print("[screen = embolden]", flush=True)
    embolden.embolden_font(str(base), str(WORK / "screen.ttf"), 2.0, 6.7, 2.0)
    emit(WORK / "screen.ttf", "zhiyisong-screen", a.whole_woff2)

    print("[screen-print = embolden then x1.015]", flush=True)
    scaler.scale_font(str(WORK / "screen.ttf"), str(WORK / "screen_print.ttf"), 1.015)
    emit(WORK / "screen_print.ttf", "zhiyisong-screen-print", a.whole_woff2)

    if not a.no_web:
        for name, family in FAMILIES.items():
            print(f"[web slice {name}]", flush=True)
            outdir = DIST / "web" / name
            if outdir.exists():
                shutil.rmtree(outdir)
            web.slice_variant(str(DIST / f"{name}.ttf"), family, str(outdir))
            tar_path = DIST / f"{name}-web.tar"
            make_tar(outdir, tar_path)
            print(f"    {tar_path.name}: {tar_path.stat().st_size / 1024 / 1024:.1f} MB",
                  flush=True)


if __name__ == "__main__":
    main()
