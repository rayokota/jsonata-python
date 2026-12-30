import time

import jsonata
import pytest
from jsonata import jexception


@pytest.mark.parametrize("stamp", ["foo", "", "20", "2024-13", "2023-02-29", "2024-02-29T25:00:00Z"])
def test_to_millis_invalid_timestamp(stamp):
    with pytest.raises(jexception.JException) as exc_info:
        jsonata.Jsonata("$toMillis(stamp)").evaluate({"stamp": stamp})
    assert exc_info.value.error == "D3110"
    assert exc_info.value.current == stamp


@pytest.mark.parametrize("marker, zone, minutes", [
    ("Z01:01", "-03:30", -210),
    ("Z0101", "-0030", -30),
    ("z01:01", "GMT-09:45", -585),
    ("Z01:01", "+05:30", 330),
    ("Z0101", "-0400", -240),
])
def test_to_millis_signed_offset(marker, zone, minutes):
    picture = "[Y0001]-[M01]-[D01]T[H01]:[m01]:[s01][" + marker + "]"
    expr = jsonata.Jsonata('$toMillis(stamp, "' + picture + '")')
    result = expr.evaluate({"stamp": "1970-01-01T00:00:00" + zone})
    assert result == -minutes * 60_000


@pytest.mark.parametrize("marker", ["Z01:01t", "Z0101t", "z01:01t"])
def test_utc_picture_round_trip(marker):
    picture = "[Y0001]-[M01]-[D01]T[H01]:[m01]:[s01][" + marker + "]"
    stamp = jsonata.Jsonata('$fromMillis(1531310400000, picture)').evaluate({"picture": picture})
    assert stamp == "2018-07-11T12:00:00Z"
    expr = jsonata.Jsonata('$toMillis(stamp, picture)')
    assert expr.evaluate({"stamp": stamp, "picture": picture}) == 1531310400000


@pytest.mark.parametrize("marker, zone, expected", [
    ("Z0101t", "z", 0),
    ("Z01:01t", "-03:30", 12600000),
    ("z0101t", "GMT+0530", -19800000),
    ("Z01:01", "Z", None),
    ("z01:01t", "GMTZ", None),
])
def test_to_millis_timezone_marker(marker, zone, expected):
    picture = "[Y0001]-[M01]-[D01]T[H01]:[m01]:[s01][" + marker + "]"
    expr = jsonata.Jsonata('$toMillis(stamp, picture)')
    assert expr.evaluate({"stamp": "1970-01-01T00:00:00" + zone, "picture": picture}) == expected


@pytest.mark.parametrize("stamp, expected", [
    ("03.04.2025", "2025-04-03"),
    ("03/04/2025", "2025-03-04"),
])
def test_to_millis_distinguishes_date_separators(stamp, expected):
    expr = jsonata.Jsonata(
        '$fromMillis($toMillis(stamp, "[D01].[M01].[Y0001]") ?? '
        '$toMillis(stamp, "[M01]/[D01]/[Y0001]"), "[Y0001]-[M01]-[D01]")'
    )
    assert expr.evaluate({"stamp": stamp}) == expected


def test_to_millis_literal_parentheses():
    picture = "[Y0001]([M01])[D01]"
    expr = jsonata.Jsonata('$toMillis($fromMillis(0, picture), picture)')
    assert expr.evaluate({"picture": picture}) == 0


@pytest.mark.parametrize("stamp, expected", [
    ("1970-01-01T00:00:01.001+00:00", 1001),
    ("1969-12-31T23:59:58.999+00:00", -1001),
    ("2004-07-01T05:30:00.001+05:30", 1088640000001),
])
def test_to_millis_preserves_milliseconds(stamp, expected):
    picture = "[Y0001]-[M01]-[D01]T[H01]:[m01]:[s01].[f001][Z01:01]"
    data = {"stamp": stamp, "picture": picture}
    assert jsonata.Jsonata('$toMillis(stamp)').evaluate(data) == expected
    assert jsonata.Jsonata('$toMillis(stamp, picture)').evaluate(data) == expected


