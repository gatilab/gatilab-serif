"""Geometric redraws for Gatilab Serif.

Each redraw replaces only the curved part of a letter with exact circular arcs
and keeps its stems and serifs. The arcs are measured from the letter at the
current weight, so every weight gets the same point structure and the masters
stay compatible.

Upright only. The italic is a cursive and keeps its own construction.
"""
import math

XH = 1069


def arc(center, radii, start, end, segments):
    """Quadratic points from `start` to `end` degrees, without the starting point."""
    cx, cy = center
    rx, ry = radii
    step = math.radians(end - start) / segments
    angle = math.radians(start)
    out = []
    for _ in range(segments):
        half = angle + step / 2
        angle += step
        k = 1 / math.cos(step / 2)
        out.append(((cx + rx * math.cos(half) * k, cy + ry * math.sin(half) * k), 0))
        out.append(((cx + rx * math.cos(angle), cy + ry * math.sin(angle)), 1))
    return out


def _contours(coords, flags, ends):
    start, out = 0, []
    for end in ends:
        out.append([(coords[i], flags[i] & 1) for i in range(start, end + 1)])
        start = end + 1
    return out


def _join(parts):
    coords, flags, ends = [], [], []
    for part in parts:
        for p, f in part:
            coords.append(p)
            flags.append(f)
        ends.append(len(coords) - 1)
    return coords, flags, ends


def _span(points, y0, y1):
    xs = [p[0] for p, _ in points if y0 <= p[1] <= y1]
    return min(xs), max(xs)


def _arch(points, stem, overshoot, start_x=None):
    """Redraw one n-arch contour (27 points): right stem, inner arch, outer arch.

    `stem` is (left, right) of the stem the arch springs from.
    """
    pts = [p for p, _ in points]
    inner_x, outer_x = pts[0][0], pts[21][0]
    left, left_inner = stem
    top = max(p[1] for p in pts[14:22])
    r = (outer_x - left) / 2
    cx = (left + outer_x) / 2
    cy = top - r
    stroke = outer_x - inner_x
    # The counter runs exactly from one stem's inner edge to the other's, so
    # the arch meets both stems without a sliver, whatever their weights.
    icx = (left_inner + inner_x) / 2
    # The counter keeps its original height, so heavy weights keep an open
    # counter instead of a thick round cap over a narrow slot.
    inner_top = max(p[1] for p in pts[5:14])
    inner = ((inner_x - left_inner) / 2, max(inner_top - cy, r - stroke * overshoot))
    # The outer arch leaves the stem where the circle crosses its inner edge.
    # Where the stem's own top is cut back (the first arch), start left of that cut.
    far = start_x == "far"
    if far:
        start_x = left + 2
    angle = math.degrees(math.acos(max(-1, min(1, ((start_x or left_inner) - cx) / r))))
    out = points[:5]
    out.append(((inner_x, cy), 1))
    out += arc((icx, cy), inner, 0, 180, 4)
    out.append(((left_inner - stroke * 0.22, cy + inner[1] * 0.55), 1))
    lean = 0 if far else stroke * 0.06
    out.append((((start_x or left_inner) - lean, cy + r * math.sin(math.radians(angle))), 1))
    out += arc((cx, cy), (r, r), angle, 0, 4)
    out += points[22:]
    return out


def arches(name, coords, flags, ends):
    parts = _contours(coords, flags, ends)
    arch_slots = [i for i, part in enumerate(parts) if len(part) == 27]
    if not arch_slots:
        return coords, flags, ends
    # The first arch springs from the separate left stem; later arches from the
    # previous arch's right stem.
    def stem_like(part):
        ys = [p[1] for p, _ in part]
        return len(part) != 27 and min(ys) < 300 and max(ys) > 600
    stem_part = min((part for part in parts if stem_like(part)), key=lambda part: min(p[0] for p, _ in part))
    # Below the entry serif, so only the stem itself is measured.
    stem = _span(stem_part, 150, 800)
    # The stem's top is slanted back under the arch; the arch must start left of it.
    crown = max((p for p, _ in stem_part), key=lambda p: p[1])
    start_x = min(stem[1], crown[0])
    for slot in arch_slots:
        part = parts[slot]
        parts[slot] = _arch(part, stem, 0.86, start_x)
        # Later arches rise from the far side of the shared stem, so the two
        # circles cross in a clean valley above it.
        start_x = "far"
        pts = [p for p, _ in part]
        stem = (pts[0][0], pts[21][0])
    return _join(parts)


