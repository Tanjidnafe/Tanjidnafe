"""Measure extraction and matching on labelled RFPs.

    python evaluation/evaluate.py            held-out set (the result in the README)
    python evaluation/evaluate.py --set dev  the set used to choose rules and cut-offs
    python evaluation/evaluate.py --errors   also print every mistake
"""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from answerdesk.extract import _clean, read_sentences  # noqa: E402
from answerdesk.match import Matcher, level, word_features  # noqa: E402


def load_library():
    return json.loads((HERE.parent / "data" / "sample_library.json").read_text(encoding="utf-8"))


def load_set(name):
    for path in sorted(HERE.glob(f"{name}_*.json")):
        yield path.stem, path.with_suffix(".txt").read_text(encoding="utf-8"), json.loads(path.read_text(encoding="utf-8"))


def key(text):
    return _clean(text).lower().rstrip(".;:")


def extraction(name):
    """How many labelled requirements are found, and how many extra ones."""
    result = {"labelled": 0, "found": 0, "right": 0, "kind_right": 0, "missed": [], "extra": []}
    for _, text, gold in load_set(name):
        wanted = {key(g["text"]): g for g in gold}
        found = {key(s.text): s for s in read_sentences(text) if s.kind}
        both = wanted.keys() & found.keys()
        result["labelled"] += len(wanted)
        result["found"] += len(found)
        result["right"] += len(both)
        result["kind_right"] += sum(wanted[k]["kind"] == found[k].kind for k in both)
        result["missed"] += [wanted[k]["text"] for k in wanted.keys() - both]
        result["extra"] += [found[k].text for k in found.keys() - both]
    return result


def word_overlap(entries):
    """Simple baseline: the entry that shares the most words with the requirement."""
    bags = [(e["id"], set(word_features(e["title"] + " " + e["body"]))) for e in entries]
    return lambda text: [i for i, _ in sorted(bags, key=lambda b: -len(b[1] & set(word_features(text))))]


def matching(name, matcher, baseline):
    """Matching is scored on the labelled text, apart from extraction mistakes."""
    r = {"with_entry": 0, "top1": 0, "top3": 0, "base1": 0, "none": 0, "none_flagged": 0, "none_strong": 0,
         "strong": 0, "strong_right": 0, "covered_gap": 0, "errors": []}
    for _, _, gold in load_set(name):
        for g in gold:
            best = matcher.suggest(g["text"])
            ids, label = [s.entry_id for s in best], level(best[0].score)
            right = g["entry"] == ids[0]
            if label == "match":
                r["strong"] += 1
                r["strong_right"] += right
            if g["entry"] is None:
                r["none"] += 1
                r["none_flagged"] += label == "gap"
                r["none_strong"] += label == "match"
            else:
                r["with_entry"] += 1
                r["top1"] += right
                r["top3"] += g["entry"] in ids
                r["base1"] += baseline(g["text"])[0] == g["entry"]
                r["covered_gap"] += label == "gap"
            if (g["entry"] is None and label == "match") or (g["entry"] and not right):
                r["errors"].append(f"{label} {best[0].score:.2f} got {ids[0]}, label {g['entry']}: {g['text']}")
    return r


def share(part, whole):
    return f"{part}/{whole} ({100 * part / whole:.0f}%)" if whole else "0/0"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--set", choices=["holdout", "dev"], default="holdout")
    parser.add_argument("--errors", action="store_true")
    args = parser.parse_args()

    entries = load_library()
    plain = [{**e, "questions": []} for e in entries]
    e = extraction(args.set)
    baseline = word_overlap(entries)
    m, p = matching(args.set, Matcher(entries), baseline), matching(args.set, Matcher(plain), baseline)

    print(f"Set: {args.set} (invented RFPs)\n\nFinding requirements")
    print(f"  labelled requirements found   {share(e['right'], e['labelled'])}")
    print(f"  found items that are correct  {share(e['right'], e['found'])}")
    print(f"  mandatory/wanted/question     {share(e['kind_right'], e['right'])}")
    print("\nMatching to the library (requirements that have an entry)")
    print(f"  baseline, most shared words   {share(m['base1'], m['with_entry'])}")
    print(f"  TF-IDF, no example questions  {share(p['top1'], p['with_entry'])}")
    print(f"  this app, first suggestion    {share(m['top1'], m['with_entry'])}")
    print(f"  this app, first three         {share(m['top3'], m['with_entry'])}")
    print("\nGaps and confidence")
    print(f"  real gaps marked 'gap'        {share(m['none_flagged'], m['none'])}")
    print(f"  real gaps wrongly 'match'     {share(m['none_strong'], m['none'])}")
    print(f"  covered but marked 'gap'      {share(m['covered_gap'], m['with_entry'])}")
    print(f"  'match' labels that are right {share(m['strong_right'], m['strong'])}")
    if args.errors:
        for title, rows in (("Missed", e["missed"]), ("Extra", e["extra"]), ("Matching mistakes", m["errors"])):
            print(f"\n{title}")
            for row in rows:
                print("  -", row)


if __name__ == "__main__":
    main()
