"""Fill notches at joins: ink traps and slivers where overlapping contours meet.

Each outline is closed with a small round brush. The gaps closing fills are
the notches. Every notch becomes an extra straight-sided contour with the same
number of points at every weight, so the variable font still interpolates; at
a weight where the notch is absent, the filler collapses onto one outline point.
"""

import math

import pathops
from fontTools.pens.basePen import BasePen

RADIUS = 22  # units at 2048 upm; gaps narrower than twice this get filled
MIN_AREA, MAX_AREA = 150, 6000
POINTS = 16
OVERLAP = 6  # units each filler reaches past the gap into the ink around it


class FlatPen(BasePen):
    def __init__(self):
        super().__init__(None)
        self.points = []

    def _moveTo(self, p):
        self.points.append(p)

    def _lineTo(self, p):
        self.points.append(p)

    def _qCurveToOne(self, p1, p2):
        p0 = self._getCurrentPoint()
        for i in range(1, 7):
            t = i / 6
            self.points.append(((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
                                (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]))

    def _curveToOne(self, p1, p2, p3):
        p0 = self._getCurrentPoint()
        for i in range(1, 9):
            t = i / 8
            a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3
            self.points.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0],
                                a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))

    def _closePath(self):
        pass


def _stroked(path, width):
    q = pathops.Path()
    q.addPath(path)
    q.stroke(width, pathops.LineCap.ROUND_CAP, pathops.LineJoin.ROUND_JOIN, 4)
    q.convertConicsToQuads()
    return q


def notches(glyph, glyf):
    """Polygons of the gaps a round brush of RADIUS would close."""
    path = pathops.Path()
    glyph.draw(path.getPen(), glyf)
    path = pathops.simplify(path)
    try:
        grown = pathops.op(path, _stroked(path, 2 * RADIUS), pathops.PathOp.UNION)
        closed = pathops.op(grown, _stroked(grown, 2 * RADIUS), pathops.PathOp.DIFFERENCE)
        gaps = pathops.op(closed, path, pathops.PathOp.DIFFERENCE)
    except Exception:
        return []
    found = []
    for contour in gaps.contours:
        if not MIN_AREA < abs(contour.area) < MAX_AREA:
            continue
        pen = FlatPen()
        contour.draw(pen)
        if len(pen.points) >= 3:
            found.append(pen.points)
    return found


def _outlines(glyph, glyf):
    """Each contour of `glyph` as a flattened closed polyline."""
    from copy import deepcopy
    out, start = [], 0
    for end in glyph.endPtsOfContours:
        one = deepcopy(glyph)
        one.coordinates = glyph.coordinates[start:end + 1]
        one.flags = bytearray(glyph.flags[start:end + 1])
        one.endPtsOfContours = [end - start]
        one.numberOfContours = 1
        pen = FlatPen()
        one.draw(pen, glyf)
        out.append(pen.points + pen.points[:1])
        start = end + 1
    return out


def _near(point, line, limit):
    px, py = point
    for (ax, ay), (bx, by) in zip(line, line[1:]):
        dx, dy = bx - ax, by - ay
        t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / ((dx * dx + dy * dy) or 1)))
        if math.hypot(px - ax - t * dx, py - ay - t * dy) < limit:
            return True
    return False


def _at_join(poly, outlines):
    """A gap where two contours meet; a narrow counter tip touches only one."""
    touched = sum(1 for line in outlines if any(_near(p, line, 4) for p in poly[::2]))
    return touched >= 2


def _area(poly):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1])) / 2


def _resample(poly, start, count):
    """`count` points evenly spaced around `poly`, clockwise, beginning nearest `start`."""
    if _area(poly) > 0:
        poly = poly[::-1]
    k = min(range(len(poly)), key=lambda i: math.dist(poly[i], start))
    poly = poly[k:] + poly[:k]
    ring = poly + poly[:1]
    lengths = [math.dist(a, b) for a, b in zip(ring, ring[1:])]
    total = sum(lengths)
    out, walked, seg = [], 0.0, 0
    for i in range(count):
        target = total * i / count
        while seg < len(lengths) - 1 and walked + lengths[seg] < target:
            walked += lengths[seg]
            seg += 1
        t = (target - walked) / lengths[seg] if lengths[seg] else 0
        a, b = ring[seg], ring[seg + 1]
        out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def _grow(ring, amount):
    """Push each point outward, so straight edges still cover the curved outline they sit on."""
    out = []
    for i, p in enumerate(ring):
        a, b = ring[i - 1], ring[(i + 1) % len(ring)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy) or 1
        # Clockwise ring: outward is to the left of the direction of travel.
        out.append((p[0] - dy / length * amount, p[1] + dx / length * amount))
    return out


def fill(shapes, glyf):
    """Add filler contours to every weight's glyph in `shapes`; return how many."""
    on = [i for i, f in enumerate(shapes[0].flags) if f & 1]
    if not on:
        return 0
    found = []
    for g in shapes:
        outlines = _outlines(g, glyf)
        found.append([poly for poly in notches(g, glyf) if _at_join(poly, outlines)])
    # Group notches across weights by the outline point they sit against.
    groups = {}
    for w, polys in enumerate(found):
        coords = shapes[w].coordinates
        for poly in polys:
            cx = sum(x for x, _ in poly) / len(poly)
            cy = sum(y for _, y in poly) / len(poly)
            anchor = min(on, key=lambda i: math.dist(coords[i], (cx, cy)))
            groups.setdefault(anchor, {})
            best = groups[anchor].get(w)
            if best is None or abs(_area(poly)) > abs(_area(best)):
                groups[anchor][w] = poly
    if not groups:
        return 0
    # Instances can share flag and contour lists, so build them once and copy.
    flags = bytearray(shapes[0].flags)
    ends = list(shapes[0].endPtsOfContours)
    count = len(shapes[0].coordinates)
    for _ in groups:
        flags.extend([1] * POINTS)
        count += POINTS
        ends.append(count - 1)
    flags[0] |= 0x40
    for w, g in enumerate(shapes):
        for anchor, by_weight in groups.items():
            point = tuple(g.coordinates[anchor])
            poly = by_weight.get(w)
            ring = _grow(_resample(poly, point, POINTS), OVERLAP) if poly else [point] * POINTS
            g.coordinates.extend([(round(x), round(y)) for x, y in ring])
        g.flags = bytearray(flags)
        g.endPtsOfContours = list(ends)
        g.numberOfContours = len(ends)
    return len(groups)
