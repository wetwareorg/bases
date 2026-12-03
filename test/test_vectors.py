import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from bases import bit1, git1

CATALOG = Path(__file__).resolve().parents[1] / ".fixtures" / "catalog"
sys.path.insert(0, str(CATALOG / "vectors/ref"))
try:
    import gen
finally:
    sys.path.pop(0)


class CatalogVectors(unittest.TestCase):
    def assert_vector_bytes(self, system, regenerated):
        expected = (CATALOG / "vectors" / system / "vectors.json").read_bytes()
        actual = json.dumps(regenerated, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
        self.assertEqual(actual.encode("utf-8"), expected)

    def test_git1_bytes(self):
        def validate(graph, digest=git1.b3):
            git1.join(git1.Graph(), graph, digest)

        with patch.multiple(gen, GitEdge=git1.Edge, Graph=git1.Graph, Ref=git1.Ref,
                            Vertex=git1.Vertex, git_b3=git1.b3, join=git1.join,
                            join_validated=git1.join, root=git1.root, step=git1.step,
                            trie=git1.trie, validate=validate):
            self.assert_vector_bytes("git-1", gen.git_vectors())

    def test_bit1_bytes(self):
        with patch.multiple(gen, leading_zero_bits=bit1.leading_zero_bits, mint=bit1.mint,
                            verify=bit1.verify, work=bit1.work):
            self.assert_vector_bytes("bit-1", gen.bit_vectors())

    def test_invalid_duplicate_cannot_be_hidden_by_canonical_eid(self):
        sources = sorted((git1.Vertex(id, 0, bytes(32)) for id in ("a", "b")), key=lambda v: v.vid())
        target = git1.Vertex("c", 1, bytes(32))
        refs = tuple(git1.Ref(vertex.vid(), 0) for vertex in sources)
        dst = (git1.Ref(target.vid(), 1),)
        invalid = git1.Edge("link", refs[::-1], dst, bytes(32))
        valid = git1.Edge("link", refs, dst, bytes(32))
        self.assertEqual(invalid.eid(), valid.eid())
        with self.assertRaisesRegex(git1.Refusal, "^unsorted_or_dup$"):
            git1.join(git1.Graph((*sources, target), (invalid,)), git1.Graph(edges=(valid,)))
