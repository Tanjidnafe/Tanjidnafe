"""Compare the numbers in a requirement with the numbers in an answer.

A good text match can still be a wrong promise: the client asks for 24 hours,
the library says 48. The app does not decide who is right. It shows both
numbers and asks a person to compare them.
"""

import re

SMALL = {word: str(i) for i, word in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen".split())}
SMALL.update({"twenty": "20", "thirty": "30", "forty": "40", "sixty": "60", "ninety": "90"})
UNITS = {
    "time": r"(?:working |business |calendar )?(?:minutes?|mins?|hours?|hrs?|days?|weeks?|months?|years?)",
    "percent": r"(?:%|per ?cent)",
}
VALUE = r"(\d[\d,]*(?:\.\d+)?|" + "|".join(sorted(SMALL, key=len, reverse=True)) + ")"
FOUND = re.compile(rf"\b{VALUE}[\s-]*(?:(?P<time>{UNITS['time']})\b|(?P<percent>{UNITS['percent']}))", re.I)
CLOCK = re.compile(r"\b(?:[01]?\d|2[0-3]):[0-5]\d\b")
STANDARD = re.compile(r"\b(?:ISO(?:/IEC)?|WCAG|TLS|SOC|PCI)[\s-]?(?:DSS\s?)?\d[\w.:]*", re.I)


def quantities(text):
    """Return a list of (family, normalised value, text as written)."""
    result = []
    for match in FOUND.finditer(text):
        value = match.group(1).lower().replace(",", "")
        value = SMALL.get(value, value)
        family = "time" if match.group("time") else "percent"
        unit = re.sub(r"^(?:working|business|calendar)\s+|s$", "", (match.group("time") or "%").lower())
        unit = {"min": "minute", "hr": "hour"}.get(unit, unit)
        result.append((family, f"{float(value):g} {unit}", match.group(0)))
    result += [("clock", clock.zfill(5), clock) for clock in CLOCK.findall(text)]
    return result


def to_compare(requirement, answer):
    """Return (client numbers, our numbers) if the client asks for a time, a clock time or a
    percentage that the answer does not repeat. Return None if nothing differs."""
    asked, ours = quantities(requirement), quantities(answer)
    different = []
    for family, value, written in asked:
        same_family = [o for o in ours if o[0] == family]
        if same_family and value not in [o[1] for o in same_family]:
            different.append((family, written))
    if not different:
        return None
    families = {family for family, _ in different}
    return ([written for _, written in different],
            list(dict.fromkeys(o[2] for o in ours if o[0] in families)))


def invented_facts(draft, evidence):
    """Numbers and standards in an AI draft that the evidence does not contain."""
    def facts(text):
        numbers = {n.replace(",", "").rstrip(".") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}
        in_words = {SMALL[w] for w in re.findall(r"[a-z]+", text.lower()) if w in SMALL and w not in ("one", "zero")}
        return numbers | in_words | {re.sub(r"[\s-]|[.:]+$", "", s).upper() for s in STANDARD.findall(text)}
    return sorted(facts(draft) - facts(evidence))
