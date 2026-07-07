# BabelStone Erjian Webfonts

Chunked woff2 webfonts for BabelStone Erjian 1 & 2 (二簡字 / Second-round
Simplified Chinese Characters), generated from the upstream TTF releases.

```html
<link rel="stylesheet" href="./babelstone-erjian.css">
```

```css
body {
  font-family: 'BabelStone Erjian 1', sans-serif;
}
```

The CSS uses 256-codepoint `unicode-range` chunks, so browsers only download
the blocks needed by the page. Erjian 1 and Erjian 2 are two alternate glyph
designs for the same character repertoire (8,423 codepoints each), published
as separate font-families so a page can pick either or both.

- Upstream: https://www.babelstone.co.uk/Fonts/Erjian.html
- Upstream version: Erjian 1 v1.1.6 / Erjian 2 v1.1.12 (September 1, 2023)
- Font license: see `LICENSE` (free for personal/commercial use; web hosting permitted)
- Package scripts license: MIT
- Generated woff2 chunks: 338 (169 per variant)

## Rebuilding

```bash
pip install fontTools brotli
python build.py            # build all chunks
python build.py --force    # rebuild existing chunks
```

Source TTFs live in `src/`; chunked woff2 output goes to `fonts/`.
