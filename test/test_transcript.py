import subprocess
import sys
import unittest
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from bases import bit1, git1
from bases.relay import ANNOUNCE, MAX_PRINT_BYTES, PRINT, Relay
from bases.transcript import announcement, print_delta, read_fasta, read_loop, sequence_root

WEB = Path(__file__).resolve().parents[1] / ".fixtures" / "web"
SAMPLE = WEB / "samples/astronaut-64"
WEB_ROOT = "3add10e021a62cdaabe4ea71fc077d45543ff5f6d91e8ab2a664cc9a79dd0d89"
SAMPLE_HEAD = "2606931c86fbb0f54ba31e2b2f130130fd588b8f75bf6daa8f20ed8442189bcd"
SAMPLE_ROOT = "f0bf1df99ce04f92436ecac58ac9378f8e56e9428f6f1aae453ec479c11103c1"


def loop_of(seq, frame="#", *, web=WEB_ROOT):
    blocks = [f"%loop1 nt={len(seq)} sequence={sequence_root(seq).hex()}"
              + (f" web={web}" if web else "") + "\n",
              f"%frame 0 think view=web size=1\n{frame}\n"]
    head = sha256(b"loop1").digest()
    for block in blocks:
        head = sha256(head + block.encode("ascii")).digest()
    return ("".join(blocks) + f"%head {head.hex()}\n").encode("ascii")


def stamp(relay, scope, payload, bits):
    return bit1.mint(scope, payload, relay.issue_challenge(scope), bits)


class ReadBack(unittest.TestCase):
    def test_the_web_sample_head_and_sequence_replay(self):
        fasta, loop_file = SAMPLE.with_suffix(".fa"), SAMPLE.with_suffix(".loop.txt")
        data = loop_file.read_bytes()
        loop = read_loop(data)
        sequence = read_fasta(fasta.read_text(encoding="ascii"))
        self.assertEqual((loop.head, loop.web, loop.nt), (SAMPLE_HEAD, WEB_ROOT, 50105))
        root = sequence_root(sequence)
        self.assertEqual(root.hex(), SAMPLE_ROOT)
        self.assertEqual(loop.sequence, SAMPLE_ROOT)

        replay = subprocess.run(
            [sys.executable, str(WEB / "ref/loop.py"), "verify", str(fasta), str(loop_file)],
            check=True, capture_output=True, text=True,
        )
        self.assertEqual(replay.stdout.splitlines()[-1], SAMPLE_HEAD)

        relay = Relay(announce_bits=8, print_bits=8)
        sequence_id = announcement(root, len(sequence)).vid()
        relay.announce(root, len(sequence), stamp(relay, ANNOUNCE, sequence_id, 8))
        delta = print_delta(data)
        payload = delta.edges[0].eid()
        previous = relay.graph
        self.assertEqual(relay.record_print(data, stamp(relay, PRINT, payload, 8)), payload)
        self.assertEqual(relay.graph, git1.join(previous, delta))
        self.assertEqual(delta.vertices[0].payload.hex(), SAMPLE_HEAD)
        self.assertEqual(delta.edges[0].src[0].vid, sequence_id)

    def test_names_the_sequence_and_the_web(self):
        loop = read_loop(loop_of("ACGT"))
        self.assertEqual((loop.nt, loop.sequence, loop.web),
                         (4, sha256(b"ACGT").hexdigest(), WEB_ROOT))

    def test_refuses_an_edited_frame(self):
        with self.assertRaisesRegex(git1.Refusal, "^bad_head$"):
            read_loop(loop_of("ACGT").replace(b"#", b"@"))

    def test_refuses_a_header_without_a_web(self):
        with self.assertRaisesRegex(git1.Refusal, "^bad_loop$"):
            read_loop(loop_of("ACGT", web=None))

    def test_fasta_single_record(self):
        self.assertEqual(read_fasta(">x\nACG\nT\n"), "ACGT")
        for fasta, code in ((">x\n", "bad_length"), (">x\nacgt\n", "bad_base"),
                            (">x\nA\n>y\nC\n", "bad_base")):
            with self.subTest(fasta=fasta), self.assertRaisesRegex(git1.Refusal, f"^{code}$"):
                read_fasta(fasta)


