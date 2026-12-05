"""Weight-compatible serif drawings in the native, 1000-unit design grid."""

from fontTools.misc.roundTools import otRound
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates


def contours(glyph):
    start = 0
    for end in glyph.endPtsOfContours:
        yield (
            list(glyph.coordinates[start : end + 1]),
            list(glyph.flags[start : end + 1]),
        )
        start = end + 1


def bounds(points):
    xs, ys = zip(*points)
    return min(xs), min(ys), max(xs), max(ys)


def assemble(parts):
    result = TTGlyphPen(None).glyph()
    result.numberOfContours = len(parts)
    result.coordinates = GlyphCoordinates([])
    result.endPtsOfContours = []
    from array import array

    result.flags = array("B")
    for points, flags in parts:
        result.coordinates.extend([(otRound(x), otRound(y)) for x, y in points])
        result.flags.extend(flags)
        result.endPtsOfContours.append(len(result.coordinates) - 1)
    return result


def facet_dot(box, italic):
    # A small chamfered lozenge with rounded faces, not a sharp four-point diamond.
    l, b, r, t = box
    cx, cy = (l + r) / 2, (b + t) / 2
    rx, ry = (r - l) * 0.495, (t - b) * 0.49
    pen = TTGlyphPen(None)

    def p(x, y):
        return otRound(cx + x * rx + y * ry * (0.16 if italic else 0.07)), otRound(
            cy + y * ry
        )

    pen.moveTo(p(-0.15, 1))
    for end, control, corner in [
        ((0.83, 0.58), (1, 0.48), (1, 0.25)),
        ((0.62, -0.78), (0.47, -1), (0.19, -1)),
        ((-0.83, -0.58), (-1, -0.46), (-1, -0.22)),
        ((-0.59, 0.81), (-0.42, 1), (-0.15, 1)),
    ]:
        pen.lineTo(p(*end))
        pen.qCurveTo(p(*control), p(*corner))
    pen.closePath()
    return next(iter(contours(pen.glyph())))


def round_quarter(start, end, horizontal_first):
    """Two tangent-intersection quadratics through a quarter ellipse."""
    x, y = start
    dx, dy = end[0] - x, end[1] - y
    k = 0.4142135623730951
    h = 0.7071067811865476
    if horizontal_first:
        return [
            (x + dx * k, y),
            (x + dx * h, y + dy * (1 - h)),
            (end[0], end[1] - dy * k),
            end,
        ]
    return [
        (x, y + dy * k),
        (x + dx * (1 - h), y + dy * h),
        (end[0] - dx * k, end[1]),
        end,
    ]


def single_g(width, oval, italic):
    # An open, tapered descending hook and a short rising entry on the right.
    # Measure the underlying o so the counter and hairline follow the text cut.
    outer, inner = [bounds(c) for c, _ in contours(oval)]
    height = outer[3] + outer[1]
    shear = 0.185 if italic else 0
    left = 31 if italic else 41
    right = width - (33 if italic else 43) - shear * height
    span = right - left
    stem = min(0.335 * span, (inner[0] - outer[0]) * 0.94)
    hair = (outer[3] - inner[3]) * 0.82
    mid = (left + right) / 2
    floor, top = -0.024 * height, 1.024 * height
    pen = TTGlyphPen(None)

    def pt(x, y):
        return (otRound(x + shear * y), otRound(y))

    def line(x, y):
        pen.lineTo(pt(x, y))

    def curve(x1, y1, x2, y2):
        pen.qCurveTo(pt(x1, y1), pt(x2, y2))

    pen.moveTo(pt(right + 9, height + 4))
    curve(right, height - 21, right, height - 48)
    line(right, -0.115 * height)
    curve(right, -0.433 * height, mid - 7, -0.433 * height)
    curve(left + 0.11 * span, -0.433 * height, left - 7, -0.274 * height)
    line(left + 0.040 * span, -0.174 * height)
    curve(left + 0.16 * span, -0.433 * height + hair, mid - 5, -0.433 * height + hair)
    curve(right - stem, -0.433 * height + hair, right - stem, -0.09 * height)
    line(right - stem, 0.125 * height)
    curve(mid + 0.10 * span, floor, mid - 0.065 * span, floor)

    # Split each quadrant at 45 degrees for a rounder, smoother bowl.
    def quadrant(start, end, horizontal):
        a, b, c, d = round_quarter(start, end, horizontal)
        curve(*a, *b)
        curve(*c, *d)

    quadrant((mid - 0.065 * span, floor), (left, 0.476 * height), True)
    quadrant((left, 0.476 * height), (mid - 0.035 * span, top), False)
    curve(mid + 0.17 * span, top, right - 0.62 * stem, 0.919 * height)
    line(right - 5, height + 5)
    pen.closePath()
    # Counter, opposite winding. Its right edge follows the shoulder, then the stem.
    il, ir = left + stem, right - stem
    ic = (il + ir) / 2
    pen.moveTo(pt(ir, 0.56 * height))
    curve(ir, top - hair, ic, top - hair)
    quadrant((ic, top - hair), (il, 0.50 * height), True)
    quadrant((il, 0.50 * height), (ic, floor + hair), False)
    curve(ir, floor + hair, ir, 0.36 * height)
    line(ir, 0.56 * height)
    pen.closePath()
    return pen.glyph()


def fit_superior(glyph, old):
    a, b, c, d = bounds(glyph.coordinates)
    l, f, r, t = bounds(old.coordinates)
    return assemble(
        [
            (
                [
                    ((x - a) * (r - l) / (c - a) + l, (y - b) * (t - f) / (d - b) + f)
                    for x, y in pts
                ],
                fl,
            )
            for pts, fl in contours(glyph)
        ]
    )


def replace_dot(old, name, italic):
    parts = list(contours(old))
    # The roman i has an independent foot serif, shorter than its dot.
    if name in ("i", "j"):
        index = max(range(len(parts)), key=lambda i: bounds(parts[i][0])[1])
    else:
        index = min(
            range(len(parts)),
            key=lambda i: bounds(parts[i][0])[3] - bounds(parts[i][0])[1],
        )
    parts[index] = facet_dot(bounds(parts[index][0]), italic)
    return assemble(parts)


def kicked_R(old, italic):
    # Preserve the serif stem, bowl and branch. Cut a sweeping leg to the
    # baseline with a slight angled end in place of the upstream foot serif.
    parts = list(contours(old))
    index = 3 if italic else 2
    pts, flags = parts[index]
    lo, hi = (5, 36) if italic else (4, 34)
    assert len(pts) == (44 if italic else 42)
    left, ly = pts[lo]
    right, ry = pts[hi]
    edge = max(x for x, y in pts if y < 85) - 7
    thick = max(25, right - left)
    inner = edge - thick
    path = (
        [(inner, 0), (left + 0.36 * (inner - left), ly * 0.61)]
        + pts[lo : hi + 1]
        + [(right + 0.39 * (edge - right), ry * 0.44), (edge, 10)]
    )
    marks = [1, 0] + flags[lo : hi + 1] + [0, 1]
    parts[index] = (path, marks)
    return assemble(parts)
