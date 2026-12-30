from answerdesk.quantities import invented_facts, to_compare


def test_different_hours_are_shown():
    assert to_compare("Tell us within 24 hours.", "We tell you within 48 hours.") == (["24 hours"], ["48 hours"])


def test_number_words_equal_digits():
    assert to_compare("Reply in fifteen minutes.", "We reply in 15 minutes.") is None


def test_percent_and_time_are_not_mixed():
    assert to_compare("99.9% uptime", "Maintenance is announced 5 days ahead.") is None
    assert to_compare("99.9 per cent uptime", "We commit to 99.5 percent.") == (["99.9 per cent"], ["99.5 percent"])


def test_opening_hours_are_compared():
    assert to_compare("Open 08:00 to 21:00", "Open 8:00 to 20:00") == (["21:00"], ["8:00", "20:00"])


def test_invented_facts_are_found():
    evidence = "We reply within 30 minutes."
    assert invented_facts("We reply within 30 minutes.", evidence) == []
    assert invented_facts("We reply within 15 minutes and hold ISO 27001.", evidence) == ["15", "27001", "ISO27001"]