@pytest.mark.parametrize("stamp, expected", [
    ("1970-01-01T00:00:00.001999", 1),
    ("1969-12-31T23:59:59.998001", -2),
    ("1969-12-31T23:59:59.9999Z", -1),
    ("1905-04-18T08:37:18.46184", -2041946561539),
])
def test_to_millis_ignores_digits_after_milliseconds(stamp, expected):
    assert jsonata.Jsonata('$toMillis(stamp)').evaluate({"stamp": stamp}) == expected


@pytest.mark.parametrize("marker, zone, expected", [
    ("Z01", "+0500", "+05"),
    ("Z01", "-0330", "-03:30"),
    ("Z01", "-0030", "-00:30"),
    ("Z0", "-0030", "-0:30"),
    ("Z0", "-0500", "-5"),
    ("z01", "-0330", "GMT-03:30"),
    ("Z001", "+0530", "+530"),
    ("Z001", "-0330", "-330"),
    ("Z0001", "-0030", "-0030"),
    ("Z01:01", "-0030", "-00:30"),
    ("Z01:01o", "+0530", "+05:30"),
    ("Z01t", "0000", "Z"),
])
def test_timezone_pictures_round_trip(marker, zone, expected):
    data = {"marker": "[" + marker + "]", "zone": zone,
            "picture": "[Y0001]-[M01]-[D01]T[H01]:[m01]:[s01][" + marker + "]"}
    assert jsonata.Jsonata('$fromMillis(0, marker, zone)').evaluate(data) == expected
    expr = jsonata.Jsonata('$toMillis($fromMillis(1531310400000, picture, zone), picture)')
    assert expr.evaluate(data) == 1531310400000


@pytest.mark.parametrize("stamp, expected", [
    ("2020-02", 1580515200000),
    ("2020-12", 1606780800000),
    ("1893-02", -2427148800000),
    ("2020-02T10:00:00Z", 1580551200000),
    ("2020-02T10:00:00+05:30", 1580531400000),
    ("2020T10:00:00.250Z", 1577872800250),
])
def test_to_millis_without_month_or_day(stamp, expected):
    assert jsonata.Jsonata('$toMillis(stamp)').evaluate({"stamp": stamp}) == expected


@pytest.mark.parametrize("stamp", ["2020-2", "2020-", "2020-02-", "2020-02T", "2020-13", "2020-00", "2020-02x"])
def test_to_millis_rejects_malformed_partial_date(stamp):
    with pytest.raises(Exception):
        jsonata.Jsonata('$toMillis(stamp)').evaluate({"stamp": stamp})


@pytest.mark.parametrize("marker", ["Z", "Z01:01t", "Z01", "Z0"])
def test_to_millis_rejects_trailing_line_break(marker):
    expr = jsonata.Jsonata('$toMillis(stamp, picture)')
    picture = "[Y0001]-[M01]-[D01]T[H01]:[m01]:[s01][" + marker + "]"
    assert expr.evaluate({"stamp": "2020-09-09T08:00:00+05:30", "picture": picture}) == 1599618600000
    assert expr.evaluate({"stamp": "2020-09-09T08:00:00+05:30\n", "picture": picture}) is None


@pytest.mark.parametrize("millis, picture, expected", [
    (29, "[f1]", "029"),
    (29, "[f]", "029"),
    (29, "[f01]", "02"),
    (29, "[f001]", "029"),
    (500, "[f1]", "5"),
    (0, "[f1]", "0"),
    (500, "[f01]", "50"),
    (999, "[f01]", "99"),
    (50, "[f1,1-1]", "0"),
    (33, "[f1,4]", "0330"),
    (5, "[f1,1-3]", "005"),
    (500, "[f01,*-3]", "50"),
    (33, "[f0#]", "03"),
    (500, "[f0#]", "5"),
    (33, "[f000001]", "033000"),
    (-1, "[s].[f01]", "59.99"),
    (33, "[f0'00]", "0'33"),
    (33, "[f0'0]", "0'3"),
    (500, "[f0'#:#]", "5"),
    (33, "[f\u0660\u0661]", "\u0660\u0663"),
])
def test_from_millis_fractional_seconds(millis, picture, expected):
    data = {"millis": millis, "picture": picture}
    assert jsonata.Jsonata('$fromMillis(millis, picture)').evaluate(data) == expected


