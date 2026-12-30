"""Facts about a shop's orders, and a few ideas that follow from them."""

from collections import Counter, defaultdict
from datetime import date, timedelta
from itertools import combinations

RECENT_DAYS = 28


def overview(lines):
    """Everything the client page shows, or None without orders."""
    if not lines:
        return None
    last = date.fromisoformat(lines[-1]["day"])
    recent_from = (last - timedelta(days=RECENT_DAYS - 1)).isoformat()
    before_from = (last - timedelta(days=2 * RECENT_DAYS - 1)).isoformat()
    recent = [x for x in lines if x["day"] >= recent_from]
    before = [x for x in lines if before_from <= x["day"] < recent_from]
    enough = lines[0]["day"] <= before_from
    orders = {(x["day"], x["order_no"]) for x in recent}
    sales = sum(x["amount"] for x in recent)
    return {
        "first": date.fromisoformat(lines[0]["day"]), "last": last, "sales": sales, "orders": len(orders),
        "average": sales / len(orders),
        "before": sum(x["amount"] for x in before) if enough else None,
        "items": _items(recent, before if enough else []),
        "hours": _hours(lines, last), "customers": _customers(lines, last), "pairs": _pairs(lines),
    }


def _items(recent, before):
    now, earlier = Counter(), Counter()
    for line in recent:
        now[line["item"]] += line["amount"]
    for line in before:
        earlier[line["item"]] += line["amount"]
    return [{"item": item, "sales": sales, "change": sales / earlier[item] - 1 if earlier[item] else None}
            for item, sales in now.most_common()]


def _hours(lines, last, weeks=8):
    """Average orders for each weekday and hour in the last weeks. None without times."""
    start = (last - timedelta(days=7 * weeks - 1)).isoformat()
    orders = {(x["day"], x["order_no"]): x["hour"] for x in lines if x["day"] >= start and x["hour"] is not None}
    if not orders:
        return None
    weeks = max(1, min(weeks, ((last - date.fromisoformat(lines[0]["day"])).days + 1) // 7))
    counts = Counter((date.fromisoformat(day).weekday(), hour) for (day, _), hour in orders.items())
    hours = range(min(h for _, h in counts), max(h for _, h in counts) + 1)
    return {"hours": list(hours), "grid": [[counts[(d, h)] / weeks for h in hours] for d in range(7)]}


def _customers(lines, last):
    """Repeat customers, and regulars who stopped coming. None without customer codes."""
    days = defaultdict(set)
    for line in lines:
        if line["customer"]:
            days[line["customer"]].add(date.fromisoformat(line["day"]))
    if len(days) < 20:
        return None
    lapsed = 0
    for visits in days.values():
        if len(visits) >= 4:
            usual_gap = (max(visits) - min(visits)).days / (len(visits) - 1)
            lapsed += (last - max(visits)).days > max(21, 3 * usual_gap)
    return {"known": len(days), "repeat": sum(len(v) > 1 for v in days.values()) / len(days),
            "regulars": sum(len(v) >= 4 for v in days.values()), "lapsed": lapsed}


def _pairs(lines, at_least=20):
    """Items that are bought together more often than chance would give."""
    baskets = defaultdict(set)
    for line in lines:
        baskets[(line["day"], line["order_no"])].add(line["item"])
    single, pairs = Counter(), Counter()
    for basket in baskets.values():
        single.update(basket)
        pairs.update(combinations(sorted(basket), 2))
    found = [{"a": a, "b": b, "orders": n, "times": n * len(baskets) / (single[a] * single[b])}
             for (a, b), n in pairs.items() if n >= at_least]
    return sorted((p for p in found if p["times"] >= 1.3), key=lambda p: -p["orders"] * (p["times"] - 1))[:5]


def ideas(facts):
    """At most four next steps, as (key, values). The words are in words.py."""
    result = []
    if facts["pairs"]:
        pair = facts["pairs"][0]
        result.append(("combo", {"a": pair["a"], "b": pair["b"], "orders": pair["orders"]}))
    if facts["customers"] and facts["customers"]["lapsed"] >= 5:
        result.append(("lapsed", {"count": facts["customers"]["lapsed"]}))
    if facts["hours"]:
        totals = [sum(row) for row in facts["hours"]["grid"]]
        open_days = [d for d in range(7) if totals[d] > 0]
        quiet = min(open_days, key=lambda d: totals[d])
        usual = sum(totals) / len(open_days)
        if totals[quiet] < 0.85 * usual:
            result.append(("quiet", {"weekday": quiet, "percent": round(100 * (1 - totals[quiet] / usual))}))
    falling = [i for i in facts["items"] if i["change"] is not None and i["change"] < -0.2
               and i["sales"] > 0.03 * facts["sales"]]
    if falling:
        worst = min(falling, key=lambda i: i["change"] * i["sales"])
        result.append(("falling", {"item": worst["item"], "percent": round(-100 * worst["change"])}))
    return result
