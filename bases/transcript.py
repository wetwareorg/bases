"""Sequence commitments and loop1 print receipts as git/1 deltas."""

import re
from dataclasses import dataclass
from hashlib import sha256

from .git1 import Edge, Graph, Ref, Refusal, U64_MAX, Vertex, uint

HEX32 = re.compile(r"[0-9a-f]{64}")


def sequence_root(seq):
    return sha256(seq.encode("ascii")).digest()


def read_fasta(text):
    lines = text.splitlines()
    if not lines or not lines[0].startswith(">") or any(line.startswith(">") for line in lines[1:]):
        raise Refusal("bad_base")
    seq = "".join(line.strip() for line in lines[1:])
    if not seq:
        raise Refusal("bad_length")
    if re.search(r"[^ACGT]", seq):
        raise Refusal("bad_base")
    return seq


@dataclass(frozen=True)
class Loop:
    nt: int
    sequence: str
    web: str
    head: str


def read_loop(data):
    if not data.isascii() or not data.endswith(b"\n") or b"\r" in data:
        raise Refusal("bad_loop")
    lines = data[:-1].split(b"\n")
    if len(lines) < 2:
        raise Refusal("bad_loop")
    header, trailer = lines[0], lines[-1]
    if not header.startswith(b"%loop1 ") or not trailer.startswith(b"%head "):
        raise Refusal("bad_loop")

    head = sha256(sha256(b"loop1").digest() + header + b"\n").digest()
    block = []
    for line in lines[1:-1]:
        if line.startswith(b"%frame "):
            if block:
                head = sha256(head + b"\n".join(block) + b"\n").digest()
            block = [line]
        elif not block:
            raise Refusal("bad_loop")
        else:
            block.append(line)
    if block:
        head = sha256(head + b"\n".join(block) + b"\n").digest()
    if trailer != b"%head " + head.hex().encode("ascii"):
        raise Refusal("bad_head")

    fields = {}
    for token in header.decode("ascii").split(" ")[1:]:
        key, sep, value = token.partition("=")
        if not key or not sep or not value or key in fields:
            raise Refusal("bad_loop")
        fields[key] = value
    length, sequence, web = (fields.get(key, "") for key in ("nt", "sequence", "web"))
    if (not re.fullmatch(r"[1-9][0-9]{0,19}", length) or int(length) > U64_MAX
            or not HEX32.fullmatch(sequence) or not HEX32.fullmatch(web)):
        raise Refusal("bad_loop")
    return Loop(int(length), sequence, web, head.hex())


def announcement(root, length):
    if not uint(length, U64_MAX) or not length:
        raise Refusal("bad_length")
    return Vertex(f"sequence:{length}", 0, root)


def print_delta(data):
    loop = read_loop(data)
    sequence = announcement(bytes.fromhex(loop.sequence), loop.nt)
    head = bytes.fromhex(loop.head)
    receipt = Vertex("print", 1, head)
    edge = Edge("print", (Ref(sequence.vid(), sequence.rank),),
                (Ref(receipt.vid(), receipt.rank),), head)
    return Graph((receipt,), (edge,))
