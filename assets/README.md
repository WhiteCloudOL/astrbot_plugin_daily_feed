# Bundled typography

[霞鹜 975 圆体 / LXGW 975 Yuan SC, release 26.07.26](https://github.com/lxgw/975Yuan/releases/tag/26.07.26) provides Chinese and Latin glyphs. The font is distributed under the [SIL Open Font License 1.1](fonts/OFL.txt). The copyright notices and reserved font names are in the same file.

- `fonts/LXGW975YuanSC-400W.ttf.xz` is the original regular TTF compressed losslessly with XZ. The renderer verifies its SHA-256 digest and keeps one extracted copy in the plugin data cache. Headings use a same-color stroke.
- `views/studio/fonts/Yuan-400.woff2` is a browser-only subset of the same regular font, produced with FontTools and Brotli without hinting. It includes static interface text, basic Latin, common punctuation and the first level of GB 2312. Browser fallback covers additional characters where available.

Neither the editor nor the renderer downloads fonts. Optional user fonts stay in the [plugin data directory](../docs/en/usage.md#custom-report-font).