def u_bowl(coords, flags, ends):
    parts = _contours(coords, flags, ends)
    bowl = next((i for i, part in enumerate(parts) if len(part) == 24), None)
    stem = next((part for part in parts if len(part) == 12), None)
    if bowl is None or stem is None:
        return coords, flags, ends
    part = parts[bowl]
    pts = [p for p, _ in part]
    left, left_inner = pts[3][0], pts[11][0]
    # The right stem's left edge runs from point 2 up to point 3; point 8 is its right edge.
    right_inner, right = stem[2][0][0], stem[8][0][0]
    bottom = min(p[1] for p in pts)
    r = (right - left) / 2
    cx, cy = (left + right) / 2, bottom + r
    stroke = left_inner - left
    icx = (left_inner + right_inner) / 2
    inner = ((right_inner - left_inner) / 2, r - stroke * 0.86)
    # The bowl joins the right stem where that stem's inner edge begins.
    join_y = stem[2][0][1]
    start = math.degrees(math.asin(max(-1, min(1, (join_y - cy) / r))))
    out = [((left, cy), 1)] + part[4:11] + [((left_inner, cy), 1)]
    out += arc((icx, cy), inner, 180, 360, 4)
    # Turn inside the stem, so the join stays solid at every weight.
    out.append((((right_inner + right) / 2, join_y), 1))
    out.append(((cx + r * math.cos(math.radians(start)), join_y), 1))
    out += arc((cx, cy), (r, r), 360 + start, 180, 5)[:-1]
    parts[bowl] = out
    # The foot's left corner would poke out under the round bowl; tuck it inside.
    slot = next(i for i, part in enumerate(parts) if len(part) == 12)
    (fx, fy), on = parts[slot][0]
    if abs(fx - cx) < r:
        floor = cy - math.sqrt(r * r - (fx - cx) ** 2) + 8
        parts[slot] = [((fx, max(fy, floor)), on)] + parts[slot][1:]
    return _join(parts)


# Capital bowls: (contour length, [(inner start, inner end, outer start, outer end)]).
# The inner run goes bottom to top, the outer run top to bottom.
BOWLS = {
    "D": (21, [(2, 9, 12, 20)]),
    "P": (21, [(2, 9, 12, 20)]),
    "R": (35, [(9, 16, 19, 26)]),
    "B": (41, [(2, 8, 31, 40), (11, 19, 22, 30)]),
}


def cap_bowls(name, coords, flags, ends):
    """Straight bars out of the stem, then a semicircle; the counter follows on the same centre."""
    size, runs = BOWLS[name]
    parts = _contours(coords, flags, ends)
    slot = next((i for i, part in enumerate(parts) if len(part) == size), None)
    if slot is None:
        return coords, flags, ends
    part = parts[slot]
    pts = [p for p, _ in part]
    edits = []
    for i0, i1, o0, o1 in runs:
        left = pts[i0 - 1][0]
        outer_right = max(p[0] for p in pts[o0:o1 + 1])
        inner_right = max(p[0] for p in pts[i0:i1 + 1])
        oy0, oy1 = pts[o1][1], pts[o0][1]
        iy0, iy1 = pts[i0][1], pts[i1][1]
        ry = (oy1 - oy0) / 2
        rx = min(ry, outer_right - left)
        cx = outer_right - rx
        irx = max(inner_right - cx, 20)
        inner = [((cx, iy0), 1)] + arc((cx, (iy0 + iy1) / 2), (irx, (iy1 - iy0) / 2), -90, 90, 4)
        outer = [((cx, oy1), 1)] + arc((cx, (oy0 + oy1) / 2), (rx, ry), 90, -90, 4)
        edits += [(i0, i1, inner), (o0, o1, outer)]
    for a, b, new in sorted(edits, key=lambda e: -e[0]):
        part = part[:a] + new + part[b + 1:]
    parts[slot] = part
    return _join(parts)


