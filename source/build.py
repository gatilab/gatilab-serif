"""Build Gatilab Serif from the two pinned, licensed variable TrueType inputs."""

import os
from bisect import bisect_right
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from drawings import (
    assemble,
    bounds,
    contours,
    fit_superior,
    kicked_R,
    replace_dot,
    single_g,
)
from fontTools import subset
from fontTools.misc.roundTools import otRound
from fontTools.otlLib.builder import (
    buildLookup,
    buildPairPosGlyphsSubtable,
    buildSingleSubstSubtable,
    buildStatTable,
)
from fontTools.ttLib import TTFont
from fontTools.ttLib.scaleUpem import scale_upem
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables._f_v_a_r import NamedInstance
from fontTools.ttLib.tables.otBase import ValueRecord
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib.builder import buildVarData, buildVarDevTable, buildVarRegion
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.varLib.models import VariationModel
from rounds import (
    Round,
    attached_bowl,
    centered_shoulders,
    cut_serifs,
    fit_open_width,
    nib_terminal,
    serif_corners,
)

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "vendor/source-serif"
# Experiments can redirect the output and pick another optical size of the source.
DIST = Path(os.environ.get("GATILAB_SERIF_DIST", ROOT / "dist"))
OPSZ = float(os.environ.get("GATILAB_SERIF_OPSZ", 12))
WEIGHTS = dict(
    zip(
        range(300, 901, 100),
        ["Light", "Regular", "Medium", "SemiBold", "Bold", "ExtraBold", "Black"],
    )
)
DIGEST = {
    "Roman": "14d360ee1b76655da9276628b229e11671bc1f5d1083636144db6677d452cf55",
    "Italic": "6a059a64838978d54e8fab71ed86b0d82e948c0e12b2664d0c15166326dcff82",
}
VER = "0.200"
LATIN = set(range(0x20, 0x100)) | {
    0x131,
    0x152,
    0x153,
    0x178,
    0x2BB,
    0x2BC,
    0x2C6,
    0x2DA,
    0x2DC,
    0x20AC,
    0x2122,
    0x2212,
}
LATIN.update(range(0x2000, 0x2070))
LATIN.update(range(0x300, 0x309))
LATIN.add(0x327)


def add_g_alternate(font):
    glyf = font["glyf"]
    order = list(font.getGlyphOrder())
    originals = ["g", "uni0123", "g.sups"] + [
        n
        for n in order
        if glyf[n].isComposite() and any(c.glyphName == "g" for c in glyf[n].components)
    ]
    pairs = {n: n + ".ss03" for n in originals}
    for src, dest in pairs.items():
        glyph = deepcopy(glyf[src])
        if glyph.isComposite():
            for c in glyph.components:
                c.glyphName = pairs.get(c.glyphName, c.glyphName)
        glyf[dest] = glyph
        font["hmtx"][dest] = font["hmtx"][src]
        font["gvar"].variations[dest] = deepcopy(font["gvar"].variations[src])
        for key in ["AdvWidthMap", "LsbMap", "RsbMap"]:
            mapping = getattr(font["HVAR"].table, key)
            if mapping:
                mapping.mapping[dest] = mapping.mapping[src]
    font.setGlyphOrder(order + list(pairs.values()))
    copy_layout(font, pairs)
    gs = font["GSUB"].table
    # The upstream italic gives its alternate ampersand the ss03 slot.
    # Preserve it at ss04, so ss03 means double-storey g in both companions.
    for r in gs.FeatureList.FeatureRecord:
        if r.FeatureTag == "ss03":
            r.FeatureTag = "ss04"
    idx = len(gs.LookupList.Lookup)
    gs.LookupList.Lookup.append(buildLookup([buildSingleSubstSubtable(pairs)]))
    gs.LookupList.LookupCount += 1
    rec = ot.FeatureRecord()
    rec.FeatureTag = "ss03"
    rec.Feature = ot.Feature()
    rec.Feature.FeatureParams = ot.FeatureParamsStylisticSet()
    rec.Feature.FeatureParams.Version = 0
    rec.Feature.FeatureParams.UINameID = font["name"].addName(
        "Double-storey g", platforms=((3, 1, 0x409),)
    )
    rec.Feature.LookupCount = 1
    rec.Feature.LookupListIndex = [idx]
    insert = bisect_right([r.FeatureTag for r in gs.FeatureList.FeatureRecord], "ss03")
    gs.FeatureList.FeatureRecord.insert(insert, rec)
    gs.FeatureList.FeatureCount += 1
    for r in gs.ScriptList.ScriptRecord:
        languages = [s.LangSys for s in r.Script.LangSysRecord]
        if r.Script.DefaultLangSys:
            languages.append(r.Script.DefaultLangSys)
        for lang in languages:
            ids = [v + (v >= insert) for v in lang.FeatureIndex]
            if r.ScriptTag in ("DFLT", "latn"):
                ids.append(insert)
            lang.FeatureIndex = sorted(ids)
            lang.FeatureCount = len(ids)
            if insert <= lang.ReqFeatureIndex < 65535:
                lang.ReqFeatureIndex += 1


