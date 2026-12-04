import threading
import time

import jsonata
import pytest
from jsonata import jexception


class TestTimebox:

    def test_timeout_starts_at_evaluate(self):
        expr = jsonata.Jsonata("1 + 1", timeout=100)
        assert expr.evaluate({}) == 2
        time.sleep(0.2)
        assert expr.evaluate({}) == 2

    def test_timeout_starts_at_evaluate_with_frame(self):
        expr = jsonata.Jsonata("1 + 1")
        frame = expr.create_frame()
        frame.set_runtime_bounds(100, None)
        time.sleep(0.2)
        assert expr.evaluate({}, frame) == 2

    def test_timeout_ignores_wall_clock(self, monkeypatch):
        expr = jsonata.Jsonata("($jump(); $map([1..3], function($v) { $v }))", timeout=1000)
        real = time.time

        # step the wall clock forward by an hour partway through the evaluation
        def jump():
            monkeypatch.setattr(time, "time", lambda: real() + 3600)

        expr.register_lambda("jump", jump)
        assert expr.evaluate({}) == [1, 2, 3]

    def test_timeout_still_enforced(self):
        expr = jsonata.Jsonata("$wait()", timeout=100)
        expr.register_lambda("wait", lambda: time.sleep(0.2))
        with pytest.raises(jexception.JException) as e:
            expr.evaluate({})
        assert e.value.error == "D1012"

    def test_timeout_resets_after_timeout(self):
        expr = jsonata.Jsonata("slow ? $wait() : 1", timeout=100)
        expr.register_lambda("wait", lambda: time.sleep(0.2))
        with pytest.raises(jexception.JException) as e:
            expr.evaluate({"slow": True})
        assert e.value.error == "D1012"
        assert expr.evaluate({"slow": False}) == 1

    def test_depth_resets_after_error(self):
        # not a tail call, so each level of recursion adds to the depth
        expr = jsonata.Jsonata("($f := function($n) { $n = 0 ? 0 : 1 + $f($n - 1) }; $f(n))", stack=50)
        for _ in range(3):
            with pytest.raises(jexception.JException) as e:
                expr.evaluate({"n": 1000})
            assert e.value.error == "D1011"
        assert expr.evaluate({"n": 1}) == 1

    def test_concurrent_evaluations_do_not_share_depth(self):
        # each evaluation needs a depth of about 35, so together they exceed 50
        expr = jsonata.Jsonata("($f := function($n) { $n = 0 ? $wait() : 1 + $f($n - 1) }; $f(n))", stack=50)
        started = threading.Event()
        release = threading.Event()

        def wait():
            if not started.is_set():
                started.set()
                release.wait(5)
            return 0

        expr.register_lambda("wait", wait)
        result = {}

        def run():
            result["value"] = expr.evaluate({"n": 10})

        t = threading.Thread(target=run)
        t.start()
        assert started.wait(5)
        # the other thread is paused partway down its recursion; this
        # evaluation must not count that thread's depth against its own limit
        try:
            assert expr.evaluate({"n": 10}) == 10
        finally:
            release.set()
            t.join(5)
        assert result["value"] == 10

    def test_user_binding_named_like_internal_state(self):
        assert jsonata.Jsonata("$__timebox").evaluate({}, {"__timebox": 42}) == 42
        expr = jsonata.Jsonata("$__timebox", timeout=100)
        assert expr.evaluate({}, {"__timebox": 42}) == 42
        # the user's variable does not hide the bounds: each evaluation still
        # starts its own clock
        time.sleep(0.2)
        assert expr.evaluate({}, {"__timebox": 42}) == 42

    @pytest.mark.parametrize("nested_bindings", ["frame", "none", "dict"])
    def test_reentrant_evaluation_with_frame_bounds(self, nested_bindings):
        # each evaluation needs a depth of about 35, so together they exceed 50
        expr = jsonata.Jsonata("($f := function($n) { $n = 0 ? $inner() : 1 + $f($n - 1) }; $f(n))")
        frame = expr.create_frame()
        frame.set_runtime_bounds(None, 50)
        calls = []

        def inner():
            calls.append(1)
            if len(calls) > 1:
                return 0
            # re-enter the same expression from partway down the recursion
            bindings = {"frame": frame, "none": None, "dict": {"x": 1}}[nested_bindings]
            return expr.evaluate({"n": 10}, bindings)

        expr.register_lambda("inner", inner)
        assert expr.evaluate({"n": 10}, frame) == 20
