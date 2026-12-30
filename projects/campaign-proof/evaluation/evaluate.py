"""Test the method on simulated shops where the true effect is known.

    python evaluation/evaluate.py
    python evaluation/evaluate.py --seed 7 --shops 100

A real campaign never shows its true effect, so a simulation is the only way
to count wrong verdicts. The shops are SIMULATED, not real businesses.
"""

import argparse
import math
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from campaignproof.measure import measure  # noqa: E402

START = date(2026, 1, 1)
WEEK = [0.85, 0.8, 0.85, 0.95, 1.3, 1.2, 1.05]  # Monday to Sunday


def simulate(rng, effect, history, days):
    """One shop: weekday pattern, steady growth, and good and bad spells."""
    size, growth = rng.uniform(4000, 40000), rng.uniform(-0.005, 0.015)
    noise, spell = rng.uniform(0.08, 0.25), 0.0
    sales = {}
    for number in range(history + days):
        day = START + timedelta(days=number)
        spell = 0.5 * spell + rng.gauss(0, 0.05)
        value = size * WEEK[day.weekday()] * (1 + growth) ** (number / 7) * math.exp(spell + rng.gauss(0, noise))
        sales[day] = value * (1 + effect if number >= history else 1)
    return sales, START + timedelta(days=history), START + timedelta(days=history + days - 1)


def run(shops, seed, history, days):
    rows = []
    for effect in (0.0, 0.15, 0.30, 0.50):
        rng = random.Random(f"{seed}-{effect}-{history}-{days}")
        simple = ours = wrong_way = inside = 0
        for _ in range(shops):
            result = measure(*simulate(rng, effect, history, days))
            simple += result.actual > result.before * 1.10
            ours += result.verdict == "up"
            wrong_way += result.verdict == "down"
            inside += result.low <= effect <= result.high
        rows.append((effect, *(100 * n / shops for n in (simple, ours, wrong_way, inside))))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--shops", type=int, default=500)
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()
    print(f"{args.shops} simulated shops in each row, seed {args.seed}")
    for history, days in ((120, 7), (120, 14), (240, 14)):
        print(f"\n{history} days of history, {days}-day campaign")
        print("true effect | simple rule says up | app says up | app says down | range holds the truth")
        for effect, *shares in run(args.shops, args.seed, history, days):
            print(f"{effect:>10.0%}  | " + " | ".join(f"{share:>16.0f}%" for share in shares))
    print("\nSimple rule: sales are more than 10% above the same number of days just before.")


if __name__ == "__main__":
    main()