@pytest.mark.parametrize("marker", ["f1", "f01", "f001"])
@pytest.mark.parametrize("digits, millis", [("5", 500), ("05", 50), ("029", 29), ("123456", 123)])
def test_to_millis_fractional_seconds(digits, millis, marker):
    data = {"stamp": "2020-09-09 00:00:00." + digits,
            "picture": "[Y0001]-[M01]-[D01] [H01]:[m01]:[s01].[" + marker + "]"}
    assert jsonata.Jsonata('$toMillis(stamp, picture)').evaluate(data) == 1599609600000 + millis


def test_to_millis_day_of_year_with_time():
    expr = jsonata.Jsonata("$toMillis('2024-060T12:34:56', '[Y0001]-[d001]T[H01]:[m01]:[s01]')")
    assert expr.evaluate(None) == 1709210096000
    with pytest.raises(Exception):
        jsonata.Jsonata("$toMillis('2024-060T34:56', '[Y0001]-[d001]T[m01]:[s01]')").evaluate(None)


@pytest.mark.parametrize("stamp, picture, expected", [
    ("27 APRIL 2008", "[D1] [MN] [Y0001]", 1209254400000),
    ("27 april 2008", "[D1] [Mn] [Y0001]", 1209254400000),
    ("2 FEB 2012", "[D1] [MN,3-3] [Y0001]", 1328140800000),
    ("MONDAY 2 APRIL 2018", "[FN] [D1] [MN] [Y0001]", 1522627200000),
    ("2 April 2018 2 Pm", "[D1] [MNn] [Y0001] [h] [P]", 1522677600000),
])
def test_to_millis_names_in_any_case(stamp, picture, expected):
    data = {"stamp": stamp, "picture": picture}
    assert jsonata.Jsonata('$toMillis(stamp, picture)').evaluate(data) == expected


@pytest.mark.parametrize("stamp, picture, expected", [
    ("20180821234567", "[Y0001][d001][H01][m01][s01][f01]", 1521808496700),
    ("2018082103336", "[Y0001][d001][H01][m01][s01]", 1521801216000),
    ("20180323+0530103336", "[Y0001][M01][D01][Z0001][H01][m01][s01]", 1521781416000),
    ("20180323-05:301033", "[Y0001][M01][D01][Z][H01][m01]", 1521820980000),
    ("20180323-051033", "[Y0001][M01][D01][Z01][H01][m01]", 1521819180000),
    ("20180323103361736", "[Y0001][M01][D01][H01][m01][f001][s01]", 1521801216617),
    ("2018 003 023", "[Y0001] [M001] [D001]", 1521763200000),
    ("23 May 2018", "[D] [MNn,3-4] [Y]", 1527033600000),
    ("23 September 2018", "[D] [MNn,*-9] [Y]", 1537660800000),
    ("Friday 23 March 2018", "[FNn,3-9] [D] [MNn] [Y]", 1521763200000),
    # a single digit does not fix the width
    ("20180323", "[Y][M][D]", 1521763200000),
])
def test_to_millis_adjacent_numbers_and_widths(stamp, picture, expected):
    data = {"stamp": stamp, "picture": picture}
    assert jsonata.Jsonata('$toMillis(stamp, picture)').evaluate(data) == expected


def test_to_millis_12_hour_time_only():
    # no date and no am/pm: today, in the morning
    assert jsonata.Jsonata("$toMillis('7', '[h]')").evaluate(None) % 86400000 == 7 * 3600000


@pytest.mark.parametrize("millis, picture, expected", [
    (1521801216617, "[D] [MNn,*-3] [Y]", "23 Mar 2018"),
    (1521801216617, "[MNn,3] [FNn,3]", "March Friday"),
    (1521801216617, "[FN,*-3]", "FRI"),
    (1521801216617, "[[Y]]", "[Y]"),
    (1521801216617, "[[[H01]:[m01]]] end]]", "[10:33] end]"),
    (951782400000, "[X1,2-3] [d01,1-1]", "2000 60"),
    (253402300799999, "[Y0001] [s01].[f001]", "9999 59.999"),
])
def test_from_millis_widths_and_brackets(millis, picture, expected):
    data = {"millis": millis, "picture": picture}
    assert jsonata.Jsonata('$fromMillis(millis, picture)').evaluate(data) == expected


