#!/usr/bin/env python3
"""
Build chunked woff2 + CSS for BabelStone Erjian webfonts.

Splits BabelStoneErjian1.ttf / BabelStoneErjian2.ttf into 256-codepoint woff2
chunks so browsers download only the blocks they actually need via CSS
unicode-range.

Usage:
    python build.py              # build all chunks for both variants
    python build.py --force      # rebuild existing chunk files
    python build.py --jobs 4     # parallel workers (default: CPU count)
"""

import argparse
import logging
from multiprocessing import Pool, cpu_count
from pathlib import Path

from fontTools import subset as ft_subset
from fontTools.ttLib import TTFont

# Suppress fontTools chatter about unrecognised tables
logging.getLogger("fontTools").setLevel(logging.ERROR)

# ── Config ─────────────────────────────────────────────────────────────────────

CHUNK_SIZE = 0x100  # 256 codepoints per chunk; matches Google's Noto CJK approach

ROOT      = Path(__file__).parent
SRC_DIR   = ROOT / "src"
FONTS_DIR = ROOT / "fonts"
CSS_PATH  = ROOT / "babelstone-erjian.css"

FONT_VARIANTS = {
    "erjian1": {
        "file": "BabelStoneErjian1.ttf",
        "prefix": "erjian1",
        "family": "BabelStone Erjian 1",
        "header": "Font: BabelStone Erjian 1  https://www.babelstone.co.uk/Fonts/Erjian.html",
    },
    "erjian2": {
        "file": "BabelStoneErjian2.ttf",
        "prefix": "erjian2",
        "family": "BabelStone Erjian 2",
        "header": "Font: BabelStone Erjian 2  https://www.babelstone.co.uk/Fonts/Erjian.html",
    },
}

# ── Core build ─────────────────────────────────────────────────────────────────

def scan_cmap(ttf_path: Path) -> set[int]:
    tt = TTFont(str(ttf_path), lazy=True)
    cmap = tt.getBestCmap()
    result = set(cmap.keys()) if cmap else set()
    tt.close()
    return result


def _build_chunk_worker(args: tuple) -> tuple[str, int]:
    """Worker function for multiprocessing: returns (chunk_name, file_size_bytes)."""
    ttf_path_str, codepoints, out_path_str = args
    out_path = Path(out_path_str)

    options = ft_subset.Options()
    options.flavor = "woff2"
    options.layout_features = []  # drop OT layout; not needed for simple glyph display
    options.name_IDs = [1, 2, 4]
    options.drop_tables += ["DSIG", "morx", "prop", "GDEF", "GPOS", "GSUB"]

    font = ft_subset.load_font(ttf_path_str, options)
    subsetter = ft_subset.Subsetter(options=options)
    subsetter.populate(unicodes=sorted(codepoints))
    subsetter.subset(font)
    ft_subset.save_font(font, out_path_str, options)
    font.close()

    return out_path.name, out_path.stat().st_size


def unicode_range_str(start: int) -> str:
    end = start + CHUNK_SIZE - 1
    if end <= 0xFFFF:
        return f"U+{start:04X}-{end:04X}"
    return f"U+{start:05X}-{end:05X}"


def build_font(
    ttf_path: Path,
    prefix: str,
    family: str,
    force: bool,
    jobs: int,
) -> list[tuple[str, str]]:
    """Chunk a TTF/OTF into woff2 files and return (chunk_name, css_rule) pairs."""
    if not ttf_path.exists():
        print(f"  WARNING: {ttf_path.name} not found, skipping.")
        return []

    print(f"\n── {ttf_path.name} {'─' * (50 - len(ttf_path.name))}")
    all_cps = scan_cmap(ttf_path)
    print(f"  Cmap: {len(all_cps):,} codepoints")

    chunk_map: dict[int, set[int]] = {}
    for cp in all_cps:
        chunk_start = (cp // CHUNK_SIZE) * CHUNK_SIZE
        chunk_map.setdefault(chunk_start, set()).add(cp)

    print(f"  Chunks with glyphs: {len(chunk_map)}")
    FONTS_DIR.mkdir(exist_ok=True)

    tasks = []
    skip_count = 0
    for chunk_start, cps in sorted(chunk_map.items()):
        out_path = FONTS_DIR / f"{prefix}-{chunk_start:06x}.woff2"
        if out_path.exists() and not force:
            skip_count += 1
        else:
            tasks.append((str(ttf_path), cps, str(out_path)))

    if skip_count:
        print(f"  Skipping {skip_count} existing chunks (use --force to rebuild).")

    if tasks:
        print(f"  Building {len(tasks)} chunks with {jobs} worker(s) …")
        with Pool(processes=jobs) as pool:
            for i, (chunk_name, size) in enumerate(pool.imap_unordered(_build_chunk_worker, tasks), 1):
                if i % 50 == 0 or i == len(tasks):
                    print(f"  [{i:4d}/{len(tasks)}] {chunk_name}  {size // 1024} KB")

    result = []
    for chunk_start in sorted(chunk_map):
        chunk_name = f"{prefix}-{chunk_start:06x}.woff2"
        rule = (
            "@font-face {\n"
            f"  font-family: '{family}';\n"
            "  font-style: normal;\n"
            "  font-weight: 400;\n"
            "  font-display: swap;\n"
            f"  src: url('fonts/{chunk_name}') format('woff2');\n"
            f"  unicode-range: {unicode_range_str(chunk_start)};\n"
            "}"
        )
        result.append((chunk_name, rule))
    return result


def build_all(force: bool, jobs: int):
    sections: list[str] = []
    total_rules = 0
    for config in FONT_VARIANTS.values():
        rules = build_font(
            SRC_DIR / config["file"],
            prefix=config["prefix"],
            family=config["family"],
            force=force,
            jobs=jobs,
        )
        if not rules:
            continue
        total_rules += len(rules)
        block = f"/* {config['header']} */\n\n" + "\n\n".join(rule for _, rule in rules)
        sections.append(block)

    header = (
        "/* BabelStone Erjian Webfonts — chunked woff2 for 二簡字 display\n"
        " * Upstream: https://www.babelstone.co.uk/Fonts/Erjian.html\n"
        " * Generated CSS, do not edit manually.\n"
        " * Chunk size: 256 codepoints (U+xx00–U+xxFF per file)\n"
        " */\n\n"
    )
    content = header + "\n\n".join(sections) + "\n"
    CSS_PATH.write_text(content, encoding="utf-8")
    print(f"\nCSS → {CSS_PATH}  ({total_rules} @font-face rules)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true", help="Rebuild existing chunk files")
    ap.add_argument("--jobs", type=int, default=cpu_count(), metavar="N",
                    help=f"Parallel workers (default: {cpu_count()})")
    args = ap.parse_args()

    build_all(force=args.force, jobs=args.jobs)
    print("\nDone.")


if __name__ == "__main__":
    main()