def copy_layout(font, pairs):
    gids = font.getReverseGlyphMap()

    def classes(defn):
        if defn:
            for n, d in pairs.items():
                if n in defn.classDefs:
                    defn.classDefs[d] = defn.classDefs[n]

    def extend(coverage, records):
        entries = list(zip(coverage.glyphs, records))
        entries.extend(
            [(pairs[n], deepcopy(record)) for n, record in entries if n in pairs]
        )
        entries.sort(key=lambda item: gids[item[0]])
        coverage.glyphs[:] = [n for n, _ in entries]
        records[:] = [v for _, v in entries]

    classes(font["GDEF"].table.GlyphClassDef)
    for lookup in font["GPOS"].table.LookupList.Lookup:
        for outer in lookup.SubTable:
            sub = getattr(outer, "ExtSubTable", outer)
            if hasattr(sub, "BaseCoverage"):
                extend(sub.BaseCoverage, sub.BaseArray.BaseRecord)
                sub.BaseArray.BaseCount = len(sub.BaseArray.BaseRecord)
            elif hasattr(sub, "Class1Record"):
                classes(sub.ClassDef1)
                classes(sub.ClassDef2)
                sub.Coverage.glyphs = sorted(
                    set(sub.Coverage.glyphs)
                    | {pairs[n] for n in sub.Coverage.glyphs if n in pairs},
                    key=gids.get,
                )
            elif hasattr(sub, "PairSet"):
                for row in sub.PairSet:
                    extras = []
                    for rec in row.PairValueRecord:
                        if rec.SecondGlyph in pairs:
                            extra = deepcopy(rec)
                            extra.SecondGlyph = pairs[rec.SecondGlyph]
                            extras.append(extra)
                    row.PairValueRecord.extend(extras)
                    row.PairValueRecord.sort(key=lambda r: gids[r.SecondGlyph])
                    row.PairValueCount = len(row.PairValueRecord)
                extend(sub.Coverage, sub.PairSet)
                sub.PairSetCount = len(sub.PairSet)