FIGURES = ("zero", "two", "three", "five", "six", "eight", "nine")
# Joins in these are drawn exactly; the notch filler would only roughen them.
NO_TRAPS = ("zero", "two", "three", "five", "six", "eight", "nine", "s")
PLANNED = ("n", "h", "m", "u", "D", "P", "R", "B", "a", "g", "r", "f", "j", "y", "s") + FIGURES


def _ring(center, radii, clockwise, segments=8):
    """A closed ellipse starting at its top; clockwise for ink, counter-clockwise for a counter."""
    cx, cy = center
    end = 90 - 360 if clockwise else 90 + 360
    return [((cx, cy + radii[1]), 1)] + arc(center, radii, 90, end, segments)[:-1]


def a_bowl(coords, flags, ends):
    """Double-storey a: the bowl becomes an elliptical ring that runs into the stem."""
    parts = _contours(coords, flags, ends)
    bowl = next((i for i, part in enumerate(parts) if len(part) == 32), None)
    stem = next((part for part in parts if len(part) == 35), None)
    if bowl is None or stem is None:
        return coords, flags, ends
    pts = [p for p, _ in parts[bowl]]
    # Outer and inner ellipses each fill the original bowl's own extents, so the
    # bowl keeps its height and weight; the right side runs into the stem.
    stem_left, stem_right = stem[5][0][0], stem[24][0][0]
    o_left, o_bottom, o_top = pts[3][0], pts[0][1], pts[7][1]
    i_left, i_bottom, i_top = pts[19][0], pts[22][1], pts[15][1]
    o_right = (stem_left + stem_right) / 2
    outer = _ring(((o_left + o_right) / 2, (o_bottom + o_top) / 2),
                  ((o_right - o_left) / 2, (o_top - o_bottom) / 2), True)
    inner = _ring(((i_left + stem_left) / 2, (i_bottom + i_top) / 2),
                  ((stem_left - i_left) / 2, (i_top - i_bottom) / 2), False)
    parts[bowl:bowl + 1] = [outer, inner]
    return _join(parts)


def g_bowl(coords, flags, ends):
    """Single-storey g: an oval counter touching the stem, inside an elliptical bowl."""
    parts = _contours(coords, flags, ends)
    body = next((i for i, part in enumerate(parts) if len(part) == 27), None)
    hole = next((i for i, part in enumerate(parts) if len(part) == 13), None)
    if body is None or hole is None:
        return coords, flags, ends
    pts = [p for p, _ in parts[body]]
    inner = [p for p, _ in parts[hole]]
    stem_inner = inner[0][0]
    i_left, i_top, i_bottom = inner[6][0], inner[2][1], inner[10][1]
    o_left, o_top, o_bottom = pts[19][0], pts[23][1], pts[15][1]
    icx, cy = (i_left + stem_inner) / 2, (i_top + i_bottom) / 2
    irx, iry = (stem_inner - i_left) / 2, (i_top - i_bottom) / 2
    rx, ry = icx - o_left, (o_top - o_bottom) / 2
    ocy = (o_top + o_bottom) / 2
    a0 = -math.degrees(math.acos(max(-1, min(1, (stem_inner - icx) / rx))))
    # The ear leaves the bowl at its original height, so it stays a short flag.
    ear = math.degrees(math.asin(max(-1, min(1, (pts[25][1] - ocy) / ry))))
    join = (stem_inner, ocy + ry * math.sin(math.radians(a0)))
    outer = [(join, 1)] + arc((icx, ocy), (rx, ry), a0, ear - 360, 7)
    parts[body] = parts[body][:13] + outer + parts[body][26:]
    parts[hole] = [((stem_inner, cy), 1)] + arc((icx, cy), (irx, iry), 0, 360, 8)[:-1]
    return _join(parts)


