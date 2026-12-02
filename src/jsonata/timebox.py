#
# Copyright Robert Yokota
# 
# Licensed under the Apache License, Version 2.0 (the "License")
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#    http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
# Derived from the following code:
#
#   Project name: jsonata-java
#   Copyright Dashjoin GmbH. https://dashjoin.com
#   Licensed under the Apache License, Version 2.0 (the "License")
#

import threading
import time
from typing import Optional

from jsonata import jexception


#
# Configure max runtime / max recursion depth.
# See Frame.set_runtime_bounds - usually not used directly
#
class Timebox:
    #
    # Protect the process from a runaway expression
    # i.e. Infinite loop (tail recursion), or excessive stack growth
    #
    # @param {Object} expr - expression to protect
    # @param {Number} timeout - max time in ms, or None for no time limit
    # @param {Number} max_depth - max stack depth, or None for no depth limit
    #
    # The start time and the depth are tracked per evaluation: Jsonata.evaluate
    # calls start() when an evaluation begins and restore() when it ends, so a
    # reused expression measures each evaluation from its own start, and an
    # evaluation that raises leaves no depth behind for the next one. The state
    # is kept per thread, so concurrent evaluations of the same expression do
    # not interfere with each other.
    #

    class State:
        time: float
        depth: int

        def __init__(self):
            self.time = time.monotonic()
            self.depth = 0

    timeout: Optional[int]
    max_depth: Optional[int]

    def __init__(self, expr, timeout: Optional[int] = None, max_depth: Optional[int] = None):
        self.timeout = timeout
        self.max_depth = max_depth
        self._local = threading.local()

        # register callbacks
        def entry_callback(exp, input, env):
            if env.is_parallel_call:
                return
            state = self.state()
            state.depth += 1
            self.check_runaway(state)

        expr.set_evaluate_entry_callback(entry_callback)

        def exit_callback(exp, input, env, res):
            if env.is_parallel_call:
                return
            state = self.state()
            state.depth -= 1
            self.check_runaway(state)

        expr.set_evaluate_exit_callback(exit_callback)

        expr.bind("__timebox", self)

    #
    # Returns the state of the current evaluation on this thread
    #
    def state(self) -> 'Timebox.State':
        state = getattr(self._local, "state", None)
        if state is None:
            state = Timebox.State()
            self._local.state = state
        return state

    #
    # Starts a new evaluation on this thread: resets the start time and the depth.
    # Returns the state of any enclosing evaluation, to pass to restore().
    #
    def start(self) -> Optional['Timebox.State']:
        prev = getattr(self._local, "state", None)
        self._local.state = Timebox.State()
        return prev

    #
    # Ends an evaluation on this thread, restoring the state returned by start()
    #
    def restore(self, prev: Optional['Timebox.State']) -> None:
        self._local.state = prev

    #
    # Checks the given state, or the current evaluation's on this thread
    #
    def check_runaway(self, state: Optional['Timebox.State'] = None) -> None:
        if state is None:
            state = self.state()
        if self.max_depth is not None and state.depth > self.max_depth:
            # stack too deep
            raise jexception.JException("D1011", -1)
        if self.timeout is not None and (time.monotonic() - state.time) * 1000 > self.timeout:
            # expression has run for too long
            raise jexception.JException("D1012", -1, self.timeout)

    #
    # Wall-clock time in milliseconds, used for $now() and $millis().
    # Not used to measure the timeout.
    #
    @staticmethod
    def current_milli_time() -> int:
        return round(time.time() * 1000)
