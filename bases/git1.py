"""Canonical git/1 graph commitments and monotone joins."""

import re
from dataclasses import dataclass

from blake3 import blake3

U64_MAX = (1 << 64) - 1
ID = re.compile(r"[A-Za-z0-9_.:/-]{1,128}")


class Refusal(ValueError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def b3(data):
    return blake3(data).digest()


def lp(data):
    return len(data).to_bytes(4, "big") + data


def uint(value, maximum):
    return type(value) is int and 0 <= value <= maximum


def u64(value):
    if not uint(value, U64_MAX):
        raise ValueError("expected u64")
    return value.to_bytes(8, "big")


def digest32(value):
    if not isinstance(value, bytes) or len(value) != 32:
        raise ValueError("expected 32 bytes")
    return value


def hash32(digest, data):
    return digest32(digest(data))


@dataclass(frozen=True)
class Vertex:
    id: str
    rank: int
    payload: bytes

    def __post_init__(self):
        if not isinstance(self.id, str) or not ID.fullmatch(self.id):
            raise ValueError("invalid vertex id")
        u64(self.rank)
        digest32(self.payload)

    def vid(self, digest=b3):
        return hash32(digest, b"git-v/1\0" + lp(self.id.encode()) + u64(self.rank) + self.payload)


@dataclass(frozen=True)
class Ref:
    vid: bytes
    rank: int

    def __post_init__(self):
        digest32(self.vid)
        u64(self.rank)


@dataclass(frozen=True)
class Edge:
    label: str
    src: tuple[Ref, ...]
    tgt: tuple[Ref, ...]
    proof: bytes

    def __post_init__(self):
        self.label.encode()
        object.__setattr__(self, "src", tuple(self.src))
        object.__setattr__(self, "tgt", tuple(self.tgt))
        digest32(self.proof)

    def eid(self, digest=b3):
        def refs(items):
            return len(items).to_bytes(4, "big") + b"".join(
                ref.vid + u64(ref.rank) for ref in sorted(items, key=lambda ref: ref.vid)
            )

        return hash32(digest, b"git-e/1\0" + lp(self.label.encode()) + refs(self.src)
                      + refs(self.tgt) + self.proof)


@dataclass(frozen=True)
class Graph:
    vertices: tuple[Vertex, ...] = ()
    edges: tuple[Edge, ...] = ()

    def __post_init__(self):
        object.__setattr__(self, "vertices", tuple(self.vertices))
        object.__setattr__(self, "edges", tuple(self.edges))


def join(left, right, digest=b3):
    vertices = {}
    for vertex in left.vertices + right.vertices:
        vid = vertex.vid(digest)
        if vertices.setdefault(vid, vertex) != vertex:
            raise Refusal("collision")

    edges = {}
    for edge in left.edges + right.edges:
        if not edge.src:
            raise Refusal("empty_sources")
        if not edge.tgt:
            raise Refusal("empty_targets")
        if any(a.vid >= b.vid for refs in (edge.src, edge.tgt) for a, b in zip(refs, refs[1:])):
            raise Refusal("unsorted_or_dup")
        refs = edge.src + edge.tgt
        if any(ref.vid not in vertices for ref in refs):
            raise Refusal("unknown_vertex")
        if any(vertices[ref.vid].rank != ref.rank for ref in refs):
            raise Refusal("rank_mismatch")
        if max(ref.rank for ref in edge.src) >= min(ref.rank for ref in edge.tgt):
            raise Refusal("rank_violation")
        edges[edge.eid(digest)] = edge

    return Graph(tuple(vertices[key] for key in sorted(vertices)),
                 tuple(edges[key] for key in sorted(edges)))


def trie(keys, digest=b3):
    keys = sorted({digest32(key) for key in keys})

    def tree(start, end):
        if end == start:
            return bytes(32)
        if end - start == 1:
            return hash32(digest, b"git-leaf/1\0" + keys[start])
        first = int.from_bytes(keys[start], "big")
        last = int.from_bytes(keys[end - 1], "big")
        bit = 1 << ((first ^ last).bit_length() - 1)
        lo, hi = start + 1, end - 1
        while lo < hi:
            mid = (lo + hi) // 2
            if int.from_bytes(keys[mid], "big") & bit:
                hi = mid
            else:
                lo = mid + 1
        return hash32(digest, b"git-node/1\0" + tree(start, lo) + tree(lo, end))

    return tree(0, len(keys))


def root(graph, digest=b3):
    vertices = trie((vertex.vid(digest) for vertex in graph.vertices), digest)
    edges = trie((edge.eid(digest) for edge in graph.edges), digest)
    return hash32(digest, b"git-root/1\0" + vertices + edges)


def step(previous, delta, digest=b3):
    joined = join(previous, delta, digest)
    join(Graph(), previous, digest)
    rank = max((vertex.rank for vertex in joined.vertices), default=0)
    return b"git1" + root(previous, digest) + root(delta, digest) + root(joined, digest) + u64(rank)
