# Gatilab Serif

Gatilab Serif 0.200 is a text serif companion to Gatilab Sans. It ships as a separate upright and a drawn italic, each variable from 300 to 900. The family uses a single-storey lowercase *g* by default, including its accented forms. The double-storey drawing is available in both styles through OpenType `ss03`.

- [Interactive demo (download and open locally)](proof/index.html)
- [Desktop and web kit](dist/Gatilab-Serif-0.200.zip)
- [Before and after, 0.100 and 0.200](proof/Gatilab-Serif-0.100-vs-0.200.png)
- [Pairing, weights and comparison specimen](proof/Gatilab-Serif-Specimen.pdf)
- [Pairing proof](proof/Gatilab-Serif-Pairing.png)
- [Installation and web CSS](USAGE.txt)

## Design and provenance

The base is Adobe’s [Source Serif 4.005](https://github.com/adobe-fonts/source-serif/tree/2823e993c53fca27c5c8749f529b56a5a7c77b6b), designed by Frank Grießhammer. The build fixes the optical size at the 12-point text cut and scales its design grid to sit with Gatilab Sans. At Regular, both families have a cap height of 1441 units on a 2048-unit em. Their nominal x-heights are 1069 for Serif and 1068 for Sans. The typographic ascender, descender and line gap are identical (1919, −427, 0). Individual letter widths remain specific to each design.

The *g* is a new drawing with a short entry stroke, an open descender and a bowl whose contrast follows the weight of the serif *o*. A narrower, slanted construction is used for the italic. The capital *R* keeps its serif stem and bowl and takes a sweeping, cut-ended leg. Faceted dots connect the lowercase *i* and *j*, the dot accent and punctuation. The inherited layout retains pair kerning, mark attachment, ligatures, fractions and alternate figure styles. The italic alternate ampersand is available under `ss04`.

Full desktop and full web coverage is 919 mapped code points upright and 918 italic, including Latin, Greek and Cyrillic. Only the upright contains U+1F16C RAISED MR SIGN. The small Latin web subsets cover a selection of Western European text. For connected text using stacked diacritics or extended Latin transliteration, use `fonts-full.css`.

## Geometry in 0.200

The round letters use tangent-matched arcs. The upright *O* and *o* have more even stroke contrast, and the italic rings follow a slanted axis. The *c* and *C* open into clipped nibs. The crossbar of *e* rises gently in upright and more steeply in italic. In *Q*, a tapered stroke crosses the counter, sweeps under the bowl and turns back up. A weight-dependent kerning correction clears the following *J* and, in upright, *j*. The *r* and upright *a* repeat the nib cut. The upright *b d p q* retain their original stem joins while the exposed halves of their bowls follow circular arcs.

The previous [0.100 kit](dist/Gatilab-Serif-0.100.zip) is preserved for comparison.

## Editable sources and build

The two upstream variable masters, the exact revision and the original license are retained in [vendor/source-serif](vendor/source-serif). [source/drawings.py](source/drawings.py) and [source/rounds.py](source/rounds.py) contain the editable letter constructions. [source/build.py](source/build.py) generates the compatible weight masters, alternates, naming, metrics, glyph layout and web assets. It checks the two vendor file digests before building.

Using Python 3.12 and the versions in `requirements.txt`:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python source/build.py
.venv/bin/python source/verify.py
```

To recreate the PDF and PNG, install Playwright and its Chromium browser, place the Gatilab Sans project beside this folder, then run `source/proof.py` using the same Python environment. The proof uses its sibling's WOFF2 files. The Serif build and release kit stand on their own.

## License

[SIL Open Font License 1.1](OFL.txt), with notices for Adobe and the Gatilab Serif Project Authors. Adobe reserves the upstream font name “Source”.
