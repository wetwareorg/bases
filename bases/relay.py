"""Receiver-side postage at unauthenticated Bases write edges."""

from secrets import token_bytes
from threading import Lock

from . import bit1, git1
from .git1 import Refusal
from .transcript import announcement, print_delta

ANNOUNCE = "bases/announce"
PRINT = "bases/print"


class Relay:
    def __init__(self, *, announce_bits, print_bits):
        self._minima = {ANNOUNCE: announce_bits, PRINT: print_bits}
        if not all(git1.uint(bits, 255) for bits in self._minima.values()):
            raise ValueError("minimum must be a u8")
        self._challenges = {scope: set() for scope in self._minima}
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
            issued.add(challenge)
            return challenge

    def announce(self, root, length, stamp):
        vertex = announcement(root, length)
        return self._submit(ANNOUNCE, vertex.vid(), git1.Graph((vertex,)), stamp)

    def record_print(self, loop, stamp):
        delta = print_delta(loop)
        return self._submit(PRINT, delta.edges[0].eid(), delta, stamp)

    def _submit(self, scope, payload, delta, stamp):
        with self._lock:
            pending = self._challenges[scope]
            spent = set()
            code = bit1.verify(stamp, self._minima[scope], pending, spent, scope=scope, payload=payload)
            if code:
                raise Refusal(code)
            self._graph = git1.join(self._graph, delta)
            pending.difference_update(spent)
            return payload