def r_arm(coords, flags, ends):
    """The r shoulder is the left quarter of an n arch: same circle, same counter curve."""
    parts = _contours(coords, flags, ends)
    arm = next((i for i, part in enumerate(parts) if len(part) == 17), None)
    stem = next((part for part in parts if len(part) == 21), None)
    if arm is None or stem is None:
        return coords, flags, ends
    pts = [p for p, _ in parts[arm]]
    stem_left, stem_right = stem[0][0][0], stem[15][0][0]
    crown = max((p for p, _ in stem), key=lambda p: p[1])
    apex = pts[6]
    r = apex[0] - stem_left
    cx, cy = apex[0], apex[1] - r
    a0 = math.degrees(math.acos(max(-1, min(1, (crown[0] - cx) / r))))
    start = (crown[0], cy + r * math.sin(math.radians(a0)))
    thick = apex[1] - pts[14][1]
    irx, iry = cx - stem_right, r - thick
    a1 = math.degrees(math.acos(max(-1, min(1, (pts[12][0] - cx) / irx))))
    outer = [((start[0] - 30, start[1] - 60), 1), (start, 1)] + arc((cx, cy), (r, r), a0, 90, 2)
    inner = [((cx + irx * math.cos(math.radians(a1)), cy + iry * math.sin(math.radians(a1))), 1)]
    inner += arc((cx, cy), (irx, iry), a1, 180, 3)
    part = parts[arm]
    parts[arm] = part[:1] + outer + part[7:12] + inner
    return _join(parts)


def redraw(name, coords, flags, ends):
    if name in ("six", "nine"):
        return six_nine(name, coords, flags, ends)
    if name == "three":
        return three(coords, flags, ends)
    if name == "five":
        return five(coords, flags, ends)
    if name == "two":
        return two(coords, flags, ends)
    if name == "s":
        return s_curve(coords, flags, ends)
    if name in FIGURES:
        return figure_counters(name, coords, flags, ends)
    if name == "f":
        return f_hook(coords, flags, ends)
    if name == "j":
        return j_tail(coords, flags, ends)
    if name == "y":
        return y_tail(coords, flags, ends)
    if name == "r":
        return r_arm(coords, flags, ends)
    if name == "a":
        return a_bowl(coords, flags, ends)
    if name == "g":
        return g_bowl(coords, flags, ends)
    if name in ("n", "h", "m"):
        return arches(name, coords, flags, ends)
    if name == "u":
        return u_bowl(coords, flags, ends)
    if name in BOWLS:
        return cap_bowls(name, coords, flags, ends)
    return coords, flags, ends


# Every other upright letter and figure: each curve that turns a quarter between
# two extreme points becomes an exact quarter ellipse. Only off-curve points
# move, so the point structure, stems and serifs stay as they are.
QUARTER_GLYPHS = [c for c in "abcdefgijklopqrstvwxyzACEFGHIJKLMNOQSTUVWXYZ0123456789&"
                  if c not in "nhmuBDPR"]
AXIS = 4       # units a tangent may lean and still count as horizontal or vertical
MIN_RUN = 60   # skip small curves: serif brackets, terminal details


def _quarter(a, b, controls, a_flat):
    """Control points for a quarter ellipse from a to b; a_flat: the tangent at a is horizontal."""
    if a_flat:
        cx, cy = a[0], b[1]
        rx, ry = b[0] - cx, a[1] - cy
        unit = lambda phi: (cx + rx * math.sin(phi), cy + ry * math.cos(phi))
    else:
        cx, cy = b[0], a[1]
        rx, ry = a[0] - cx, b[1] - cy
        unit = lambda phi: (cx + rx * math.cos(phi), cy + ry * math.sin(phi))
    step = (math.pi / 2) / controls
    k = 1 / math.cos(step / 2)
    out = []
    for i in range(controls):
        mid = step * (i + 0.5)
        x, y = unit(mid)
        # Scale the mid point out from the centre to the tangent intersection.
        out.append((cx + (x - cx) * k, cy + (y - cy) * k))
    return out


