from kliqo.formatting import nice_ceiling, number, percent, short


def test_number_uses_dot_as_thousands_separator():
    assert number(0) == "0"
    assert number(1234567) == "1.234.567"


def test_short_abbreviates_in_portuguese():
    assert short(999) == "999"
    assert short(1500) == "1,5 mil"
    assert short(2_300_000) == "2,3 mi"
    assert short(4_000_000_000) == "4,0 bi"


def test_nice_ceiling_rounds_up_to_readable_steps():
    assert nice_ceiling(0) == 1
    assert nice_ceiling(3) == 5
    assert nice_ceiling(21) == 25
    assert nice_ceiling(100) == 100


def test_percent_uses_decimal_comma():
    assert percent(12.5) == "12,5%"
    assert percent(40) == "40%"
