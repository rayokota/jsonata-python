import jsonata
import pytest


class TestArray:

    def test_negative_index(self):
        expr = jsonata.Jsonata("item[-1]")
        assert expr.evaluate({"item": []}) is None
        expr = jsonata.Jsonata("$[-1]")
        assert expr.evaluate([]) is None

    def test_fractional_index(self):
        # Rounded down, also if negative
        for index, expected in (("0.9", 1), ("-0.5", 3), ("-1.5", 2), ("[-0.5, -1.5]", [2, 3]), ("$$[1] - 2.5", 3)):
            assert jsonata.Jsonata("$[" + index + "]").evaluate([1, 2, 3]) == expected

    def test_array(self):
        assert jsonata.Jsonata("$.[{ }] ~> $reduce($append)").evaluate([True, True]) == [{}, {}]

    def test_sort_keeps_order_of_equal_items(self):
        data = [{"k": 1, "v": 1}, {"k": 2, "v": 1}, {"k": 3, "v": 0}, {"k": 4, "v": 1}, {"k": 5, "v": 0}]
        expr = "$sort($, function($l, $r) { $l.v > $r.v }).k"
        assert jsonata.Jsonata(expr).evaluate(data) == [3, 5, 1, 2, 4]
        expr = "$sort($, function($l, $r) { $l.v < $r.v }).k"
        assert jsonata.Jsonata(expr).evaluate(data) == [1, 2, 4, 3, 5]

    def test_sort_with_undefined_comparison(self):
        # A comparison with a missing value is undefined, which doesn't swap the items
        expr = "$sort($, function($l, $r) { $l.v > $r.v }).k"
        assert jsonata.Jsonata(expr).evaluate([{"k": 1}, {"k": 2}, {"k": 3}]) == [1, 2, 3]

    def test_wildcard(self):
        expr = jsonata.Jsonata("*")
        assert expr.evaluate([{"x": 1}]) == {"x": 1}

    def test_index(self):
        expr = jsonata.Jsonata("($x:=['a','b']; $x#$i.$i)")
        assert expr.evaluate(1) == [0, 1]
        assert expr.evaluate(None) == [0, 1]

    def test_wildcard_filter(self):
        value1 = {"value": {"Name": "Cell1", "Product": "Product1"}}
        value2 = {"value": {"Name": "Cell2", "Product": "Product2"}}
        data = [value1, value2]

        expression = jsonata.Jsonata("*[value.Product = 'Product1']")
        assert expression.evaluate(data) == value1

        expression2 = jsonata.Jsonata("**[value.Product = 'Product1']")
        assert expression2.evaluate(data) == value1

    def test_assert_custom_message(self):
        expr = jsonata.Jsonata("$assert(false, 'custom error')")
        with pytest.raises(jsonata.JException) as exc_info:
            expr.evaluate(None)
        assert "custom error" in str(exc_info.value)

    def test_sort_without_function(self):
        for values, expected in (([2, 1.5, 3], [1.5, 2, 3]), (["b", "a"], ["a", "b"]), ([True], [True]), ([], [])):
            assert jsonata.Jsonata("$sort(v)").evaluate({"v": values}) == expected

    def test_sort_without_function_needs_numbers_or_strings(self):
        for values in ([True, False], [1, True], [False, 0], [1, "x"], [[2], [1]], [{"a": 1}, {"a": 2}], [None, 1]):
            with pytest.raises(jsonata.JException) as e:
                jsonata.Jsonata("$sort(v)").evaluate({"v": values})
            assert e.value.error == "D3070", values

    def test_in_booleans_and_numbers(self):
        for expr in ("true in [1, 2]", "false in [0]", "1 in [true]", "0 in [false]", "true in 1", "0 in false"):
            assert jsonata.Jsonata(expr).evaluate({}) is False, expr
        for expr in ("true in [1, true]", "false in [0, false]", "1 in [true, 1]", "1 in [1.0]", "true in true", "'a' in ['b', 'a']"):
            assert jsonata.Jsonata(expr).evaluate({}) is True, expr
        assert jsonata.Jsonata("codes[$ in [1, 2]]").evaluate({"codes": [True, 1, False, 2]}) == [1, 2]

    def test_in_arrays_and_objects(self):
        # They are only equal to themselves
        for expr in ("[1] in [[1]]", "{'a': 1} in [{'a': 1}]"):
            assert jsonata.Jsonata(expr).evaluate({}) is False, expr
        assert jsonata.Jsonata("($x := {'a': 1}; $x in [2, $x])").evaluate({}) is True
        assert jsonata.Jsonata("a in [a]").evaluate({"a": {"b": 1}}) is True

    def test_distinct_booleans_and_numbers(self):
        expr = jsonata.Jsonata("$distinct(values).$type($)")
        data = {"values": [True, 1, 1.0, 0, False, True, False]}
        assert expr.evaluate(data) == ["boolean", "number", "number", "boolean"]

    def test_distinct_nested_booleans_and_numbers(self):
        expr = jsonata.Jsonata("$distinct(rows)")
        rows = [{"v": [1]}, {"v": [True]}, {"v": [True]}, {"v": [1.0]}]
        result = expr.evaluate({"rows": rows})
        assert len(result) == 2
        assert type(result[0]["v"][0]) is int
        assert result[1]["v"][0] is True

    def test_distinct_shared_subarray(self):
        class SharedList(list):
            def __iter__(self):
                raise AssertionError("A shared list should not be traversed for equality")

        shared = SharedList([0])
        rows = [{"v": shared}, {"v": shared}, {"v": [2]}]
        result = jsonata.Functions.distinct(rows)
        assert len(result) == 2
        assert result[0] is rows[0]
        assert result[1] is rows[2]
