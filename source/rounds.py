"""Round families drawn from tangent-continuous arcs, with independently cut terminals."""

import os
from dataclasses import dataclass
from math import asin, atan2, cos, degrees, hypot, radians, sin

from drawings import assemble, bounds, contours, round_quarter
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.ttGlyphPen import TTGlyphPen


def arc(pen, box, start, end, count):
    """Quadratics meeting on the analytic ellipse. Fixed counts keep masters compatible."""
    cx, cy, rx, ry = box
    step = radians(end - start) / count
    angle = radians(start)
    for _ in range(count):
        half = angle + step / 2
        angle += step
        divisor = cos(step / 2)
        pen.qCurveTo(
            (cx + rx * cos(half) / divisor, cy + ry * sin(half) / divisor),
            (cx + rx * cos(angle), cy + ry * sin(angle)),
        )


# Geometric mode: circular rounds with an even stroke and no pen stress.
GEOMETRIC = os.environ.get("GATILAB_SERIF_GEOMETRIC") == "1"
# Ink may widen this much per side to reach a circle; advances stay as they are.
GEOMETRIC_GROWTH = 45


@dataclass
class Round:
    outer: tuple
    inner: tuple
    shear: float

    @classmethod
    def from_glyph(cls, old, reference, italic, opening=False):
        # Work in the italic's unslanted plane; restore its angle only after drawing.
        shear = 0.205 if italic else 0

        def measure(coords):
            _, y0, _, y1 = bounds(coords)
            mid = (y0 + y1) / 2
            return bounds([(x - shear * (y - mid), y) for x, y in coords])

        left, bottom, right, top = measure(old.coordinates)
        r_outer, r_inner = sorted(
            (measure(p) for p, _ in contours(reference)), key=lambda b: b[0]
        )
        side = ((r_inner[0] - r_outer[0]) + (r_outer[2] - r_inner[2])) / 2
        hair = ((r_inner[1] - r_outer[1]) + (r_outer[3] - r_inner[3])) / 2
        ry = (top - bottom) / 2
        rx = (right - left) / 2 * (1.043 if opening else 1)
        if GEOMETRIC:
            # Reach a circle (a touch narrower for open letters), within the room
            # the existing sidebearings allow.
            # Italic sidebearings are tighter, so its rounds get less room to grow.
            growth = GEOMETRIC_GROWTH * (0.35 if italic else 1)
            rx = max(rx, min(ry * (0.96 if opening else 1.0), rx + growth))
            cx = (left + right) / 2 + ((rx - (right - left) / 2) * 0.7 if opening else 0)
            cy = (top + bottom) / 2
            even = (side + hair) / 2
            side, hair = even * 1.04, even * 0.94
            return cls((cx, cy, rx, ry), (cx, cy, rx - side, ry - hair), shear)
        # Ease toward a circle without pushing the ink against the next letter.
        rx += max(-5, min(10, (ry - rx) * 0.32))
        cx = (left + right) / 2 + ((rx - (right - left) / 2) * 0.7 if opening else 0)
        cy = (top + bottom) / 2
        side, hair = 0.88 * side + 0.12 * hair, 0.75 * hair + 0.25 * side
        # Slightly stronger downstroke and raised counter keep a trace of pen stress.
        return cls(
            (cx, cy, rx, ry),
            (cx + side * 0.035, cy + hair * 0.045, rx - side, ry - hair),
            shear,
        )

    def finish(self, pen):
        old = pen.glyph(round=lambda value: value)
        cy = self.outer[1]
        return assemble(
            [
                ([(x + self.shear * (y - cy), y) for x, y in points], flags)
                for points, flags in contours(old)
            ]
        )

    @staticmethod
    def point(box, deg):
        cx, cy, rx, ry = box
        return cx + rx * cos(radians(deg)), cy + ry * sin(radians(deg))

    def ring(self):
        pen = TTGlyphPen(None)
        for box, end in [(self.outer, -360), (self.inner, 360)]:
            pen.moveTo(self.point(box, 0))
            arc(pen, box, 0, end, 12)
            pen.closePath()
        return self.finish(pen)

    def lower_terminal(self, pen, angle, end, bevel):
        # Follow the tangent of the counter into the nib, so no hard elbow
        # appears between the bowl and the cut surface at display sizes.
        x, y = self.point(self.inner, angle)
        a = radians(angle)
        handle = (x - 0.36 * self.inner[2] * sin(a), y + 0.36 * self.inner[3] * cos(a))
        pen.qCurveTo(handle, end)
        pen.lineTo(bevel)

    def open_bowl(self, name):
        """C/c share a beak and rising lower cut. G brings the stroke back to a spur."""
        cx, cy, rx, ry = self.outer
        cap = name in ("C", "G")
        start = -34 if name != "G" else -29
        upper = 43 if cap else 48
        inner_start = 43 if cap else 47
        pen = TTGlyphPen(None)
        outer_start = self.point(self.outer, start)
        pen.moveTo(outer_start)
        arc(pen, self.outer, start, upper - 360, 11)
        # A broad upper serif in the caps; a smaller, clipped nib in the lowercase.
        pen.lineTo(
            (cx + rx * (0.90 if cap else 0.82), cy + ry * (0.83 if cap else 0.73))
        )
        pen.lineTo(
            (cx + rx * (0.91 if cap else 0.96), cy + ry * (0.31 if cap else 0.43))
        )
        ex, ey = self.point(self.inner, inner_start)
        pen.qCurveTo((ex + 0.12 * rx, ey - 0.13 * ry), (ex, ey))
        last = 327 if name != "G" else 319
        arc(pen, self.inner, inner_start, last, 10)
        if name == "G":
            x, y = self.point(self.inner, last)
            stem = x + 0.075 * rx
            bottom = cy + 0.005 * ry
            top = bottom + (self.outer[3] - self.inner[3]) * 0.79
            pen.qCurveTo((stem, y + 0.09 * ry), (stem, y + 0.23 * ry))
            pen.lineTo((stem, bottom - 0.03 * ry))
            pen.lineTo((cx + 0.17 * rx, bottom))
            pen.lineTo((cx + 0.21 * rx, top))
            pen.lineTo((cx + 1.015 * rx, top))
            pen.lineTo((cx + 0.98 * rx, bottom))
            pen.lineTo((outer_start[0], bottom - 0.025 * ry))
        else:
            self.lower_terminal(
                pen,
                last,
                (cx + 0.91 * rx, cy - 0.24 * ry),
                (cx + 0.97 * rx, cy - 0.31 * ry),
            )
        pen.closePath()
        return self.finish(pen)

    def e(self):
        cx, cy, rx, ry = self.outer
        ix, iy, irx, iry = self.inner
        pen = TTGlyphPen(None)
        outer_start = -35
        upper = 10 if self.shear else 3
        pen.moveTo(self.point(self.outer, outer_start))
        arc(pen, self.outer, outer_start, upper - 360, 12)
        right = self.point(self.outer, upper)
        left = self.point(self.inner, 187)
        pen.lineTo(left)
        arc(pen, self.inner, 187, 324, 5)
        self.lower_terminal(
            pen,
            324,
            (cx + 0.89 * rx, cy - 0.26 * ry),
            (cx + 0.965 * rx, cy - 0.34 * ry),
        )
        pen.closePath()
        # Cut both edges of the bar on the same slope. Its top edge is a chord
        # of the inner ellipse; solve the intersections instead of eyeballing them.
        slope = (right[1] - left[1]) / (right[0] - left[0])
        thickness = (ry - iry) * 0.85
        offset = left[1] + slope * (ix - left[0]) + thickness - iy
        phi = degrees(atan2(slope * irx, iry))
        angle = degrees(asin(offset / hypot(iry, slope * irx)))
        lo, hi = phi + angle, phi + 180 - angle
        pen.moveTo(self.point(self.inner, lo))
        arc(pen, self.inner, lo, hi, 6)
        pen.closePath()
        return self.finish(pen)

    def Q(self):
        cx, cy, rx, ry = self.outer
        thick = (rx - self.inner[2]) / rx
        pen = TTGlyphPen(None)

        def p(x, y):
            return cx + x * rx, cy + y * ry

        # Inside the counter the tail starts as a hairline. It broadens over
        # the bowl, then recoils softly toward the baseline at the far end.
        pen.moveTo(p(-0.12, -0.53))
        pen.qCurveTo(p(0.045, -0.40), p(0.24, -0.62))
        pen.lineTo(p(0.53, -1.08))
        pen.qCurveTo(p(0.75, -1.39), p(0.95, -1.23))
        pen.lineTo(p(0.98, -1.275))
        pen.qCurveTo(p(0.71, -1.59 - thick * 0.10), p(0.43, -1.26))
        pen.qCurveTo(p(0.30, -1.12), p(0.16, -0.78))
        pen.qCurveTo(p(-0.006, -0.53), p(-0.095, -0.59))
        pen.closePath()
        shape = assemble(list(contours(self.ring())) + list(contours(self.finish(pen))))
        shape.flags[0] |= 0x40  # TrueType OVERLAP_SIMPLE: tail crosses the ring.
        return shape


