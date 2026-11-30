"""Build every font variant from the (hand-edited) Regular source.

Emits, in dist/, an installable TTF and a WOFF2 for each variant:
  zhiyisong-regular             Regular as-is
  zhiyisong-print               Han/Kana scaled x1.015 (print variant)
  zhiyisong-screen              anisotropic bold (screen variant)
  zhiyisong-screen-print        bold, then scaled x1.015

The Regular TTF is the single source of truth; edits to it propagate to all
variants on the next build. Run: uv run python build_fonts.py
"""

import shutil
from pathlib import Path

from fontTools.ttLib import TTFont

import embolden_pointwise as embolden
import scale_kanji as scaler

DIST = Path("dist")
WORK = DIST / "_work"


def find_base():
    # The base file has no underscore variant marker, e.g. "<name>-Regular.ttf".
    for path in sorted(Path(".").glob("*-Regular.ttf")):
        if "_" not in path.stem:
            return path
    raise SystemExit("Regular source TTF not found")


def to_woff2(ttf_path, out_path):
    font = TTFont(str(ttf_path))
    font.flavor = "woff2"
    font.save(str(out_path))


def emit(ttf_path, name):
    """Publish one variant as both <name>.ttf and <name>.woff2 in dist/."""
    ttf_out = DIST / f"{name}.ttf"
    if Path(ttf_path).resolve() != ttf_out.resolve():
        shutil.copyfile(ttf_path, ttf_out)
    woff2_out = DIST / f"{name}.woff2"
    to_woff2(ttf_path, woff2_out)
    print(f"  {ttf_out.name}: {ttf_out.stat().st_size / 1024 / 1024:.1f} MB   "
          f"{woff2_out.name}: {woff2_out.stat().st_size / 1024 / 1024:.1f} MB")


def main():
    base = find_base()
    DIST.mkdir(exist_ok=True)
    WORK.mkdir(exist_ok=True)

    print("[regular]")
    emit(base, "zhiyisong-regular")

    print("[print = x1.015]")
    scaler.scale_font(str(base), str(WORK / "print.ttf"), 1.015)
    emit(WORK / "print.ttf", "zhiyisong-print")

    print("[screen = embolden]")
    embolden.embolden_font(str(base), str(WORK / "screen.ttf"), 2.0, 6.7, 2.0)
    emit(WORK / "screen.ttf", "zhiyisong-screen")

    print("[screen-print = embolden then x1.015]")
    scaler.scale_font(str(WORK / "screen.ttf"), str(WORK / "screen_print.ttf"), 1.015)
    emit(WORK / "screen_print.ttf", "zhiyisong-screen-print")


if __name__ == "__main__":
    main()
