"""Sort Banglish/English shop messages by intent. Standard library only.

Method: character n-grams -> TF-IDF vectors -> one average vector (centroid)
per label -> cosine similarity. Unclear messages go to a human.
"""
import argparse
import csv
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"

# Money or an unhappy customer is involved: a person must always answer.
ALWAYS_HUMAN = {"complaint", "payment"}
PHONE = re.compile(r"(?<!\d)(?:\+?88)?01\d(?:[ -]?\d){8}(?!\d)")


def normalise(text):
    """Lowercase, drop punctuation, squeeze repeats: 'Daaam??' -> 'dam'."""
    text = re.sub(r"[^\w\s]|_", " ", text.lower())
    text = re.sub(r"([^\W\d])\1+", r"\1", text)  # letters only, never digits
    return " ".join(text.split())


def features(text):
    """Whole words plus 3- and 4-letter pieces, so spelling variants overlap."""
    found = Counter()
    for word in normalise(text).split():
        found["w:" + word] += 1
        padded = f"<{word}>"
        for size in (3, 4):
            for i in range(len(padded) - size + 1):
                found[padded[i:i + size]] += 1
    return found


def unit(vector):
    length = math.sqrt(sum(v * v for v in vector.values()))
    return {k: v / length for k, v in vector.items()} if length else {}


class IntentSorter:
    def __init__(self, min_score=0.0, min_margin=0.0):
        self.min_score = min_score
        self.min_margin = min_margin

    def fit(self, rows):
        if not rows:
            raise ValueError("no training rows")
        counts = [(features(text), label) for text, label in rows]
        seen_in = Counter(f for c, _ in counts for f in c)
        self.idf = {f: math.log((1 + len(rows)) / (1 + n)) + 1
                    for f, n in seen_in.items()}
        sums = defaultdict(Counter)
        for count, label in counts:
            sums[label].update(self._vector(count))
        self.centroids = {label: unit(total) for label, total in sums.items()}
        return self

    def _vector(self, count):
        # Unknown features count towards the length, so a message full of
        # unfamiliar words gets a low score instead of a falsely high one.
        unknown = max(self.idf.values())
        return unit({f: n * self.idf.get(f, unknown) for f, n in count.items()})

    def rank(self, text):
        vector = self._vector(features(text))
        scores = [(sum(v * c.get(f, 0.0) for f, v in vector.items()), label)
                  for label, c in self.centroids.items()]
        return sorted(scores, key=lambda s: (-s[0], s[1]))

    def predict(self, text):
        """Return (best label, score, is_confident)."""
        ranked = self.rank(text)
        score, label = ranked[0]
        margin = score - (ranked[1][0] if len(ranked) > 1 else 0.0)
        sure = score > 0 and score >= self.min_score and margin >= self.min_margin
        return label, score, sure


def read_rows(path, columns):
    with open(path, encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = set(columns) - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{path}: missing column(s): {', '.join(sorted(missing))}")
        return [tuple((row[c] or "").strip() for c in columns) for row in reader]


def leave_one_out(rows):
    """Score each training row with a model that never saw that row."""
    results = []
    for i, (text, label) in enumerate(rows):
        ranked = IntentSorter().fit(rows[:i] + rows[i + 1:]).rank(text)
        results.append((ranked[0][0], ranked[0][0] - ranked[1][0],
                        ranked[0][1] == label))
    return results


def choose_thresholds(rows, target=0.9):
    """Pick the thresholds that keep most messages at >= target accuracy.

    Uses training rows only. The test file must never influence this choice.
    """
    results = leave_one_out(rows)
    best = None
    for s in range(0, 13):
        for m in range(0, 11):
            score, margin = s * 0.025, m * 0.02
            kept = [ok for a, b, ok in results if a >= score and b >= margin]
            if kept and sum(kept) / len(kept) >= target:
                option = (len(kept), sum(kept), -score, -margin)
                best = max(best, option) if best else option
    if best is None:
        raise ValueError("no threshold reaches the target; add training data")
    return -best[2], -best[3]


def train(path):
    rows = read_rows(path, ("text", "label"))
    if len({label for _, label in rows}) < 2:
        raise ValueError("training file needs at least two labels")
    score, margin = choose_thresholds(rows)
    return IntentSorter(score, margin).fit(rows)


def safe_cell(text):
    """Mask phone numbers and stop spreadsheets running text as a formula."""
    text = PHONE.sub("[phone]", text)
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text


def triage(model, message, replies):
    if not normalise(message):
        return "unknown", 0.0, "human", ""
    label, score, sure = model.predict(message)
    if not sure:
        return label, score, "human", ""
    if label in ALWAYS_HUMAN or label not in replies:
        return label, score, "human", ""
    return label, score, "draft", replies[label]


def cmd_sort(args):
    model = train(args.train)
    replies = json.loads(Path(args.replies).read_text(encoding="utf-8"))
    inbox = read_rows(args.inbox, ("id", "message"))
    with open(args.out, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["id", "message", "guess", "score", "route", "draft_reply"])
        totals = Counter()
        for key, message in inbox:
            label, score, route, draft = triage(model, message, replies)
            totals[route] += 1
            writer.writerow([safe_cell(key), safe_cell(message), label,
                             f"{score:.2f}", route, draft])
            print(f"{safe_cell(key):>4}  {route:<6} {label:<13} {score:.2f}  "
                  f"{safe_cell(message)}")
    print(f"\n{totals['draft']} drafts, {totals['human']} for a human. Saved: {args.out}")


def cmd_evaluate(args):
    model = train(args.train)
    rows = read_rows(args.test, ("text", "label"))
    if not rows:
        raise ValueError("test file has no rows")
    seen = {normalise(t) for t, _ in read_rows(args.train, ("text", "label"))}
    if any(normalise(t) in seen for t, _ in rows):
        raise ValueError("test and training files share a message; the score would be unfair")
    results = [(text, label, *model.predict(text)) for text, label in rows]
    right = sum(r[1] == r[2] for r in results)
    sure = [r for r in results if r[4]]
    sure_right = sum(r[1] == r[2] for r in sure)
    print(f"Thresholds (from training data): score >= {model.min_score:.3f}, "
          f"margin >= {model.min_margin:.2f}")
    print(f"All messages:       {right}/{len(rows)} correct ({right / len(rows):.0%})")
    if sure:
        print(f"Confident messages: {sure_right}/{len(sure)} correct "
              f"({sure_right / len(sure):.0%})")
    print(f"Sent to a human as unclear: {len(rows) - len(sure)}/{len(rows)}")
    print("\nMistakes:")
    for text, label, guess, score, ok in results:
        if label != guess:
            print(f"  {text!r}: real={label} guess={guess} "
                  f"({'CONFIDENT' if ok else 'flagged unclear'}, {score:.2f})")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(required=True)
    p = sub.add_parser("sort", help="sort an inbox CSV (columns: id,message)")
    p.add_argument("inbox")
    p.add_argument("--out", default="sorted.csv")
    p.add_argument("--replies", default=DATA / "replies.json")
    p.set_defaults(run=cmd_sort)
    e = sub.add_parser("evaluate", help="measure accuracy on labelled messages")
    e.add_argument("--test", default=DATA / "sample_test.csv")
    e.set_defaults(run=cmd_evaluate)
    for command in (p, e):
        command.add_argument("--train", default=DATA / "sample_training.csv")
    args = parser.parse_args(argv)
    try:
        args.run(args)
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