@pytest.mark.parametrize("offset, marker, expected", [
    ("+05.30", "[Z00.00]", 1521743400000),
    ("-05*30", "[Z00*00]", 1521783000000),
    ("+05(30", "[Z00(00]", 1521743400000),
    ("+05+30", "[Z00+00]", 1521743400000),
    ("-05-30", "[Z00-00]", 1521783000000),
    ("+05|30", "[Z00|00]", 1521743400000),
    ("+05H30", "[Z00h00]", 1521743400000),
    ("GMT-05.30", "[z00.00]", 1521783000000),
    ("+0530", "[Z00.00]", None),
    ("+05x30", "[Z00.00]", None),
])
def test_to_millis_offset_separators(offset, marker, expected):
    data = {"stamp": "2018-03-23 " + offset, "picture": "[Y0001]-[M01]-[D01] " + marker}
    assert jsonata.Jsonata('$toMillis(stamp, picture)').evaluate(data) == expected


def test_to_millis_unknown_name():
    # the name of the day is not needed
    expr = jsonata.Jsonata("$toMillis('fri 23 March 2018', '[FNn] [D] [MNn] [Y]')")
    assert expr.evaluate(None) == 1521763200000
    with pytest.raises(RuntimeError):
        jsonata.Jsonata("$toMillis('23 mrach 2018', '[D] [MNn] [Y]')").evaluate(None)


@pytest.mark.parametrize("value, picture, expected", [
    ("1.234", "#.##0", 1234),
    ("1,234", "#,##0", 1234),
    ("1 234", "# ##0", 1234),
    ("1:234", "#:##0", 1234),
    ("1*234", "#*##0", 1234),
    ("1,234,567", "#,##0", 1234567),
    ("1.234.567", "#.##0", 1234567),
    ("-1.234", "#.##0", -1234),
    ("12.34.5", "0.00.0", 12345),
    ("1.234th", "#.##0;o", 1234),
    ("12th", "0;o", 12),
    ("1\U0001f600234", "#\U0001f600##0", 1234),
    ("\u0661\u066c\u0662\u0663\u0664", "#\u066c##\u0660", 1234),
    ("42", "\u0660", 42),
])
def test_parse_integer_grouping_separators(value, picture, expected):
    data = {"value": value, "picture": picture}
    assert jsonata.Jsonata('$parseInteger(value, picture)').evaluate(data) == expected


@pytest.mark.parametrize("stamp, picture, expected", [
    ("fourthmarch 1971", "[Dwo][Mn] [Y]", 36892800000),
    ("SixteenthMay 2013", "[DWwo][MNn] [Y]", 1368662400000),
    ("sixtiethday 2024", "[dwo]day [Y]", 1709164800000),
])
def test_to_millis_words_directly_before_text(stamp, picture, expected):
    data = {"stamp": stamp, "picture": picture}
    assert jsonata.Jsonata('$toMillis(stamp, picture)').evaluate(data) == expected


@pytest.mark.parametrize("value, picture, expected", [
    (12, "##,##,##0", "12"),
    (123, "##,##,##0", "123"),
    (12345, "##,##,##0", "12,345"),
    (1234567, "##,##,##0", "12,34,567"),
    (-123, "##,##,##0", "-123"),
    (1994, "I", "MCMXCIV"),
    (10000000, "I", "M" * 10000),
    (10000001, "I", "10000001"),
    (-2000000000, "i", "-2000000000"),
])
def test_format_integer_separators_and_roman(value, picture, expected):
    data = {"value": value, "picture": picture}
    assert jsonata.Jsonata('$formatInteger(value, picture)').evaluate(data) == expected


