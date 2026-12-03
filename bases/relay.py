"""Receiver-side postage at unauthenticated Bases write edges."""

from collections import OrderedDict
from secrets import token_bytes
from threading import Lock

from . import bit1, git1
from .git1 import Refusal
from .transcript import announcement, print_delta

ANNOUNCE = "bases/announce"
PRINT = "bases/print"
MAX_PRINT_BYTES = 1 << 20


class Relay:
    def __init__(self, *, announce_bits, print_bits, max_pending_per_scope=1024):
        self._minima = {ANNOUNCE: announce_bits, PRINT: print_bits}
        if not all(git1.uint(bits, 255) for bits in self._minima.values()):
            raise ValueError("minimum must be a u8")
        if type(max_pending_per_scope) is not int or max_pending_per_scope <= 0:
            raise ValueError("max_pending_per_scope must be a positive integer")
        self._max_pending_per_scope = max_pending_per_scope
        self._challenges = {scope: OrderedDict() for scope in self._minima}
        self._graph = git1.Graph()
        self._lock = Lock()

    @property
    def graph(self):
        return self._graph

    def issue_challenge(self, scope):
        with self._lock:
            issued = self._challenges[scope]
            challenge = token_bytes(32)
            while challenge in issued:
                challenge = token_bytes(32)
            if len(issued) == self._max_pending_per_scope:
                issued.popitem(last=False)
            issued[challenge] = None
            return challenge

    def announce(self, root, length, stamp):
        vertex = announcement(root, length)
        return self._submit(ANNOUNCE, stamp, lambda: (vertex.vid(), git1.Graph((vertex,))))

    def record_print(self, loop, stamp):
        def prepare():
            if not isinstance(loop, bytes):
                raise Refusal("bad_loop")
            if len(loop) > MAX_PRINT_BYTES:
                raise Refusal("print_too_large")
            delta = print_delta(loop)
            return delta.edges[0].eid(), delta

        return self._submit(PRINT, stamp, prepare)

    def _submit(self, scope, stamp, prepare):
        with self._lock:
            pending = self._challenges[scope]
            spent = set()
            code = bit1.verify(stamp, self._minima[scope], pending.keys(), spent, scope=scope)
            if code:
                raise Refusal(code)
            stamped_payload = bytes.fromhex(stamp["payload"])
            payload, delta = prepare()
            if payload != stamped_payload:
                raise Refusal("stamp_mismatch")
            self._graph = git1.join(self._graph, delta)
            for challenge in spent:
                del pending[challenge]
            return payload
