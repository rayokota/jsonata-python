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