def draw_masters(font, italic):
    glyf = font["glyf"]
    dots = [
        n
        for n in (
            "i",
            "j",
            "uni0307",
            "period",
            "exclam",
            "question",
            "exclamdown.cap",
            "questiondown.cap",
        )
        if n in glyf and not glyf[n].isComposite()
    ]
    circles = [
        n
        for n in (
            "O",
            "o",
            "C",
            "c",
            "G",
            "Q",
            "e",
            "O.sc",
            "C.sc",
            "G.sc",
            "Q.sc",
            "omicron",
            "Omicron",
        )
        if n in glyf and not glyf[n].isComposite()
    ]
    slashed = {
        n: base
        for n, base in [("Oslash", "O"), ("oslash", "o"), ("Oslash.sc", "O.sc")]
        if n in glyf and not glyf[n].isComposite()
    }
    superior = {
        n: base
        for n, base in [("o.sups", "o"), ("e.sups", "e"), ("c.sups", "c")]
        if n in glyf and not glyf[n].isComposite()
    }
    caps = [
        n
        for n in ("E", "F", "L", "T", "E.sc", "F.sc", "L.sc", "T.sc")
        if n in glyf and not glyf[n].isComposite()
    ]
    cap_corners = {n: serif_corners(glyf[n], n.split(".")[0]) for n in caps}
    nibs = ["r", "t"] if italic else ["a", "r", "t"]
    attached = [] if italic else list("bdpq")
    shoulders = [] if italic else list("nmh")
    names = (
        ["R", "g", "uni0123", "g.sups"]
        + dots
        + circles
        + list(slashed)
        + list(superior)
        + caps
        + attached
        + shoulders
        + nibs
    )
    shots = {n: [] for n in names}
    locations = []
    for weight in WEIGHTS:
        gs = font.getGlyphSet(location={"wght": weight})
        locations.append({k: v for k, v in gs.location.items() if v})

        def old(n, gs=gs, weight=weight):
            return gs[n]._getGlyphInstance() if weight != 400 else glyf[n]

        g = single_g(gs["g"].width, old("o"), italic)
        rounds = {}
        for n in circles:
            base = n.split(".")[0]
            ref = (
                "O.sc"
                if n.endswith(".sc")
                else ("O" if base in ("O", "C", "G", "Q", "Omicron") else "o")
            )
            body = old(ref) if base == "Q" else old(n)
            form = Round.from_glyph(
                body, old(ref), italic, base in ("C", "c", "G", "e")
            )
            if base in ("C", "c", "G"):
                rounds[n] = fit_open_width(form.open_bowl(base), body)
            elif base == "e":
                rounds[n] = form.e()
            elif base == "Q":
                rounds[n] = form.Q()
            else:
                rounds[n] = form.ring()
        for n in names:
            if n in rounds:
                result = rounds[n]
            elif n in slashed:
                bar = next((pts, fl) for pts, fl in contours(old(n)) if len(pts) == 4)
                result = assemble(list(contours(rounds[slashed[n]])) + [bar])
                result.flags[0] |= 0x40
            elif n in superior:
                result = fit_superior(rounds[superior[n]], old(n))
            elif n in caps:
                result = cut_serifs(old(n), cap_corners[n], italic)
            elif n in nibs:
                result = nib_terminal(old(n), n, italic)
            elif n in attached:
                result = attached_bowl(old(n), n)
            elif n in shoulders:
                result = centered_shoulders(old(n))
            elif n == "R":
                result = kicked_R(old(n), italic)
            elif n == "g":
                result = g
            elif n == "uni0123":
                # This upstream precomposed Latvian letter has a separate comma above.
                mark = next(iter(contours(old(n))))
                assert bounds(mark[0])[1] > 500
                result = assemble(list(contours(g)) + [mark])
            elif n == "g.sups":
                result = fit_superior(g, old(n))
            else:
                result = replace_dot(old(n), n, italic)
            result.recalcBounds(glyf)
            shots[n].append((result, otRound(gs[n].width)))
    model = VariationModel(locations, axisOrder=["wght"])
    default = list(WEIGHTS).index(400)
    for n in names:
        values = []
        shape = shots[n][default][0]
        for glyph, width in shots[n]:
            assert (
                glyph.endPtsOfContours == shape.endPtsOfContours
                and glyph.flags == shape.flags
            ), (n, width, glyph.endPtsOfContours, shape.endPtsOfContours)
            coords = glyph.coordinates.copy()
            coords.extend([(0, 0), (width, 0), (0, 0), (0, 0)])
            values.append(coords)
        deltas = model.getDeltas(values)
        glyf[n] = shape
        font["hmtx"][n] = (shots[n][default][1], shape.xMin)
        font["gvar"].variations[n] = [
            TupleVariation(support, [(otRound(x), otRound(y)) for x, y in d])
            for support, d in zip(model.supports[1:], deltas[1:])
        ]