def quarters(coords, flags, ends):
    """Returns new coords, flags and ends; one-control curves gain a second control."""
    parts = _contours(coords, flags, ends)
    for c, part in enumerate(parts):
        n = len(part)
        ons = [k for k in range(n) if part[k][1]]
        if len(ons) < 2:
            continue
        replace = {}
        for j, k0 in enumerate(ons):
            k1 = ons[(j + 1) % len(ons)]
            span = (k1 - k0) % n
            offs = [(k0 + s) % n for s in range(1, span)]
            if not offs:
                continue
            a, b = part[k0][0], part[k1][0]
            first, last = part[offs[0]][0], part[offs[-1]][0]
            if abs(b[0] - a[0]) < MIN_RUN or abs(b[1] - a[1]) < MIN_RUN:
                continue
            a_flat = abs(first[1] - a[1]) < AXIS and abs(last[0] - b[0]) < AXIS
            a_tall = abs(first[0] - a[0]) < AXIS and abs(last[1] - b[1]) < AXIS
            if a_flat == a_tall:
                continue
            controls = _quarter(a, b, max(2, len(offs)), a_flat)
            replace[offs[0]] = [(p, 0) for p in controls]
            for k in offs[1:]:
                replace[k] = []
        if replace:
            parts[c] = [q for k, pt in enumerate(part) for q in replace.get(k, [pt])]
    return _join(parts)


F_REACH = 0.3  # share of the old ball terminal the cut f still reaches


def f_hook(coords, flags, ends):
    """f: a quarter circle out of the stem, a short flat run, and a straight vertical cut."""
    parts = _contours(coords, flags, ends)
    slot = next((i for i, part in enumerate(parts) if len(part) == 44), None)
    if slot is None:
        return coords, flags, ends
    part = parts[slot]
    pts = [p for p, _ in part]
    left, right = pts[0][0], pts[43][0]
    top = pts[17][1]
    # A short flat run past the quarter circle: the cut stops before the next
    # letter, so f needs no ligatures.
    tip = pts[17][0] + (max(p[0] for p in pts[17:26]) - pts[17][0]) * F_REACH
    thick = top - min(pts[28][1], pts[29][1])
    r = pts[17][0] - left
    cx, cy = left + r, top - r
    outer = [((left, cy), 1)] + arc((cx, cy), (r, r), 180, 90, 2)
    cut = [((tip, top), 1), ((tip, top - thick), 1), ((cx, top - thick), 1)]
    inner = arc((cx, cy), (r - (right - left), r - thick), 90, 180, 2)
    parts[slot] = part[:10] + outer + cut + inner + part[39:]
    return _join(parts)


def j_tail(coords, flags, ends):
    """j: the stem turns through a quarter circle into a short flat tail with a straight cut."""
    parts = _contours(coords, flags, ends)
    slot = next((i for i, part in enumerate(parts) if len(part) == 38), None)
    if slot is None:
        return coords, flags, ends
    part = parts[slot]
    pts = [p for p, _ in part]
    left, right = pts[21][0], pts[31][0]
    bottom = pts[0][1]
    tip = min(p[0] for p in pts[1:10])
    thick = pts[10][1] - bottom
    r = right - pts[0][0]
    cx, cy = pts[0][0], bottom + r
    outer = [((right, cy), 1)] + arc((cx, cy), (r, r), 0, -90, 2)
    cut = [((tip, bottom), 1), ((tip, bottom + thick), 1), ((cx, bottom + thick), 1)]
    inner = arc((cx, cy), (r - (right - left), r - thick), 270, 360, 2)
    parts[slot] = part[21:32] + outer + cut + inner
    return _join(parts)


