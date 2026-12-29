import jsonata
import pytest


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
    ("1969-12-31T23:59:59.998001", -1),
])
def test_to_millis_truncates_toward_zero(stamp, expected):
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