def serif_corners(glyph, name):
    """Choose exposed serif corners once, from the Regular master."""
    x0, y0, x1, y1 = bounds(glyph.coordinates)
    selected = set()
    for j, (points, flags) in enumerate(contours(glyph)):
        for i, (x, y) in enumerate(points):
            exposed = x > x0 + 0.68 * (x1 - x0) or (
                name == "T" and x < x0 + 0.22 * (x1 - x0)
            )
            edge = abs(y - y1) < 2 or (name in ("L", "E") and abs(y - y0) < 2)
            adjacent = (i - 1, i, (i + 1) % len(points))
            if exposed and edge and all(flags[k] & 1 for k in adjacent):
                lengths = [
                    hypot(xx - x, yy - y)
                    for xx, yy in (points[i - 1], points[(i + 1) % len(points)])
                ]
                if min(lengths) > 12:
                    selected.add((j, i))
    return selected


def cut_serifs(glyph, selected, italic):
    parts = []
    for j, (points, flags) in enumerate(contours(glyph)):
        out = []
        newflags = []
        for i, (x, y) in enumerate(points):
            if (j, i) in selected:
                neighbours = [points[i - 1], points[(i + 1) % len(points)]]
                lengths = [hypot(xx - x, yy - y) for xx, yy in neighbours]
                cut = min(21 if italic else 25, min(lengths) * 0.37)
                for (xx, yy), length in zip(neighbours, lengths):
                    t = cut / length if length else 0
                    out.append((x + (xx - x) * t, y + (yy - y) * t))
                    newflags.append(1)
            else:
                out.append((x, y))
                newflags.append(flags[i])
        parts.append((out, newflags))
    return assemble(parts)