def space_q_tail(font, italic):
    """Leave room for the new tail only when the next letter descends into it."""
    store = font["GDEF"].table.VarStore
    regions = store.VarRegionList
    region_index = len(regions.Region)
    regions.Region.append(buildVarRegion({"wght": (0, 1, 1)}, ["wght"]))
    regions.RegionCount = len(regions.Region)
    data_index = len(store.VarData)
    store.VarData.append(
        buildVarData([region_index], [[55 if italic else 49]], optimize=False)
    )
    store.VarDataCount = len(store.VarData)
    value = ValueRecord()
    value.XAdvance = 3
    value.XAdvDevice = buildVarDevTable(data_index << 16)
    rights = ["J", "Jcircumflex", "J.sc", "Jcircumflex.sc", "uni0408"]
    if not italic:
        rights += ["j", "jcircumflex", "uni0237", "uni0458"]
    glyphs = font.getReverseGlyphMap()
    pairs = {
        (left, right): (value, None)
        for left in ["Q", "Q.sc"]
        for right in rights
        if left in glyphs and right in glyphs
    }
    sub = buildPairPosGlyphsSubtable(pairs, glyphs)
    table = font["GPOS"].table
    idx = len(table.LookupList.Lookup)
    table.LookupList.Lookup.append(buildLookup([sub], flags=8))
    table.LookupList.LookupCount = len(table.LookupList.Lookup)
    for record in table.FeatureList.FeatureRecord:
        if record.FeatureTag == "kern":
            record.Feature.LookupListIndex.append(idx)
            record.Feature.LookupCount = len(record.Feature.LookupListIndex)


def name_family(font, italic):
    names = font["name"]
    family = "Gatilab Serif"
    style = "Italic" if italic else "Regular"
    post = "GatilabSerif-" + style
    original = names.getDebugName(0)
    labels = {
        0: "Copyright 2026 The Gatilab Serif Project Authors. " + original,
        1: family,
        2: style,
        3: "GTLB;" + VER + ";" + post,
        4: family + " " + style,
        5: "Version " + VER,
        6: post,
        8: "Gatilab",
        9: "Gatilab Serif Project Authors; original Source Serif design by Frank Grießhammer and Adobe.",
        10: "A text serif companion to Gatilab Sans, adapted from Source Serif 4.",
        11: "https://gatilab.com/",
        13: "Licensed under the SIL Open Font License, Version 1.1.",
        14: "https://openfontlicense.org/",
        16: family,
        17: style,
        25: "GatilabSerif" + ("Italic" if italic else "Roman"),
    }
    for id, label in labels.items():
        names.removeNames(nameID=id)
        names.setName(label, id, 3, 1, 0x409)
    font["fvar"].instances = []
    axes = []
    for w, label in WEIGHTS.items():
        sub = ("Italic" if w == 400 else label + " Italic") if italic else label
        n = NamedInstance()
        n.coordinates = {"wght": float(w)}
        n.subfamilyNameID = names.addName(sub, platforms=((3, 1, 0x409),))
        n.postscriptNameID = names.addName(
            "GatilabSerif-" + sub.replace(" ", ""), platforms=((3, 1, 0x409),)
        )
        font["fvar"].instances.append(n)
        axes.append(dict(value=w, name=label, **({"flags": 2} if w == 400 else {})))
    buildStatTable(
        font,
        [
            {"tag": "wght", "name": "Weight", "values": axes},
            {
                "tag": "ital",
                "name": "Italic",
                "values": [
                    dict(
                        value=int(italic),
                        name=style,
                        flags=0 if italic else 2,
                        **({} if italic else {"linkedValue": 1}),
                    )
                ],
            },
        ],
        elidedFallbackName="Regular",
    )
    font["OS/2"].achVendID = "GTLB"
    font["head"].fontRevision = float(VER)
    font["head"].macStyle = (font["head"].macStyle & ~3) | (2 if italic else 0)
    font["OS/2"].fsSelection = (
        (font["OS/2"].fsSelection & ~((1 << 5) | (1 << 6) | 1))
        | (1 << 7)
        | (1 if italic else (1 << 6))
    )
    font["OS/2"].usWeightClass = 400


def clean(font, codepoints, web):
    # Instancing drops empty variation tuples for fixed glyphs, e.g. spaces.
    for glyph in font.getGlyphOrder():
        font["gvar"].variations.setdefault(glyph, [])
    options = subset.Options()
    options.layout_features = ["*"]
    options.name_IDs = ["*"]
    options.name_languages = ["*"]
    options.hinting = not web
    options.notdef_outline = True
    options.recommended_glyphs = True
    sub = subset.Subsetter(options=options)
    sub.populate(unicodes=codepoints)
    sub.subset(font)
    font["name"].removeUnusedNames(font)


