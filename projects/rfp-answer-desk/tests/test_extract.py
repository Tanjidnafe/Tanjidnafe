import pytest

from answerdesk.extract import classify, read_sentences


@pytest.mark.parametrize("sentence, kind", [
    ("The supplier must take daily backups.", "must"),
    ("The contractor shall train all staff.", "must"),
    ("Ideally users could log in with a fingerprint.", "should"),
    ("Please describe your support model.", "question"),
    ("Where is the data stored?", "question"),
    ("The library opened in 1998.", None),
    ("Proposals must be received by 5 March 2027.", None),
    ("Email your proposal to bids@example.com and it must be a PDF.", None),
])
def test_classify(sentence, kind):
    assert classify(sentence) == kind


def test_sections_numbers_and_wrapped_lines():
    text = "2. Security\n2.1 The supplier must encrypt all data\nat rest. Logs must be kept.\n- Staff must use MFA.\n"
    found = [(s.section, s.text) for s in read_sentences(text)]
    assert found == [("Security", "The supplier must encrypt all data at rest."),
                     ("Security", "Logs must be kept."), ("Security", "Staff must use MFA.")]


def test_abbreviation_does_not_end_a_sentence():
    assert len(read_sentences("The system must read files, e.g. Excel files.")) == 1


def test_left_out_sentences_are_kept():
    found = read_sentences("Background\nOur system must cope with 9,000 visitors.")
    assert found[0].kind is None and "9,000" in found[0].text