def y_tail(coords, flags, ends):
    """y: the right diagonal bends through a circular arc into a flat tail with a straight cut."""
    parts = _contours(coords, flags, ends)
    slot = next((i for i, part in enumerate(parts) if len(part) == 27), None)
    if slot is None:
        return coords, flags, ends
    part = parts[slot]
    pts = [p for p, _ in part]
    a, b = pts[22], pts[23]
    length = math.dist(a, b)
    dx, dy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    nx, ny = dy, -dx  # right of travel: the side the tail turns toward
    bottom = pts[0][1]
    r = (bottom - b[1]) / (ny - 1)
    cx, cy = b[0] + r * nx, b[1] + r * ny
    start = math.degrees(math.atan2(b[1] - cy, b[0] - cx))
    # Stroke width: distance from the inner edge point to the outer edge line.
    p = pts[17]
    width = abs((p[0] - a[0]) * dy - (p[1] - a[1]) * dx)
    tip = min(q[0] for q in pts[1:10])
    outer = arc((cx, cy), (r, r), start, -90, 3)
    cut = [((tip, bottom), 1), ((tip, bottom + width), 1), ((cx, bottom + width), 1)]
    inner = arc((cx, cy), (r - width, r - width), -90, start, 3)
    parts[slot] = part[18:24] + outer + cut + inner
    return _join(parts)


def _signed_area(points):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1])) / 2


def figure_counters(name, coords, flags, ends):
    """Figures: every counter becomes an ellipse filling its own extents; 0 is a ring of two ellipses."""
    parts = _contours(coords, flags, ends)
    for i, part in enumerate(parts):
        pts = [p for p, _ in part]
        hole = _signed_area(pts) > 0  # TrueType ink runs clockwise; counters run the other way
        if not hole and name != "zero":
            continue
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        center = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
        radii = ((max(xs) - min(xs)) / 2, (max(ys) - min(ys)) / 2)
        parts[i] = _ring(center, radii, not hole)
    return _join(parts)


# ----- Figures and s: built from ellipse arcs, straight tangents and cut ends -----

def _pt(e, t):
    cx, cy, rx, ry = e
    return (cx + rx * math.cos(math.radians(t)), cy + ry * math.sin(math.radians(t)))


def _arc(e, start, end, segments):
    cx, cy, rx, ry = e
    return arc((cx, cy), (rx, ry), start, end, segments)


def _angle_at_x(e, x, upper):
    """The angle where ellipse e reaches x, on its upper or lower half."""
    cx, cy, rx, ry = e
    t = math.degrees(math.acos(max(-1, min(1, (x - cx) / rx))))
    return t if upper else -t


def _tangent_from(q, e, lo, hi):
    """Angle in [lo, hi] where the line from q touches ellipse e."""
    cx, cy, rx, ry = e

    def f(t):
        r = math.radians(t)
        px, py = cx + rx * math.cos(r), cy + ry * math.sin(r)
        tx, ty = -rx * math.sin(r), ry * math.cos(r)
        return (px - q[0]) * ty - (py - q[1]) * tx

    steps = 240
    prev_t, prev = lo, f(lo)
    for i in range(1, steps + 1):
        t = lo + (hi - lo) * i / steps
        cur = f(t)
        if prev == 0 or (prev < 0) != (cur < 0):
            a, b, fa = prev_t, t, prev
            for _ in range(40):
                m = (a + b) / 2
                fm = f(m)
                if (fa < 0) == (fm < 0):
                    a, fa = m, fm
                else:
                    b = m
            return (a + b) / 2
        prev_t, prev = t, cur
    return (lo + hi) / 2


def _common_tangent(e1, w1, e2, w2):
    t1 = sum(w1) / 2
    t2 = sum(w2) / 2
    for _ in range(12):
        t2 = _tangent_from(_pt(e1, t1), e2, *w2)
        t1 = _tangent_from(_pt(e2, t2), e1, *w1)
    return t1, t2


def _box(cx, cy, rx, ry):
    return (cx, cy, abs(rx), abs(ry))