def face(italic):
    cut = "Italic" if italic else "Roman"
    src = VENDOR / f"SourceSerif4Variable-{cut}.ttf"
    assert sha256(src.read_bytes()).hexdigest() == DIGEST[cut]
    f = TTFont(src, recalcTimestamp=False)
    f = instantiateVariableFont(f, {"opsz": OPSZ, "wght": (300, 400, 900)}, inplace=True)
    if "DSIG" in f:
        del f["DSIG"]
    add_g_alternate(f)
    draw_masters(f, italic)
    space_q_tail(f, italic)
    # 670 / 952 and 497 / 952 match the Sans cap and x-height at Regular.
    f["head"].unitsPerEm = 952
    scale_upem(f, 2048)
    for k, val in [
        ("sTypoAscender", 1919),
        ("sTypoDescender", -427),
        ("sTypoLineGap", 0),
    ]:
        setattr(f["OS/2"], k, val)
    f["hhea"].ascent, f["hhea"].descent, f["hhea"].lineGap = 1919, -427, 0
    name_family(f, italic)
    clean(f, list(f.getBestCmap()), False)
    prefix = "GatilabSerif-" + ("Italic-" if italic else "") + "Variable"
    target = DIST / "desktop" / (prefix + ".ttf")
    f.save(target)
    for is_latin in (False, True):
        web = TTFont(target, recalcTimestamp=False)
        clean(web, LATIN if is_latin else list(web.getBestCmap()), True)
        web.flavor = "woff2"
        web.save(DIST / "web" / (prefix + ("-Latin" if is_latin else "") + ".woff2"))
    return set(f.getBestCmap())


def stylesheet(latin):
    rules = []
    for italic in (False, True):
        style = "italic" if italic else "normal"
        prefix = "GatilabSerif-" + ("Italic-" if italic else "") + "Variable"
        for limited in [False, True] if latin else [False]:
            filename = prefix + ("-Latin" if limited else "") + ".woff2"
            rule = (
                '@font-face {\n  font-family: "Gatilab Serif";\n  src: url("./'
                + filename
                + '") format("woff2");\n  font-weight: 300 900;\n  font-style: '
                + style
                + ";\n  font-display: swap;\n"
            )
            if limited:
                cmap = sorted(TTFont(DIST / "web" / filename).getBestCmap())
                spans = []
                for c in cmap:
                    if spans and c == spans[-1][1] + 1:
                        spans[-1][1] = c
                    else:
                        spans.append([c, c])
                rule += (
                    "  unicode-range: "
                    + ", ".join(
                        f"U+{a:04X}" + (f"-{b:04X}" if b != a else "") for a, b in spans
                    )
                    + ";\n"
                )
            rules.append(rule + "}")
    return "\n\n".join(rules) + "\n"


if __name__ == "__main__":
    for folder in ["desktop", "web"]:
        (DIST / folder).mkdir(parents=True, exist_ok=True)
    for italic in (False, True):
        print(
            "Built",
            "italic" if italic else "upright",
            len(face(italic)),
            "characters",
            flush=True,
        )
    for partial, filename in [(True, "fonts.css"), (False, "fonts-full.css")]:
        (DIST / "web" / filename).write_text(stylesheet(partial))
    files = [DIST / "web" / "fonts.css", DIST / "web" / "fonts-full.css"]
    for stem in ("GatilabSerif-Variable", "GatilabSerif-Italic-Variable"):
        files.extend(
            [
                DIST / "desktop" / (stem + ".ttf"),
                DIST / "web" / (stem + ".woff2"),
                DIST / "web" / (stem + "-Latin.woff2"),
            ]
        )
    files.sort()
    with ZipFile(DIST / f"Gatilab-Serif-{VER}.zip", "w") as z:
        for file in [ROOT / "OFL.txt", ROOT / "USAGE.txt", *files]:
            name = file.name if file.parent == ROOT else str(file.relative_to(DIST))
            info = ZipInfo(name, (2026, 12, 5, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, file.read_bytes())
