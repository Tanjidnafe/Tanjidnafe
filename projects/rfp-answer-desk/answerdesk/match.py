"""Find the library entry that best fits a requirement.

TF-IDF with cosine similarity, written in plain Python so it can be read and
explained. Each library entry is compared in two ways: with its full text, and
with each example question buyers have asked about it. Approved answers add
new example questions, so the matching improves as people use it.
"""

import math
import re
from collections import Counter
from dataclasses import dataclass

# Chosen on evaluation/dev_*.json only. See evaluation/evaluate.py.
CHAR_WEIGHT = 0.35    # share of the score from 4-letter pieces (the rest is words)
QUESTION_WEIGHT = 0.6  # share from the closest example question (the rest is full text)
CHECK_FROM = 0.14     # below this: "gap"
STRONG_FROM = 0.24    # from here: "match"; in between: "check"

STOPWORDS = set("""a an and any are as at be been being both but by can could did do does each for from
get had has have how i if in into is it its may more most must need needs no not of on or our out over please
shall should so some such than that the their them then there these they this those to up us was we were
what when where which who whom whose will with within would you your contractor supplier vendor provider
system solution authority during also other all per every make made use used using""".split())


@dataclass
class Suggestion:
    entry_id: str
    score: float
    shared: list  # words both texts have in common, shown as the reason


def stem(word):
    """Cut common endings: 'encrypted' and 'encryption' both become 'encrypt'."""
    for ending in ("ations", "ation", "ments", "ment", "ings", "ing", "ions", "ion", "ies", "ed", "es", "s", "ly", "y"):
        if word.endswith(ending) and len(word) - len(ending) >= 4:
            return word[:-len(ending)]
    return word[:-1] if len(word) > 4 and word.endswith("e") else word


def words(text):
    found = re.findall(r"[^\W_]+", text.lower().replace("'", ""))
    return [word for word in found if word not in STOPWORDS and len(word) > 1]


def word_features(text):
    return Counter(stem(word) for word in words(text))


def char_features(text):
    pieces = Counter()
    for word in words(text):
        padded = f" {word} "
        pieces.update(padded[i:i + 4] for i in range(max(1, len(padded) - 3)))
    return pieces


class Vectors:
    """TF-IDF vectors for one kind of feature."""

    def __init__(self, features, entry_texts):
        self.features = features
        seen_in = Counter()
        for text in entry_texts:
            seen_in.update(set(features(text)))
        total = len(entry_texts)
        self.rarity = {item: math.log((1 + total) / (1 + n)) + 1 for item, n in seen_in.items()}
        self.unknown = math.log(1 + total) + 1

    def vector(self, text):
        raw = {item: (1 + math.log(count)) * self.rarity.get(item, self.unknown)
               for item, count in self.features(text).items()}
        length = math.sqrt(sum(value * value for value in raw.values())) or 1.0
        return {item: value / length for item, value in raw.items()}


def cosine(a, b):
    if len(a) > len(b):
        a, b = b, a
    return sum(value * b.get(item, 0.0) for item, value in a.items())


class Matcher:
    def __init__(self, entries, char_weight=CHAR_WEIGHT, question_weight=QUESTION_WEIGHT):
        """entries: dicts with id, title, body and questions (a list of texts)."""
        self.char_weight, self.question_weight = char_weight, question_weight
        full = [" ".join([e["title"], e["body"], *e["questions"]]) for e in entries]
        self.spaces = [(Vectors(word_features, full), 1 - char_weight), (Vectors(char_features, full), char_weight)]
        self.entries = []
        for entry, text in zip(entries, full):
            examples = [entry["title"], *entry["questions"]]
            self.entries.append((entry["id"], self._vectors(text), [self._vectors(q) for q in examples],
                                 set(word_features(text))))

    def _vectors(self, text):
        return [space.vector(text) for space, _ in self.spaces]

    def _similarity(self, a, b):
        return sum(weight * cosine(x, y) for (_, weight), x, y in zip(self.spaces, a, b))

    def suggest(self, requirement, limit=3):
        """Return the best entries, best first."""
        query = self._vectors(requirement)
        found = []
        for entry_id, full, examples, stems in self.entries:
            closest = max(self._similarity(query, example) for example in examples)
            score = (self.question_weight * closest + (1 - self.question_weight) * self._similarity(query, full))
            shared = [word for word in dict.fromkeys(words(requirement)) if stem(word) in stems]
            found.append(Suggestion(entry_id, round(score, 4), shared))
        return sorted(found, key=lambda s: -s.score)[:limit]


def level(score):
    """Turn a score into the label a person sees."""
    if score >= STRONG_FROM:
        return "match"
    return "check" if score >= CHECK_FROM else "gap"