@pytest.mark.parametrize("value, picture, expected", [
    (-1.5, "0", "-2"),
    (-1459.45, "#,##0", "-1,460"),
    (-0.5, "w", "-one"),
    (-2.0, "0", "-2"),
    (1.9, "0", "1"),
])
def test_format_integer_rounds_down(value, picture, expected):
    data = {"value": value, "picture": picture}
    assert jsonata.Jsonata('$formatInteger(value, picture)').evaluate(data) == expected


@pytest.mark.parametrize("expression", [
    "$fromMillis(0, '[Y,101]')",
    "$fromMillis(0, '[Y,600000000]')",
    "$fromMillis(0, '[MNn,3-99999999999]')",
    "$fromMillis(0, '[f,1-0101]')",
    "$toMillis('2018', '[Y,1-101]')",
])
def test_width_modifier_limit(expression):
    with pytest.raises(jexception.JException) as e:
        jsonata.Jsonata(expression).evaluate(None)
    assert e.value.error == "D3142"


def test_width_modifier_largest():
    assert jsonata.Jsonata("$length($fromMillis(0, '[D,0100]'))").evaluate(None) == 100


@pytest.mark.parametrize("stamp, picture", [
    ("1" * 100000 + "x", "[f1][f1]"),
    ("1" * 75 + "x", "[f1]" * 7),
    ("a" * 70 + "1", "[MNn]" * 7),
    ("one" * 40 + "x", "[Dw]" * 12),
    ("1" * 200000 + "x", "[f1]" + "1" * 100000),
    ("1x", "[Y" + "0." * 100000 + "]"),
], ids=["long", "digits", "letters", "words", "literal", "separators"])
def test_to_millis_long_text(stamp, picture):
    # these took a time proportional to the square of the length, or worse
    start = time.monotonic()
    data = {"stamp": stamp, "picture": picture}
    assert jsonata.Jsonata('$toMillis(stamp, picture)').evaluate(data) is None
    assert time.monotonic() - start < 5


def test_to_millis_literal_in_any_case():
    assert jsonata.Jsonata("$toMillis('\u00e92018', '\u00c9[Y0001]')").evaluate(None) == 1514764800000
    assert jsonata.Jsonata("$toMillis('\u017f2018', 's[Y0001]')").evaluate(None) is None


def test_format_large_integer_in_words():
    assert jsonata.Jsonata("$formatInteger(1e46, 'w')").evaluate(None) == "ten billion trillion trillion trillion"


def test_format_integer_regular_non_ascii_separators():
    expr = jsonata.Jsonata("$formatInteger(1234567890123, '#\u066c###\u066c##\u0660')")
    assert expr.evaluate(None).count("\u066c") == 4


@pytest.mark.parametrize("letters, expected", [("a", 1), ("ab", 28), ("zzzzzzz", 8353082582), ("z" * 40, None)])
def test_parse_integer_letters(letters, expected):
    result = jsonata.Jsonata("$parseInteger(letters, 'a')").evaluate({"letters": letters})
    assert result == expected if expected is not None else result == pytest.approx(4.130163631252214e+56)


@pytest.mark.parametrize("expression", ["$parseInteger(letters, 'a')", "$toMillis(letters, '[Ya]')"])
def test_too_many_letters(expression):
    start = time.monotonic()
    with pytest.raises(jexception.JException) as e:
        jsonata.Jsonata(expression).evaluate({"letters": "z" * 200000})
    assert e.value.error == "D1001"
    assert time.monotonic() - start < 5


@pytest.mark.parametrize("marker, expected", [
    ("YI,2", "MMXVIII"),
    ("YI,2-*", "MMXVIII"),
    ("YI,2-2", "XVIII"),
    ("Yw,3", "two thousand and eighteen"),
    ("Y,2", "18"),
    ("Y,2-*", "18"),
    ("f,*", "1"),
    ("f1,*-*", "1"),
    ("f", "168"),
    ("f,3-3", "168"),
    ("f001,*", "168"),
])
def test_width_without_maximum(marker, expected):
    assert jsonata.Jsonata(f"$fromMillis(1521801216168, '[{marker}]')").evaluate(None) == expected


