"""Grotesk direction prototype for Gatilab Serif.

Reads the built variable fonts in dist/desktop and writes changed copies to
revisions/grotesk/. Three passes run at every named weight, then the results
become the new weight masters for each changed glyph:

1. lower contrast: thin horizontal strokes thicken while alignment zones stay put
2. squarer rounds: o, c, e and their capitals move toward a superellipse
3. shorter serifs: feet and entry serifs on straight-stem letters get pulled in

Usage: python source/grotesk.py [--contrast 26] [--square 2.6] [--serif 0.6]
"""
import argparse
import math
from bisect import bisect_right
from pathlib import Path

from fontTools.misc.roundTools import otRound
from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib.hvar import add_HVAR
from fontTools.varLib.models import VariationModel

import geometric
import traps

ROOT = Path(__file__).resolve().parents[1]
WEIGHTS = range(300, 901, 100)
SMOOTH = 28  # units; how far apart points can be and still move as one in extrapolate()

# Alignment zones at 2048 UPM: baseline, x-height, cap height, ascender, descender.
BASE, XH, CAP, ASC, DESC = 0, 1069, 1441, 1578, -495

ROUNDS = ["o", "O", "c", "C", "e", "o.sc", "O.sc", "c.sc", "C.sc"]
# Bands are (zone, measuring height, which side of the stems) per glyph.
FEET = ("base", 0.30 * XH, "both")
ENTRY = ("xh", 0.62 * XH, "left")
ASCENDER = ("asc", (XH + ASC) / 2, "left")
DESCENDER = ("desc", DESC / 2, "both")
CAP_FEET = ("base", 0.2 * CAP, "both")
CAP_TOP = ("cap", 0.8 * CAP, "both")
SERIFS = {
    "n": [FEET, ENTRY], "m": [FEET, ENTRY], "h": [FEET, ASCENDER], "i": [FEET, ENTRY],
    "l": [FEET, ASCENDER], "r": [FEET, ENTRY], "u": [ENTRY], "k": [ASCENDER],
    "b": [ASCENDER], "d": [ASCENDER], "p": [ENTRY, DESCENDER], "q": [DESCENDER],
    "j": [ENTRY], "dotlessi": [FEET, ENTRY], "dotlessj": [ENTRY],
    "H": [CAP_FEET, CAP_TOP], "I": [CAP_FEET, CAP_TOP], "N": [CAP_FEET, CAP_TOP],
    "M": [CAP_FEET, CAP_TOP], "U": [CAP_TOP],
}
BAND_DEPTH = 0.16 * XH
TIGHTEN = 0.85  # share of a trimmed serif's length taken back out of the spacing


