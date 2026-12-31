import jsonata


#
# The left-hand side of ?: and ?? is both the condition and the result
#
class TestConditionOperators:

    def test_default_negative_number(self):
        assert jsonata.Jsonata("-5 ?: 99").evaluate(None) == -5

    def test_default_negative_index(self):
        assert jsonata.Jsonata("[1,2,3][-1] ?: 42").evaluate(None) == 3
        assert jsonata.Jsonata("[true][-1] ?: \"no\"").evaluate(None) is True

    def test_coalescing_negative_number(self):
        assert jsonata.Jsonata("-5 ?? 99").evaluate(None) == -5

    def test_coalescing_negative_index(self):
        assert jsonata.Jsonata("[1,2,3][-1] ?? 42").evaluate(None) == 3
        assert jsonata.Jsonata("[1,2,3][-5] ?? 42").evaluate(None) == 42


#
# `in` tells booleans from numbers, as `=` does
#
class TestInclusionOperator:

    def test_booleans_are_not_numbers(self):
        assert jsonata.Jsonata("true in [1,2]").evaluate(None) is False
        assert jsonata.Jsonata("false in [0]").evaluate(None) is False
        assert jsonata.Jsonata("1 in [true]").evaluate(None) is False
        assert jsonata.Jsonata("0 in false").evaluate(None) is False

    def test_match_after_boolean(self):
        assert jsonata.Jsonata("1 in [true,1]").evaluate(None) is True
        assert jsonata.Jsonata("true in [1,true]").evaluate(None) is True

    def test_filter_by_numeric_codes(self):
        data = [{"code": 1}, {"code": True}, {"code": 0}, {"code": False}]
        expr = "$[code in [0,1]].$string(code)"
        assert jsonata.Jsonata(expr).evaluate(data) == ["1", "0"]
