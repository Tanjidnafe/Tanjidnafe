from answerdesk.match import Matcher, level, stem

ENTRIES = [
    {"id": "backup", "title": "Backups", "body": "We copy data every night.", "questions": ["How do you restore lost files?"]},
    {"id": "price", "title": "Pricing", "body": "A yearly licence per user.", "questions": []},
]


def test_best_entry_comes_first_with_a_reason():
    best = Matcher(ENTRIES).suggest("Lost files must be restored quickly")[0]
    assert best.entry_id == "backup"
    assert "lost" in best.shared


def test_unrelated_text_is_a_gap():
    assert level(Matcher(ENTRIES).suggest("Drivers wear hats")[0].score) == "gap"


def test_new_wording_raises_the_score():
    wording = "Nightly copies of our archive"
    before = Matcher(ENTRIES).suggest(wording)[0].score
    learned = [{**ENTRIES[0], "questions": [wording]}, ENTRIES[1]]
    assert Matcher(learned).suggest(wording)[0].score > before


def test_word_forms_share_a_stem():
    assert stem("encrypted") == stem("encryption") == stem("encrypt")