def six_nine(name, coords, flags, ends):
    """6 and 9: an elliptical ring for the bowl and a tail stroke whose edges are elliptical arcs."""
    parts = _contours(coords, flags, ends)
    if len(parts) != 1 or len(parts[0]) not in (43, 44):
        return coords, flags, ends
    p = [q for q, _ in parts[0]]
    if name == "six":
        o_left, o_right, o_bottom, o_top = p[4][0], p[38][0], p[0][1], p[34][1]
        i_left, i_right, i_bottom, i_top = min(p[15][0], p[29][0]), p[23][0], p[19][1], p[26][1]
        outer = _box((o_left + o_right) / 2, (o_bottom + o_top) / 2, (o_right - o_left) / 2, (o_top - o_bottom) / 2)
        cy = outer[1]
        tail_out = _box(p[9][0], cy, p[9][0] - o_left, p[9][1] - cy)
        tail_in = _box(p[10][0], cy, p[10][0] - i_left, p[10][1] - cy)
        tail = ([((o_left, cy), 1)] + _arc(tail_out, 180, 90, 3) + [(p[10], 1)]
                + _arc(tail_in, 90, 180, 3))
    else:
        o_left, o_right, o_bottom, o_top = p[30][0], p[39][0], p[26][1], p[35][1]
        i_left, i_right, i_bottom, i_top = p[14][0], max(p[6][0], p[21][0]), p[18][1], p[10][1]
        outer = _box((o_left + o_right) / 2, (o_bottom + o_top) / 2, (o_right - o_left) / 2, (o_top - o_bottom) / 2)
        cy = outer[1]
        tail_out = _box(p[0][0], cy, o_right - p[0][0], cy - p[0][1])
        tail_in = _box(p[1][0], cy, i_right - p[1][0], cy - p[1][1])
        tail = ([((o_right, cy), 1)] + _arc(tail_out, 0, -90, 3) + [(p[1], 1)]
                + _arc(tail_in, -90, 0, 3))
    inner = _box((i_left + i_right) / 2, (i_bottom + i_top) / 2, (i_right - i_left) / 2, (i_top - i_bottom) / 2)
    ring = _ring(outer[:2], outer[2:], True)
    hole = _ring(inner[:2], inner[2:], False)
    return _join([ring, hole, tail])


def three(coords, flags, ends):
    """3: two stacked elliptical arcs meeting at the waist, a short bar, straight cut ends."""
    parts = _contours(coords, flags, ends)
    if len(parts) != 1 or len(parts[0]) != 65:
        return coords, flags, ends
    p = [q for q, _ in parts[0]]
    t_out = _box(p[48][0], (p[48][1] + p[56][1]) / 2, p[52][0] - p[48][0], (p[48][1] - p[56][1]) / 2)
    t_in = _box(p[33][0], (p[33][1] + p[25][1]) / 2, p[29][0] - p[33][0], (p[33][1] - p[25][1]) / 2)
    b_out = _box(p[0][0], (p[0][1] + p[57][1]) / 2, p[61][0] - p[0][0], (p[57][1] - p[0][1]) / 2)
    b_in = _box(p[14][0], (p[14][1] + p[22][1]) / 2, p[18][0] - p[14][0], (p[22][1] - p[14][1]) / 2)
    top = _angle_at_x(t_out, p[44][0], True)
    bottom = _angle_at_x(b_out, p[3][0], False)
    waist_x = p[56][0]
    t_waist = _angle_at_x(t_out, waist_x, False)
    b_waist = _angle_at_x(b_out, waist_x, True)
    bi_waist = _angle_at_x(b_in, p[22][0], True)
    ti_waist = _angle_at_x(t_in, p[25][0], False)
    bar = p[23][0]
    bi = _pt(b_in, bi_waist)
    ti = _pt(t_in, ti_waist)
    out = [(_pt(t_out, top), 1)] + _arc(t_out, top, t_waist, 5)
    out += [(_pt(b_out, b_waist), 1)] + _arc(b_out, b_waist, bottom, 6)
    out += [(_pt(b_in, bottom), 1)] + _arc(b_in, bottom, bi_waist, 6)
    out += [((bar, bi[1]), 1), ((bar, ti[1]), 1), (ti, 1)]
    out += _arc(t_in, ti_waist, top, 5)
    return _join([out])