@pytest.mark.parametrize("timestamp, picture, expected", [
    ("2018-06 am", "[Y]-[M] [P]", 1527811200000),
    ("2018 AM", "[Y] [P]", 1514764800000),
    ("2018-06-02 am", "[Y]-[M]-[D] [P]", 1527897600000),
    ("2018-06-02 12:30 am", "[Y]-[M]-[D] [h]:[m] [P]", 1527899400000),
    ("2018-06-02 02:30 pm", "[Y]-[M]-[D] [h]:[m] [P]", 1527949800000),
])
def test_to_millis_am_without_hour(timestamp, picture, expected):
    assert jsonata.Jsonata(f"$toMillis('{timestamp}', '{picture}')").evaluate(None) == expected


def test_largest_letters():
    expression = jsonata.Jsonata("$parseInteger(letters, 'a')")
    assert expression.evaluate({"letters": "a" * 218}) == pytest.approx(1.164795942056533e+307)
    with pytest.raises(jexception.JException) as e:
        expression.evaluate({"letters": "z" * 218})
    assert e.value.error == "D1001"


def test_byte_order_mark_is_a_space():
    for expression, expected in [
        ("$parseInteger('\ufeff12\ufeff', '0')", 12),
        ("$parseInteger('1\ufeff234', '#\ufeff##0')", 1234),
        ("$parseInteger('one\ufeffhundred\ufeffand\ufefftwenty-one', 'w')", 121),
        ("$fromMillis(1521801216617, '[\ufeffD01\ufeff]')", "23"),
        ("$fromMillis(1521801216617, '[Y,\ufeff2]')", "18"),
        ("$toMillis('2018', '[Y\ufeff]')", 1514764800000),
    ]:
        assert jsonata.Jsonata(expression).evaluate(None) == expected, ascii(expression)


@pytest.mark.parametrize("timestamp, picture", [
    ("10000", "[Y00000]"),
    ("275761", "[Y000000]"),
    ("99999999999", "[Y00000000000]"),
    ("10000-02", "[Y00000]-[M01]"),
    ("999999999-082", "[Y000000000]-[d001]"),
    ("one trillion", "[Yw]"),
    ("0000", "[Y0001]"),
    ("00000", "[Y00000]"),
    ("0000-02", "[Y0001]-[M01]"),
    ("0000-082", "[Y0001]-[d001]"),
    ("zero", "[Yw]"),
])
def test_to_millis_year_out_of_range(timestamp, picture):
    assert jsonata.Jsonata(f"$toMillis('{timestamp}', '{picture}')").evaluate(None) is None


def test_to_millis_first_and_last_year():
    assert jsonata.Jsonata("$toMillis('0001', '[Y0001]')").evaluate(None) == -62135596800000
    assert jsonata.Jsonata("$toMillis('09999', '[Y00000]')").evaluate(None) == 253370764800000
    assert jsonata.Jsonata("$toMillis('9999-365', '[Y0001]-[d001]')").evaluate(None) == 253402214400000


def test_from_millis_out_of_range():
    for millis in [253402300800000, -62135596800001, 8640000000000001, 2 ** 64, -2 ** 64, 10 ** 400, 1e300]:
        for expression in ["$fromMillis(x)", "$fromMillis(x, '[Y]')"]:
            assert jsonata.Jsonata(expression).evaluate({"x": millis}) is None, millis
    assert jsonata.Jsonata("$fromMillis(253402300799999, '[Y]', '+0100')").evaluate(None) is None
    assert jsonata.Jsonata("$fromMillis(253402300799999)").evaluate(None) == "9999-12-31T23:59:59.999Z"
    assert jsonata.Jsonata("$fromMillis(-62135596800000)").evaluate(None) == "0001-01-01T00:00:00.000Z"


@pytest.mark.parametrize("picture", ["[Y,101]", "[YN]", "[Z00000]", "[Y"])
def test_from_millis_out_of_range_invalid_picture(picture):
    # an invalid picture is an error for any date
    for millis in [0, 1e300]:
        with pytest.raises((jexception.JException, RuntimeError)):
            jsonata.Jsonata("$fromMillis(millis, picture)").evaluate({"millis": millis, "picture": picture})
