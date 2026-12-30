"""Charts as SVG text, so the app needs no chart library and reports print sharply."""

from datetime import timedelta

from markupsafe import Markup, escape

WIDTH, HEIGHT, LEFT, RIGHT, TOP, BOTTOM = 860, 280, 64, 16, 30, 34


def _steps(top):
    """Round numbers for the axis, from 0 to above the highest value."""
    size = 1
    while top / size > 5:
        size *= 2 if str(size)[0] in "15" else 2.5
        size = int(size)
    count = int(top // size) + 1
    return [size * n for n in range(count + 1)]


def sales_chart(sales, words, start=None, end=None, expected=None, days_before=42):
    """Daily sales as a line, with the campaign days marked and the expected sales dashed."""
    first = max(min(sales), start - timedelta(days=days_before)) if start else max(min(sales), max(sales) - timedelta(days=90))
    last = min(max(sales), end) if end else max(sales)
    days = [first + timedelta(days=n) for n in range((last - first).days + 1)]
    steps = _steps(max([sales[d] for d in days] + list((expected or {}).values()) + [1]))
    slot = (WIDTH - LEFT - RIGHT) / len(days)

    def x(day):
        return LEFT + slot * ((day - first).days + 0.5)

    def y(value):
        return HEIGHT - BOTTOM - (HEIGHT - TOP - BOTTOM) * value / steps[-1]

    def line(points, name):
        return f'<polyline class="{name}" points="' + " ".join(f"{x(d):.1f},{y(v):.1f}" for d, v in points) + '"/>'

    out = [f'<svg class="chart" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-label="{escape(words("chart"))}">']
    if start:
        left = x(start) - slot / 2
        out.append(f'<rect class="band" x="{left:.1f}" y="{TOP}" width="{x(last) + slot / 2 - left:.1f}" height="{HEIGHT - TOP - BOTTOM}"/>')
        out.append(f'<text class="label" x="{min(left, WIDTH - 110):.1f}" y="{TOP - 10}">{escape(words("chart_campaign"))}</text>')
    for step in steps:
        out.append(f'<line class="grid" x1="{LEFT}" x2="{WIDTH - RIGHT}" y1="{y(step):.1f}" y2="{y(step):.1f}"/>'
                   f'<text x="{LEFT - 8}" y="{y(step) + 4:.1f}" text-anchor="end">{escape(words.money(step))}</text>')
    for day in days[::max(1, -(-len(days) // 6))]:
        if x(day) < WIDTH - 60:
            out.append(f'<text x="{x(day):.1f}" y="{HEIGHT - 10}">{escape(words.day(day).rsplit(" ", 1)[0])}</text>')
    if expected:
        out.append(line(sorted(expected.items()), "expected"))
    out.append(line([(d, sales[d]) for d in days], "actual"))
    for day in days:
        text = f"{words.day(day)}: {words.money(sales[day])}"
        if expected and day in expected:
            text += f" ({words('chart_expected')}: {words.money(expected[day])})"
        out.append(f'<g class="hit"><rect x="{x(day) - slot / 2:.1f}" y="{TOP}" width="{slot:.1f}" height="{HEIGHT - TOP - BOTTOM}"/>'
                   f'<circle cx="{x(day):.1f}" cy="{y(sales[day]):.1f}" r="4"/><title>{escape(text)}</title></g>')
    return Markup("".join(out) + "</svg>")
