"""Canonical bit/1 Hashcash work and challenge verification."""

import re

from .git1 import U64_MAX, b3, digest32, lp, u64, uint

SCOPE = re.compile(r"[a-z0-9_.:/-]{1,64}")
HEX32 = re.compile(r"[0-9a-f]{64}")
FIELDS = {"scope", "payload", "challenge", "counter", "bits"}


def _prefix(scope, payload, challenge):
    if not isinstance(scope, str) or not SCOPE.fullmatch(scope):
        raise ValueError("invalid scope")
    return b"bit/1\0" + lp(scope.encode()) + digest32(payload) + digest32(challenge)


def work(scope, payload, challenge, counter):
    return b3(_prefix(scope, payload, challenge) + u64(counter))


def leading_zero_bits(value):
    return len(value) * 8 - int.from_bytes(value, "big").bit_length()


def mint(scope, payload, challenge, bits):
    if not uint(bits, 255):
        raise ValueError("bits must be a u8")
    prefix = _prefix(scope, payload, challenge)
    for counter in range(U64_MAX + 1):
        if leading_zero_bits(b3(prefix + u64(counter))) >= bits:
            return dict(scope=scope, payload=payload.hex(), challenge=challenge.hex(),
                        counter=counter, bits=bits)
    raise OverflowError("no u64 counter satisfies the requested work")


def _valid_shape(stamp):
    return (isinstance(stamp, dict) and stamp.keys() == FIELDS
            and isinstance(stamp["scope"], str) and SCOPE.fullmatch(stamp["scope"])
            and all(isinstance(stamp[key], str) and HEX32.fullmatch(stamp[key])
                    for key in ("payload", "challenge"))
            and uint(stamp["counter"], U64_MAX) and uint(stamp["bits"], 255))


def verify(stamp, minimum, known_challenges, used_challenges, *, scope=None, payload=None):
    if not _valid_shape(stamp):
        return "bad_stamp"
    if not uint(minimum, 255):
        raise ValueError("minimum must be a u8")
    if stamp["bits"] < minimum:
        return "weak_stamp"
    challenge = bytes.fromhex(stamp["challenge"])
    if challenge not in known_challenges or challenge in used_challenges:
        return "stale_challenge"
    stamped_payload = bytes.fromhex(stamp["payload"])
    if ((scope is not None and stamp["scope"] != scope)
            or (payload is not None and stamped_payload != payload)
            or leading_zero_bits(work(stamp["scope"], stamped_payload, challenge, stamp["counter"])) < stamp["bits"]):
        return "stamp_mismatch"
    used_challenges.add(challenge)
    return None
