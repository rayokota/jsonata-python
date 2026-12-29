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
