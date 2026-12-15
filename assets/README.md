# Bundled typography

[霞鹜 975 圆体 / LXGW 975 Yuan SC, release 26.07.26](https://github.com/lxgw/975Yuan/releases/tag/26.07.26) provides both Chinese and Latin glyphs. The font files are distributed under the [SIL Open Font License 1.1](fonts/OFL.txt). The copyright notices and reserved font names are in the same file.

- `fonts/LXGW975YuanSC-400W.ttf` and `fonts/LXGW975YuanSC-700W.ttf` are unmodified release files. Pillow loads these directly for normal text and headings, respectively.
- `views/studio/fonts/Yuan-400.woff2` and `Yuan-700.woff2` are web-only subsets of those files. They were built with FontTools and Brotli, without hinting, for the plugin editor. They include static interface text, basic Latin, common punctuation and the first level of GB 2312. Browser fallback covers additional characters where available.

Neither the bot nor the editor fetches fonts from a third-party server.
