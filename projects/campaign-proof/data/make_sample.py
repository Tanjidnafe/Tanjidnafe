"""Make data/sample_orders.csv, an INVENTED restaurant. Run: python data/make_sample.py

The sample holds two campaigns with a known truth:
- 20 to 29 November 2026: Kacchi Biryani orders were raised by about 45%.
- 1 to 7 October 2026: nothing was changed, as if a boosted post had no effect.
"""

import csv
import random
from datetime import date, datetime, timedelta
from pathlib import Path

MENU = [("Kacchi Biryani", 280, 22), ("Chicken Biryani", 180, 24), ("Beef Tehari", 200, 14), ("Chicken Burger", 160, 16),
        ("Margherita Pizza", 450, 6), ("Chicken Chow Mein", 190, 11), ("Thai Soup", 220, 7), ("Morog Polao", 230, 9)]
SIDES = [("Borhani", 60), ("Soft Drink", 40), ("Firni", 70), ("French Fries", 90)]
WEEK = [0.85, 0.8, 0.85, 0.95, 1.35, 1.15, 1.05]
HOURS = [12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22]
HOUR_WEIGHTS = [5, 10, 9, 4, 3, 4, 7, 12, 14, 11, 5]


def main():
    rng = random.Random(41)
    first, last = date(2026, 6, 15), date(2026, 12, 6)
    regulars = [f"C{n:04d}" for n in range(1, 141)]
    stopped = set(regulars[:18])  # regulars who stop ordering in October
    rows, number, day = [], 1000, first
    while day <= last:
        weeks = (day - first).days / 7
        orders = round(24 * WEEK[day.weekday()] * 1.006 ** weeks * rng.lognormvariate(0, 0.13))
        campaign = date(2026, 11, 20) <= day <= date(2026, 11, 29)
        extra = sum(rng.random() < 0.45 for _ in range(round(orders * 0.2))) if campaign else 0
        for n in range(orders + extra):
            number += 1
            when = datetime(day.year, day.month, day.day, rng.choices(HOURS, HOUR_WEIGHTS)[0], rng.randrange(60))
            pool = [c for c in regulars if day < date(2026, 10, 10) or c not in stopped]
            customer = rng.choice(pool) if rng.random() < 0.45 else f"G{number}"
            weights = [w * (0.55 if name == "Thai Soup" and day > date(2026, 11, 8) else 1) for name, _, w in MENU]
            name, price, _ = MENU[0] if n >= orders else rng.choices(MENU, weights)[0]
            status = "Cancelled" if rng.random() < 0.02 else "Delivered"
            basket = [(name, price, rng.choices([1, 2, 3], [70, 24, 6])[0])]
            likes_borhani = "Biryani" in name or name in ("Beef Tehari", "Morog Polao")
            if rng.random() < 0.45:
                side = rng.choices(SIDES, [9, 3, 3, 0.5] if likes_borhani else [0.5, 6, 1, 6])[0]
                basket.append((*side, basket[0][2]))
            for item, unit, quantity in basket:
                rows.append([f"S{number}", when.strftime("%d/%m/%Y %H:%M"), customer, item, quantity, unit * quantity, status])
        day += timedelta(days=1)
    with open(Path(__file__).with_name("sample_orders.csv"), "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["Order No", "Date", "Customer", "Item", "Qty", "Line Total", "Status"])
        writer.writerows(rows)
    print(len(rows), "lines written")


if __name__ == "__main__":
    main()