def five(coords, flags, ends):
    """5: an elliptical bowl under the original flag and stem, with a straight cut end."""
    parts = _contours(coords, flags, ends)
    if len(parts) != 1 or len(parts[0]) != 44:
        return coords, flags, ends
    part = parts[0]
    p = [q for q, _ in part]
    b_out = _box(p[0][0], (p[0][1] + p[36][1]) / 2, p[40][0] - p[0][0], (p[36][1] - p[0][1]) / 2)
    b_in = _box(p[14][0], (p[14][1] + p[22][1]) / 2, p[18][0] - p[14][0], (p[22][1] - p[14][1]) / 2)
    # Rise straight from the stem's own edge, so no notch opens at the join.
    start = _angle_at_x(b_out, p[32][0], True)
    bottom = _angle_at_x(b_out, p[3][0], False)
    end = _angle_at_x(b_in, p[22][0], True)
    out = part[25:33] + [(_pt(b_out, start), 1)] + _arc(b_out, start, bottom, 7)
    out += [(_pt(b_in, bottom), 1)] + _arc(b_in, bottom, end, 7) + part[23:25]
    return _join([out])


def two(coords, flags, ends):
    """2: an elliptical top, a straight diagonal tangent to it, the original base, a straight cut end."""
    parts = _contours(coords, flags, ends)
    if len(parts) != 1 or len(parts[0]) != 44:
        return coords, flags, ends
    part = parts[0]
    p = [q for q, _ in part]
    t_out = _box(p[27][0], p[31][1], p[31][0] - p[27][0], p[27][1] - p[31][1])
    t_in = _box(p[11][0], p[8][1], p[8][0] - p[11][0], p[11][1] - p[8][1])
    top = _angle_at_x(t_out, p[23][0], True)
    t_o = _tangent_from(p[39], t_out, -90, 30)
    t_i = _tangent_from(p[1], t_in, -90, 30)
    out = part[0:2] + [(_pt(t_in, t_i), 1)] + _arc(t_in, t_i, top, 5)
    out += [(_pt(t_out, top), 1)] + _arc(t_out, top, t_o, 5) + part[39:44]
    return _join([out])


def s_curve(coords, flags, ends):
    """s: two offset elliptical arcs joined by straight common tangents, with straight cut ends."""
    parts = _contours(coords, flags, ends)
    if len(parts) != 1 or len(parts[0]) != 53:
        return coords, flags, ends
    p = [q for q, _ in parts[0]]
    u_out = _box(p[27][0], p[23][1], p[27][0] - p[23][0], p[27][1] - p[23][1])
    u_in = _box(p[38][0], p[41][1], p[38][0] - p[41][0], p[38][1] - p[41][1])
    l_out = _box(p[0][0], p[49][1], p[49][0] - p[0][0], p[49][1] - p[0][1])
    l_in = _box(p[11][0], p[15][1], p[15][0] - p[11][0], p[15][1] - p[11][1])
    top = _angle_at_x(u_out, p[30][0], True)
    bottom = _angle_at_x(l_out, p[3][0], False)
    a1, a2 = _common_tangent(l_in, (40, 170), u_out, (180, 280))
    b1, b2 = _common_tangent(u_in, (200, 320), l_out, (-10, 110))
    out = [(_pt(l_out, bottom), 1), (_pt(l_in, bottom), 1)] + _arc(l_in, bottom, a1, 7)
    out += [(_pt(u_out, a2), 1)] + _arc(u_out, a2, top, 7)
    out += [(_pt(u_in, top), 1)] + _arc(u_in, top, b1, 7)
    out += [(_pt(l_out, b2), 1)] + _arc(l_out, b2, bottom, 7)[:-1]
    return _join([out])