class RelayAdmission(unittest.TestCase):
    def setUp(self):
        self.relay = Relay(announce_bits=4, print_bits=8)
        self.root = sequence_root("ACGT")
        self.vid = announcement(self.root, 4).vid()
        self.loop = loop_of("ACGT")
        self.eid = print_delta(self.loop).edges[0].eid()

    def announce(self, relay):
        return relay.announce(self.root, 4, stamp(relay, ANNOUNCE, self.vid, 4))

    def test_evicts_oldest_outstanding_challenge_per_scope(self):
        relay = Relay(announce_bits=4, print_bits=8, max_pending_per_scope=2)
        first = stamp(relay, ANNOUNCE, self.vid, 4)
        second = stamp(relay, ANNOUNCE, self.vid, 4)
        receipt = stamp(relay, PRINT, self.eid, 8)
        third = stamp(relay, ANNOUNCE, self.vid, 4)
        with self.assertRaisesRegex(git1.Refusal, "^stale_challenge$"):
            relay.announce(self.root, 4, first)
        relay.announce(self.root, 4, second)
        relay.announce(self.root, 4, third)
        relay.record_print(self.loop, receipt)

    def test_stamps_are_bound_to_scope_and_payload_and_single_use(self):
        with self.assertRaisesRegex(git1.Refusal, "^bad_stamp$"):
            self.relay.announce(self.root, 4, None)
        self.announce(self.relay)
        challenge = self.relay.issue_challenge(PRINT)
        for scope, payload, bits, code in (
            (PRINT, self.eid, 7, "weak_stamp"),
            (PRINT, self.vid, 8, "stamp_mismatch"),
            (ANNOUNCE, self.eid, 8, "stamp_mismatch"),
        ):
            with self.subTest(code=code, scope=scope), self.assertRaisesRegex(git1.Refusal, f"^{code}$"):
                self.relay.record_print(self.loop, bit1.mint(scope, payload, challenge, bits))
        self.assertEqual(self.relay.graph.edges, ())
        postage = bit1.mint(PRINT, self.eid, challenge, 8)
        self.relay.record_print(self.loop, postage)
        with self.assertRaisesRegex(git1.Refusal, "^stale_challenge$"):
            self.relay.record_print(self.loop, postage)

    def test_unverified_postage_never_reaches_the_print_parser(self):
        wrong_scope = stamp(self.relay, ANNOUNCE, self.eid, 8)
        challenge = self.relay.issue_challenge(PRINT)
        weak = bit1.mint(PRINT, self.eid, challenge, 7)
        counter = next(i for i in range(256)
                       if bit1.leading_zero_bits(bit1.work(PRINT, self.eid, challenge, i)) < 8)
        bad_work = dict(weak, counter=counter, bits=8)
        with patch("bases.relay.print_delta") as parse:
            for postage, code in ((None, "bad_stamp"), ({"scope": PRINT}, "bad_stamp"),
                                  (wrong_scope, "stale_challenge"), (weak, "weak_stamp"),
                                  (bad_work, "stamp_mismatch")):
                with self.subTest(code=code), self.assertRaisesRegex(git1.Refusal, f"^{code}$"):
                    self.relay.record_print(self.loop, postage)
            parse.assert_not_called()

    def test_oversized_print_is_not_parsed_and_does_not_spend_postage(self):
        self.announce(self.relay)
        postage = stamp(self.relay, PRINT, self.eid, 8)
        with patch("bases.relay.print_delta") as parse:
            with self.assertRaisesRegex(git1.Refusal, "^print_too_large$"):
                self.relay.record_print(b" " * (MAX_PRINT_BYTES + 1), postage)
            parse.assert_not_called()
        self.assertEqual(self.relay.record_print(self.loop, postage), self.eid)

    def test_invalid_print_does_not_consume_the_challenge(self):
        postage = stamp(self.relay, PRINT, self.eid, 8)
        with self.assertRaisesRegex(git1.Refusal, "^unknown_vertex$"):
            self.relay.record_print(self.loop, postage)
        self.assertEqual(self.relay.graph, git1.Graph())
        self.announce(self.relay)
        self.relay.record_print(self.loop, postage)

    def test_replicas_merge_distinct_receipts_without_stamps(self):
        other = Relay(announce_bits=4, print_bits=8)
        self.announce(self.relay)
        self.announce(other)
        self.relay.record_print(self.loop, stamp(self.relay, PRINT, self.eid, 8))
        second_loop = loop_of("ACGT", frame="@")
        second_delta = print_delta(second_loop)
        second_id = second_delta.edges[0].eid()
        other.record_print(second_loop, stamp(other, PRINT, second_id, 8))
        one = self.relay.graph
        self.relay.record_print(self.loop, stamp(self.relay, PRINT, self.eid, 8))
        self.assertEqual(self.relay.graph, one)
        merged = git1.join(one, other.graph)
        self.assertEqual(merged, git1.join(other.graph, one))
        self.assertEqual(merged, git1.join(one, second_delta))
        self.assertEqual({edge.eid() for edge in merged.edges}, {self.eid, second_id})
        self.assertEqual(len(merged.vertices), 3)