def attached_bowl(old, name):
    """Roman b d p q: redraw the free halves and retain both joins into the stem."""
    parts = list(contours(old))
    slot = next(i for i, (pts, _) in enumerate(parts) if len(pts) == 34)
    pts, flags = parts[slot]
    right = name in ("b", "p")
    # Rotate the d/q point order so this half-bowl starts at the top rather than
    # the bottom. Both orders then trace inner, join, outer.
    if not right:
        pts = pts[8:] + pts[:8]
        flags = flags[8:] + flags[:8]
    inner_end = 16 if right else 17

    def free_half(a, m, b):
        start, end = pts[a], pts[b % len(pts)]
        mid = (pts[m][0], (start[1] + end[1]) / 2)
        return round_quarter(start, mid, True) + round_quarter(mid, end, False)

    curve_flags = [0, 1, 0, 1, 0, 1, 0, 1]
    out = (
        pts[:10]
        + free_half(9, 13, inner_end)
        + pts[inner_end + 1 : 27]
        + free_half(26, 30, 34)[:-1]
    )
    f = flags[:10] + curve_flags + flags[inner_end + 1 : 27] + curve_flags[:-1]
    parts[slot] = (out, f)
    return assemble(parts)


def centered_shoulders(old):
    parts = []
    for pts, flags in contours(old):
        if len(pts) == 27:
            l, _, r, t = bounds(pts)
            move = (r - l) * 0.075
            pts = [
                (x - move * (max(0, (y - 0.64 * t) / (0.36 * t)) ** 2), y)
                for x, y in pts
            ]
        parts.append((pts, flags))
    return assemble(parts)


def nib_terminal(old, name, italic):
    """A short diagonal face within the existing cursive approach and exit."""
    parts = list(contours(old))
    if name == "t":
        pts, flags = parts[0]
        top, bottom = (4, 5) if italic else (2, 3)
        x, y = pts[top]
        pts[top] = (x + 5, y + 7)
        x, y = pts[bottom]
        pts[bottom] = (x - 13, y + 1)
        parts[0] = (pts, flags)
    elif name == "r":
        idx = 0 if italic else 2
        pts, flags = parts[idx]
        tip = pts[9]
        low = pts[12]
        inside = pts[15]
        face = (low[0] + 0.30 * (tip[0] - low[0]), low[1] + 5)
        turn = (low[0] - 0.42 * (low[0] - inside[0]), low[1] + 8)
        parts[idx] = (
            pts[:10] + [face, turn] + pts[15:],
            flags[:10] + [1, 0] + flags[15:],
        )
    else:
        pts, flags = parts[1]
        end = pts[20]
        low = pts[17]
        start = pts[14]
        cut = (low[0] + 0.22 * (start[0] - low[0]), low[1] + 3)
        lead = (end[0] + 4, low[1] + 13)
        parts[1] = (pts[:15] + [cut, lead] + pts[20:], flags[:15] + [1, 0] + flags[20:])
    return assemble(parts)


def fit_open_width(glyph, reference):
    # Reconcile the new terminals with the sidebearings used by inherited
    # kerning. Curve extrema, not off-curve handles, delimit the visible ink.
    def extent(g):
        pen = BoundsPen(None)
        g.draw(pen, None)
        return pen.bounds[0], pen.bounds[2]

    lo, hi = extent(glyph)
    left, right = extent(reference)
    factor = (right - left) / (hi - lo)
    return assemble(
        [
            ([(left + (x - lo) * factor, y) for x, y in pts], fl)
            for pts, fl in contours(glyph)
        ]
    )
