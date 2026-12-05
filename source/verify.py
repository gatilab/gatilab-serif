"""Validate the release files, variable outlines and OpenType layout across the axis."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path
from unicodedata import normalize
from zipfile import ZipFile

import uharfbuzz as hb
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.ttLib import TTFont

root = Path(__file__).resolve().parents[1]
dist = root / "dist"
for path in sorted(dist.glob("desktop/*ttf")):
    italic = "Italic" in path.name
    serif = TTFont(path)
    full = TTFont(dist / "web" / (path.stem + ".woff2"))
    latin = TTFont(dist / "web" / (path.stem + "-Latin.woff2"))
    assert serif["name"].getBestFamilyName() == "Gatilab Serif"
    assert serif["name"].getBestSubFamilyName() == ("Italic" if italic else "Regular")
    assert serif["head"].unitsPerEm == 2048
    assert (serif["OS/2"].sxHeight, serif["OS/2"].sCapHeight) == (1069, 1441)
    assert (serif["hhea"].ascent, serif["hhea"].descent, serif["hhea"].lineGap) == (
        1919,
        -427,
        0,
    )
    assert serif["OS/2"].fsSelection & (1 << 7)
    assert set(serif.getBestCmap()) == set(full.getBestCmap())
    assert set(latin.getBestCmap()) < set(full.getBestCmap())
    assert set(map(ord, "ÀÆÉßöøÿŒ")) <= set(latin.getBestCmap())
    for f in (serif, full, latin):
        assert [
            (a.axisTag, a.minValue, a.defaultValue, a.maxValue) for a in f["fvar"].axes
        ] == [("wght", 300, 400, 900)]
        assert [i.coordinates["wght"] for i in f["fvar"].instances] == list(
            range(300, 901, 100)
        )
        # Sanity-check every saved table, including variations, layout and names.
        for tag in f.reader.tables:
            f[tag]

    def shaper(f):
        buffer = BytesIO()
        flavor = f.flavor
        f.flavor = None
        f.save(buffer)
        f.flavor = flavor
        return hb.Font(hb.Face(buffer.getvalue()))

    hfonts = [shaper(f) for f in (serif, full, latin)]

    def shape(h, text, weight, features=None):
        h.set_variations({"wght": weight})
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(h, buf, features or {})
        return [
            (info.codepoint, p.x_advance, p.x_offset, p.y_offset)
            for info, p in zip(buf.glyph_infos, buf.glyph_positions)
        ]

    assert serif["name"].getDebugName(5) == "Version 0.200"
    previous = None
    for w in [300, 350, 400, 475, 500, 600, 700, 799, 800, 850, 899, 900]:
        gs = serif.getGlyphSet(location={"wght": w})
        pen = RecordingPen()
        gs["g"].draw(pen)
        assert sum(op == "closePath" for op, _ in pen.value) == 2
        assert pen.value != previous
        previous = pen.value
        text = "Agate, Rīga. 10:28 AV fi"
        for chars, fonts in [(text, hfonts[:2]), ("Agate ij. AV fi 0", hfonts)]:
            metric = [[(a, x, y) for _, a, x, y in shape(h, chars, w)] for h in fonts]
            assert all(v == metric[0] for v in metric)
        h = hfonts[0]
        for glyph, expected in {"o": 2, "O": 2, "e": 2, "C": 1, "c": 1, "Q": 3}.items():
            drawing = RecordingPen()
            gs[glyph].draw(drawing)
            assert sum(op == "closePath" for op, _ in drawing.value) == expected
        for letter in "éèçôÖŕĝ":
            assert shape(h, normalize("NFD", letter), w) == shape(h, letter, w)
        for char in "gğģĝǧḡ":
            default = shape(h, char, w)
            alt = shape(h, char, w, {"ss03": True})
            assert len(default) == len(alt) == 1 and default[0][0] != alt[0][0]
            assert default[0][1:] == alt[0][1:]
            assert shape(h, normalize("NFD", char), w) == default
            assert shape(h, normalize("NFD", char), w, {"ss03": True}) == alt
        assert shape(h, "AV", w, {"kern": True}) != shape(h, "AV", w, {"kern": False})
        assert len(shape(h, "ffi", w, {"liga": True})) < len(
            shape(h, "ffi", w, {"liga": False})
        )
        assert shape(h, "0", w, {"zero": True}) != shape(h, "0", w)
        assert shape(h, "1/2", w, {"frac": True}) != shape(h, "1/2", w)
        assert (
            len({adv for _, adv, _, _ in shape(h, "0123456789", w, {"tnum": True})})
            == 1
        )
        for n in ("R", "g", "i", "j", "gbreve", "uni0123"):
            b = BoundsPen(gs)
            gs[n].draw(b)
            assert b.bounds and b.bounds[2] > b.bounds[0]
    print(
        path.name,
        len(serif.getBestCmap()),
        "mapped characters; variable metrics, outlines, alternates, accent shaping and webfont advances passed.",
    )
out = dist / "Gatilab-Serif-0.200.zip"
with ZipFile(out) as z:
    assert z.testzip() is None
    assert set(z.namelist()) == {
        str(f.relative_to(dist))
        for f in [
            *dist.glob("desktop/*.ttf"),
            *dist.glob("web/*.woff2"),
            *dist.glob("web/*.css"),
        ]
    } | {"OFL.txt", "USAGE.txt"}
    for n in z.namelist():
        assert z.read(n) == ((root if "/" not in n else dist) / n).read_bytes()
print(out.name, sha256(out.read_bytes()).hexdigest())