class Lines(BasePen):
    """Flatten an outline into segments for slicing."""

    def __init__(self, glyphset):
        super().__init__(glyphset)
        self.segs, self.cur = [], None

    def _moveTo(self, p):
        self.cur = self.start = p

    def _lineTo(self, p):
        self.segs.append((self.cur, p))
        self.cur = p

    def _qCurveToOne(self, p1, p2):
        p0, prev = self.cur, self.cur
        for k in range(1, 13):
            t = k / 12
            q = ((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
                 (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1])
            self.segs.append((prev, q))
            prev = q
        self.cur = p2

    def _closePath(self):
        if self.cur != self.start:
            self.segs.append((self.cur, self.start))


def stems_at(glyph, glyf, y, slant):
    pen = Lines(None)
    glyph.draw(pen, glyf)
    xs = sorted(a[0] - slant * a[1] + (y - a[1]) * ((b[0] - slant * b[1]) - (a[0] - slant * a[1])) / (b[1] - a[1])
                for a, b in pen.segs if (a[1] - y) * (b[1] - y) < 0)
    return [(xs[i], xs[i + 1]) for i in range(0, len(xs) - 1, 2)]


def zone_weight(y):
    # +1 keeps a bottom edge on its line, -1 a top edge; 0 lets both edges move.
    zones = [(-80, 1), (BASE + 20, 1), (XH * .5, 0), (XH - 20, -1)]
    i = bisect_right([z for z, _ in zones], y)
    if i == 0 or i == len(zones):
        return zones[0 if i == 0 else -1][1]
    (a, wa), (b, wb) = zones[i - 1], zones[i]
    return wa + (y - a) * (wb - wa) / (b - a)


def normals(points):
    out = []
    for i, (x, y) in enumerate(points):
        px, py = points[i - 1]
        nx, ny = points[(i + 1) % len(points)]
        def unit(dx, dy):
            d = math.hypot(dx, dy) or 1
            return -dy / d, dx / d
        a, b = unit(x - px, y - py), unit(nx - x, ny - y)
        vx, vy = a[0] + b[0], a[1] + b[1]
        d = math.hypot(vx, vy) or 1
        out.append((vx / d, vy / d))
    return out


def lower_contrast(coords, ends, amount):
    result, start = list(coords), 0
    for end in ends:
        pts = coords[start:end + 1]
        for i, ((x, y), (nx, ny)) in enumerate(zip(pts, normals(pts))):
            # A smooth weight keeps neighbouring points on a curve moving together.
            w = abs(ny) ** 3
            result[start + i] = (x, y + (ny + zone_weight(y)) * amount * w)
        start = end + 1
    return result


def squarer(coords, ends, exponent, slant):
    result, start = list(coords), 0
    for end in ends:
        pts = [(x - slant * y, y) for x, y in coords[start:end + 1]]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        rx, ry = (max(xs) - min(xs)) / 2 or 1, (max(ys) - min(ys)) / 2 or 1
        for i, (x, y) in enumerate(pts):
            u, v = (x - cx) / rx, (y - cy) / ry
            t = math.atan2(v, u)
            f = (abs(math.cos(t)) ** exponent + abs(math.sin(t)) ** exponent) ** (-1 / exponent)
            nx, ny = cx + u * f * rx, cy + v * f * ry
            result[start + i] = (nx + slant * ny, ny)
        start = end + 1
    return result


def shorter_serifs(coords, glyph, glyf, bands, keep, slant):
    result = list(coords)
    for zone, measure, side in bands:
        stems = stems_at(glyph, glyf, measure, slant)
        if not stems:
            continue
        line = {"base": BASE, "xh": XH, "asc": ASC, "desc": DESC, "cap": CAP}[zone]
        lo, hi = (line, line + BAND_DEPTH) if zone in ("base", "desc") else (line - BAND_DEPTH, line + 60)
        if zone == "desc":
            lo, hi = DESC - 20, DESC + BAND_DEPTH
        for i, (x, y) in enumerate(result):
            if not lo <= y <= hi:
                continue
            ux = x - slant * y
            if any(a <= ux <= b for a, b in stems):
                continue
            if side == "left" and ux > stems[0][0]:
                continue
            edge, width = min(((e, b - a) for a, b in stems for e in (a, b)), key=lambda p: abs(p[0] - ux))
            if abs(ux - edge) > 1.6 * width:
                continue
            ux = edge + (ux - edge) * keep
            result[i] = (ux + slant * y, y)
    return result


def extrapolate(coords, reference, boost):
    """Step past the low-contrast source, away from the higher-contrast reference.

    Outlines keep the low-contrast ink width, so the letters gain sturdiness
    without getting wider.
    """
    # Points that sit close together move together. Without this, the stroke
    # ends overlapping at a join drift apart and open small shelves there.
    shift = [(boost * (x - rx), boost * (y - ry)) for (x, y), (rx, ry) in zip(coords, reference)]
    cell, grid = 3 * SMOOTH, {}
    for i, (x, y) in enumerate(coords):
        grid.setdefault((int(x // cell), int(y // cell)), []).append(i)
    smooth = []
    for x, y in coords:
        gx, gy = int(x // cell), int(y // cell)
        sx = sy = total = 0.0
        for kx in (gx - 1, gx, gx + 1):
            for ky in (gy - 1, gy, gy + 1):
                for j in grid.get((kx, ky), ()):
                    px, py = coords[j]
                    w = math.exp(-((px - x) ** 2 + (py - y) ** 2) / (2 * SMOOTH * SMOOTH))
                    sx += w * shift[j][0]
                    sy += w * shift[j][1]
                    total += w
        smooth.append((sx / total, sy / total))
    moved = [(x + dx, y + dy) for (x, y), (dx, dy) in zip(coords, smooth)]
    x0, x1 = min(x for x, _ in coords), max(x for x, _ in coords)
    m0, m1 = min(x for x, _ in moved), max(x for x, _ in moved)
    if m1 - m0 < 1:
        return moved
    k = (x1 - x0) / (m1 - m0)
    return [(x0 + (x - m0) * k, y) for x, y in moved]


def transform(font, italic, args, reference=None):
    glyf = font["glyf"]
    slant = math.tan(math.radians(-font["post"].italicAngle))
    letters = ROUNDS + list(SERIFS) + list("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ")
    if reference is not None and args.boost:
        # Every simple glyph moves together so figures and punctuation keep the same color.
        rglyf = reference["glyf"]
        letters += [n for n in font.getGlyphOrder() if n in rglyf
                    and glyf[n].numberOfContours > 0 and rglyf[n].numberOfContours > 0
                    and len(glyf[n].coordinates) == len(rglyf[n].coordinates)]
    # Figures are composites of unnamed base glyphs; redraw the base under the figure's name.
    alias = {}
    cmap = font.getBestCmap()
    for digit in "0123456789":
        figure = cmap.get(ord(digit))
        if figure and glyf[figure].isComposite() and len(glyf[figure].components) == 1:
            alias[glyf[figure].components[0].glyphName] = figure
            letters.append(glyf[figure].components[0].glyphName)
        elif figure:
            letters.append(figure)
    names = [n for n in dict.fromkeys(letters) if n in glyf and glyf[n].numberOfContours > 0]
    shots, locations, refits = {n: [] for n in names}, [], {}
    original_width = {n: font["hmtx"][n][0] for n in font.getGlyphOrder()}
    for weight in WEIGHTS:
        gs = font.getGlyphSet(location={"wght": weight})
        rs = reference.getGlyphSet(location={"wght": weight}) if reference is not None else None
        locations.append({k: v for k, v in gs.location.items() if v})
        for n in names:
            g = gs[n]._getGlyphInstance()
            coords, ends = list(g.coordinates), g.endPtsOfContours
            if rs is not None and args.boost and n in rs:
                ref = list(rs[n]._getGlyphInstance().coordinates)
                if len(ref) == len(coords):
                    coords = extrapolate(coords, ref, args.boost)
            if args.contrast:
                coords = lower_contrast(coords, ends, args.contrast)
            if n in ROUNDS:
                coords = squarer(coords, ends, args.square, slant)
            # Italic lowercase has entry and exit strokes, not serifs; only its capitals are trimmed.
            width = gs[n].width
            if n in SERIFS and not (italic and n[0].islower()):
                before = min(x for x, _ in coords), max(x for x, _ in coords)
                coords = shorter_serifs(coords, g, glyf, SERIFS[n], args.serif, slant)
                after = min(x for x, _ in coords), max(x for x, _ in coords)
                # Give back most of the ink the serifs lost, so spacing stays even.
                shift = (after[0] - before[0]) * TIGHTEN
                shrink = shift + (before[1] - after[1]) * TIGHTEN
                coords = [(x - shift, y) for x, y in coords]
                width -= shrink
                refits.setdefault(n, []).append((shift, shrink))
            if args.geometric and not italic and alias.get(n, n) in geometric.PLANNED:
                coords, flags, ends = geometric.redraw(alias.get(n, n), coords, list(g.flags), list(g.endPtsOfContours))
                g.flags = bytearray(f & 1 for f in flags)
                g.flags[0] |= 0x40  # the arches overlap their stems
                g.endPtsOfContours = ends
                g.numberOfContours = len(ends)
            if args.geometric and not italic and n in geometric.QUARTER_GLYPHS:
                coords, flags, ends = geometric.quarters(coords, list(g.flags), list(g.endPtsOfContours))
                g.flags = bytearray(f & 1 for f in flags)
                g.flags[0] |= 0x40
                g.endPtsOfContours = ends
                g.numberOfContours = len(ends)
            g.coordinates = GlyphCoordinates([(otRound(x), otRound(y)) for x, y in coords])
            g.recalcBounds(glyf)
            shots[n].append((g, otRound(width)))
    if args.traps:
        filled = {n: traps.fill([g for g, _ in shots[n]], glyf) for n in names
                  if not (args.geometric and not italic and alias.get(n, n) in geometric.NO_TRAPS)}
        print("filled", sum(filled.values()), "notches in", sum(1 for v in filled.values() if v), "glyphs")
    model = VariationModel(locations, axisOrder=["wght"])
    default = list(WEIGHTS).index(400)
    for n in names:
        values = []
        for g, width in shots[n]:
            c = g.coordinates.copy()
            c.extend([(0, 0), (width, 0), (0, 0), (0, 0)])
            values.append(c)
        deltas = model.getDeltas(values)
        shape = shots[n][default][0]
        glyf[n] = shape
        font["hmtx"][n] = (shots[n][default][1], shape.xMin)
        font["gvar"].variations[n] = [
            TupleVariation(support, [(otRound(x), otRound(y)) for x, y in d])
            for support, d in zip(model.supports[1:], deltas[1:])]
    refit_composites(font, refits, original_width, model, default)
    add_HVAR(font)


def refit_composites(font, refits, original_width, model, default):
    """Accented letters follow their base: marks move with it and the advance shrinks with it."""
    glyf, hmtx = font["glyf"], font["hmtx"]
    for name in font.getGlyphOrder():
        glyph = glyf[name]
        if not glyph.isComposite():
            continue
        base = glyph.components[0].glyphName
        if base not in refits or original_width[name] != original_width[base]:
            continue
        steps = refits[base]
        shift0, shrink0 = steps[default]
        for comp in glyph.components[1:]:
            comp.x = otRound(comp.x - shift0)
        hmtx[name] = (otRound(original_width[name] - shrink0), hmtx[name][1])
        values = []
        for shift, shrink in steps:
            point = [(0, 0)] + [(-(shift - shift0), 0)] * (len(glyph.components) - 1)
            values.append(GlyphCoordinates(point + [(0, 0), (-(shrink - shrink0), 0), (0, 0), (0, 0)]))
        deltas = model.getDeltas(values)
        font["gvar"].variations[name] = font["gvar"].variations.get(name, []) + [
            TupleVariation(support, [(otRound(x), otRound(y)) for x, y in d])
            for support, d in zip(model.supports[1:], deltas[1:])]


def drop_f_ligatures(font):
    """The geometric f ends in a short cut that clears the next letter; its ligatures would bring the old ball back."""
    for lookup in font["GSUB"].table.LookupList.Lookup:
        for sub in lookup.SubTable:
            sub = getattr(sub, "ExtSubTable", sub)
            ligatures = getattr(sub, "ligatures", None)
            if ligatures and "f" in ligatures:
                del ligatures["f"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--contrast", type=float, default=34)
    ap.add_argument("--square", type=float, default=2.8)
    ap.add_argument("--serif", type=float, default=0.5)
    ap.add_argument("--source", type=Path, default=ROOT / "dist" / "desktop")
    ap.add_argument("--out", type=Path, default=ROOT / "revisions" / "grotesk")
    ap.add_argument("--reference", type=Path, help="higher-contrast build to extrapolate away from")
    ap.add_argument("--geometric", action="store_true", help="redraw arches and bowls as circular arcs")
    ap.add_argument("--traps", action="store_true", help="fill ink traps and notches at joins")
    ap.add_argument("--boost", type=float, default=0, help="how far past --source to go, as a share of the distance")
    args = ap.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    for italic in (False, True):
        name = "GatilabSerif-" + ("Italic-" if italic else "") + "Variable.ttf"
        font = TTFont(args.source / name, recalcTimestamp=False)
        reference = TTFont(args.reference / name) if args.reference else None
        transform(font, italic, args, reference)
        if args.geometric and not italic:
            drop_f_ligatures(font)
        font.save(out / name)
        print("wrote", out / name)


if __name__ == "__main__":
    main()
