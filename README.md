> **DEPRECATED & ARCHIVED.** This repository is deprecated as part of the wetware stack convergence onto the 7-repo **Reactor Networking Protocol** (`P == NP`, HOTL): [`catalog`](https://github.com/wetwareorg/catalog) · [`web`](https://github.com/wetwareorg/web) · [`helix`](https://github.com/wetwareorg/helix) · [`janeway`](https://github.com/wetwareorg/janeway) · [`popper`](https://github.com/wetwareorg/popper) · [`procedure`](https://github.com/wetwareorg/procedure) · [`research`](https://github.com/wetwareorg/research).
>
> Superseded by [`wetwareorg/catalog`](https://github.com/wetwareorg/catalog) (`git/1`, `bit/1`) and [`wetwareorg/helix`](https://github.com/wetwareorg/helix) (`msg/1`). Unowned transcripts and verdicts travel over `msg/1` without separate relay/asset repos.

# bases

**Unowned sequence announcements and print transcripts.** Bases records a sequence digest and its length in bases, then links it to `loop1` read-back receipts. Receipts are commitments to observations, not proof that a print happened. See [`DISCLAIMER`](DISCLAIMER).

## Transcript

Bases uses the catalog [git/1](https://github.com/wetwareorg/catalog/blob/3606bcf1c4b527dbc6f1261fe45f3a6692b38bd7/systems/git-1.md) graph without changing its byte formats:

| Object | Canonical git/1 fields |
|---|---|
| Sequence announcement | Vertex ID field `sequence:<length>` (positive decimal base count), rank `0`, payload `sha256(ascii(seq))` |
| Print receipt | Vertex ID field `print`, rank `1`, payload the 32-byte `loop1` head |
| Print linkage | Edge labeled `print`, from announcement to receipt, with the loop head as its proof field |

The read-back header supplies the sequence root and length. The relay checks the loop hash chain before linking the receipt; the announcement must already be in the joined graph. The web root is covered by the loop head, but is not the sequence root. To verify the observations themselves, replay the original loop with the web reference's `ref/loop.py verify`, providing its sequence and any referenced reads. A relay checks commitments, not replay verdicts. Short or guessable sequences can be inferred from public digests.

Graph joins are vertex-map and edge-set union. They validate references against the union, so a print delta does not copy a prior announcement. Joining in different orders gives the same BLAKE3 Merkle root. The same receipt is idempotent; different loop heads can coexist for one sequence. `git1.step` exposes the catalog's 108-byte transition.

## Relay admission

Use `bases.relay.Relay` at an unauthenticated write boundary. The transport and persistence are left to the caller. The supplied relay maintains one in-memory graph and a single-use challenge registry; share the same receiver instance for challenge issuance and submission.

1. Ask the receiver for `issue_challenge(scope)`, where scope is `bases/announce` or `bases/print`. Each scope retains at most `max_pending_per_scope` outstanding challenges (default 1,024); at capacity, the next issuance evicts that scope's oldest challenge.
2. Make a stamp with `bases.bit1.mint(scope, payload, challenge, bits)`, using the receiver's minimum for that scope. The payload is the announcement's `vid()` or the print linkage's `eid()`, respectively. Use `transcript.announcement(root, length)` and `transcript.print_delta(loop_bytes)` to prepare these objects.
3. Call `relay.announce(root, length, stamp)` or `relay.record_print(loop_bytes, stamp)`. The receiver verifies postage before parsing a loop, rejects loops over 1 MiB as `print_too_large`, and checks that the stamp names the actual payload. A successful submission returns its payload identifier and consumes the challenge; refused submissions do not mutate the graph or spend the challenge.

[bit/1](https://github.com/wetwareorg/catalog/blob/3606bcf1c4b527dbc6f1261fe45f3a6692b38bd7/systems/bit-1.md) postage is admission work only. No stamps, challenge data, or difficulty settings enter the transcript. Replicas can join admitted graphs with `git1.join` without redoing admission work.

## Tests

With Python 3.12 and cURL:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-test.txt
sh test/fetch-fixtures.sh
python -m unittest discover -s test -v
```

The fixture script pins the catalog git/1 and bit/1 vectors and reference generator, plus the web sample and replay code. CI uses the same pins and tests.

## Licence

MIT. See [`LICENSE`](LICENSE).
