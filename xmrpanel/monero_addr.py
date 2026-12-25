"""Minimal Monero address utilities: Keccak-256 + Base58 + checksum validation.

Only used locally to catch typos in a wallet address before any hashing is
spent on it, and (in tests) to mint a throwaway address. Nothing here touches
the network.

The checksum proves the bytes were copied intact. It does not prove the two
keys are keys, so the eight small-order encodings are refused as well: they are
what an address built out of zeroed or otherwise degenerate keys carries, and
no wallet can own one.
"""
from __future__ import annotations

_RC = (
    0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000,
    0x000000000000808B, 0x0000000080000001, 0x8000000080008081, 0x8000000000008009,
    0x000000000000008A, 0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
    0x000000008000808B, 0x800000000000008B, 0x8000000000008089, 0x8000000000008003,
    0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
    0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008,
)
_ROT = (
    (0, 36, 3, 41, 18),
    (1, 44, 10, 45, 2),
    (62, 6, 43, 15, 61),
    (28, 55, 25, 21, 56),
    (27, 20, 39, 8, 14),
)
_MASK = (1 << 64) - 1


def _rol(v: int, n: int) -> int:
    n %= 64
    if n == 0:
        return v & _MASK
    return ((v << n) | (v >> (64 - n))) & _MASK


def _keccak_f(a: list) -> None:
    for rnd in range(24):
        c = [a[x] ^ a[x + 5] ^ a[x + 10] ^ a[x + 15] ^ a[x + 20] for x in range(5)]
        d = [c[(x - 1) % 5] ^ _rol(c[(x + 1) % 5], 1) for x in range(5)]
        for x in range(5):
            for y in range(5):
                a[x + 5 * y] ^= d[x]
        b = [0] * 25
        for x in range(5):
            for y in range(5):
                b[y + 5 * ((2 * x + 3 * y) % 5)] = _rol(a[x + 5 * y], _ROT[x][y])
        for x in range(5):
            for y in range(5):
                a[x + 5 * y] = b[x + 5 * y] ^ ((~b[(x + 1) % 5 + 5 * y]) & b[(x + 2) % 5 + 5 * y] & _MASK)
        a[0] ^= _RC[rnd]


def keccak_256(data: bytes) -> bytes:
    rate = 136
    msg = bytearray(data)
    msg.append(0x01)
    while len(msg) % rate:
        msg.append(0x00)
    msg[-1] |= 0x80
    a = [0] * 25
    for off in range(0, len(msg), rate):
        block = msg[off:off + rate]
        for i in range(rate // 8):
            a[i] ^= int.from_bytes(block[i * 8:(i + 1) * 8], "little")
        _keccak_f(a)
    out = b"".join(a[i].to_bytes(8, "little") for i in range(4))
    return out[:32]


# Monero does not use plain big-integer base58: it encodes fixed 8-byte blocks
# into 11 characters (Ripple style). A plain big-int decoder rejects every real
# address, so the block variant is implemented here.
_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
_ALPHABET_INDEX = {c: i for i, c in enumerate(_ALPHABET)}
_ENCODED_BLOCK_SIZES = (0, 2, 3, 5, 6, 7, 9, 10, 11)
# indexed by encoded length: 2->1, 3->2, 5->3, 6->4, 7->5, 9->6, 10->7, 11->8
_DECODED_BLOCK_SIZES = (0, 0, 1, 2, 0, 3, 4, 5, 0, 6, 7, 8)
_FULL_BLOCK_SIZE = 8
_FULL_ENCODED_BLOCK_SIZE = 11
_B58 = _ALPHABET
_B58_INDEX = _ALPHABET_INDEX


def _uint8be_to_64(data: bytes) -> int:
    res = 0
    for byte in data:
        res = (res << 8) | byte
    return res


def _uint64_to_8be(num: int, size: int) -> bytes:
    res = bytearray(size)
    for i in range(size - 1, -1, -1):
        res[i] = num & 0xFF
        num >>= 8
    return bytes(res)


def _encode_block(block: bytes) -> str:
    num = _uint8be_to_64(block)
    size = _ENCODED_BLOCK_SIZES[len(block)]
    out = [""] * size
    for i in range(size - 1, -1, -1):
        num, rem = divmod(num, 58)
        out[i] = _ALPHABET[rem]
    return "".join(out)


def b58encode(raw: bytes) -> str:
    full = len(raw) // _FULL_BLOCK_SIZE
    last = len(raw) % _FULL_BLOCK_SIZE
    parts = []
    for i in range(full):
        parts.append(_encode_block(raw[i * _FULL_BLOCK_SIZE:(i + 1) * _FULL_BLOCK_SIZE]))
    if last:
        parts.append(_encode_block(raw[full * _FULL_BLOCK_SIZE:]))
    return "".join(parts)


def _decode_block(text: str) -> bytes:
    size = _DECODED_BLOCK_SIZES[len(text)] if len(text) < len(_DECODED_BLOCK_SIZES) else 0
    if not size:
        raise ValueError("invalid base58 block length %d" % len(text))
    num = 0
    for ch in text:
        idx = _ALPHABET_INDEX.get(ch)
        if idx is None:
            raise ValueError("bad base58 character: %r" % ch)
        num = num * 58 + idx
    if num >= (1 << (8 * size)):
        raise ValueError("base58 block out of range")
    return _uint64_to_8be(num, size)


def b58decode(text: str) -> bytes:
    if not text:
        return b""
    full = len(text) // _FULL_ENCODED_BLOCK_SIZE
    last = len(text) % _FULL_ENCODED_BLOCK_SIZE
    out = bytearray()
    for i in range(full):
        out += _decode_block(text[i * _FULL_ENCODED_BLOCK_SIZE:(i + 1) * _FULL_ENCODED_BLOCK_SIZE])
    if last:
        out += _decode_block(text[full * _FULL_ENCODED_BLOCK_SIZE:])
    return bytes(out)


NETWORK_MAINNET = 18
NETWORK_TESTNET = 53
NETWORK_STAGENET = 24

# The first byte of the payload, from Monero's cryptonote_config.h. Each network
# has three: a standard address, an integrated one (which carries a payment id)
# and a subaddress. Only the three standard bytes used to be recognised, so a
# valid mainnet subaddress (42, the addresses that start with an 8) or an
# integrated address (19) came back as network "unknown", and the panel refused
# to mine to it even though the checksum was good.
NETWORK_PREFIXES = {
    18: ("mainnet", "standard"),
    19: ("mainnet", "integrated"),
    42: ("mainnet", "subaddress"),
    53: ("testnet", "standard"),
    54: ("testnet", "integrated"),
    63: ("testnet", "subaddress"),
    24: ("stagenet", "standard"),
    25: ("stagenet", "integrated"),
    36: ("stagenet", "subaddress"),
}


# The compressed encodings of the eight points of the Ed25519 torsion subgroup
# (every point whose order divides eight). A real public key is a point of the
# prime-order subgroup, so it is never one of these, and a key equal to one of
# them cannot belong to a wallet: the all-zero key, for instance, is the point
# of order four at y = 0. They were computed by taking the prime-order multiple
# of a curve point and walking the eight multiples; each is eight times the
# identity, which is what makes this list complete and cheap to check.
SMALL_ORDER_KEYS = (
    bytes.fromhex("0000000000000000000000000000000000000000000000000000000000000000"),
    bytes.fromhex("0000000000000000000000000000000000000000000000000000000000000080"),
    bytes.fromhex("0100000000000000000000000000000000000000000000000000000000000000"),
    bytes.fromhex("26e8958fc2b227b045c3f489f2ef98f0d5dfac05d3c63339b13802886d53fc05"),
    bytes.fromhex("26e8958fc2b227b045c3f489f2ef98f0d5dfac05d3c63339b13802886d53fc85"),
    bytes.fromhex("c7176a703d4dd84fba3c0b760d10670f2a2053fa2c39ccc64ec7fd7792ac037a"),
    bytes.fromhex("c7176a703d4dd84fba3c0b760d10670f2a2053fa2c39ccc64ec7fd7792ac03fa"),
    bytes.fromhex("ecffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff7f"),
)
# The field the y coordinate lives in. A canonical compressed key has y below
# this; anything above it is a second spelling of a point, so it is refused too.
_FIELD_P = 2 ** 255 - 19


def _key_is_unusable(key: bytes) -> bool:
    if key in SMALL_ORDER_KEYS:
        return True
    return (int.from_bytes(key, "little") & ((1 << 255) - 1)) >= _FIELD_P


def encode_address(network_byte: int, spend_pub: bytes, view_pub: bytes) -> str:
    payload = bytes([network_byte]) + spend_pub + view_pub
    checksum = keccak_256(payload)[:4]
    return b58encode(payload + checksum)


def verify_address(address: str) -> dict:
    """Return {valid, kind, network, reason_en, reason_ar, length}."""
    res = {"valid": False, "kind": "unknown", "network": "unknown",
           "reason_en": "", "reason_ar": "", "length": len(address or "")}
    addr = (address or "").strip()
    if not addr:
        res["reason_en"] = "No address entered."
        res["reason_ar"] = "لم يتم إدخال عنوان."
        return res
    if any(ch not in _B58_INDEX for ch in addr):
        res["reason_en"] = "Contains characters that are not valid in a Monero address."
        res["reason_ar"] = "فيه حروف مش مسموحة في عنوان مونيرو."
        return res
    try:
        raw = b58decode(addr)
    except ValueError:
        # The decoder's own message ("invalid base58 block length 4") means
        # nothing to the person who mistyped an address, so it stays out of the
        # response and out of the panel.
        res["reason_en"] = ("This is not a readable Monero address. Check the length, "
                            "and copy the whole address again from your wallet.")
        res["reason_ar"] = ("ده مش عنوان مونيرو مقروء. راجع طوله وانسخ العنوان كامل "
                            "تاني من المحفظة.")
        return res
    if len(raw) not in (69, 77):
        res["reason_en"] = "Wrong length (%d bytes decoded; expected 69 for standard/subaddress, 77 for integrated)." % len(raw)
        res["reason_ar"] = "طول العنوان غير صحيح (%d بايت)." % len(raw)
        return res
    payload, checksum = raw[:-4], raw[-4:]
    if keccak_256(payload)[:4] != checksum:
        res["reason_en"] = "Checksum failed: this address has a typo or is not a Monero address."
        res["reason_ar"] = "فحص الـ checksum فشل: العنوان فيه غلطة أو مش عنوان مونيرو."
        return res
    net = payload[0]
    if net not in NETWORK_PREFIXES:
        res["reason_en"] = ("The checksum is valid, but this is not a Monero address: "
                            "the first byte (%d) is not one Monero uses." % net)
        res["reason_ar"] = ("الـ checksum سليم، لكن ده مش عنوان مونيرو: "
                            "البايت الأول (%d) مش من بايتات مونيرو." % net)
        return res
    res["network"], prefix_kind = NETWORK_PREFIXES[net]
    expected_bytes = 77 if prefix_kind == "integrated" else 69
    if len(raw) != expected_bytes:
        res["reason_en"] = ("Wrong length for this address type: %d bytes decoded, "
                            "%d expected for a %s address." % (len(raw), expected_bytes, prefix_kind))
        res["reason_ar"] = "طول العنوان مش مناسب لنوعه (%d بايت)." % len(raw)
        return res
    for key in (payload[1:33], payload[33:65]):
        if _key_is_unusable(key):
            res["reason_en"] = ("This address is well-formed, but one of its keys is not a key a "
                                "wallet can own, so nothing could ever be mined to it.")
            res["reason_ar"] = ("شكل العنوان سليم، لكن واحد من مفاتيحه مستحيل يكون مفتاح محفظة، "
                                "فمفيش حاجة هتتعدّن عليه.")
            return res
    res["kind"] = prefix_kind
    res["valid"] = True
    if res["network"] != "mainnet":
        res["reason_en"] = "Valid, but this is a %s address, not mainnet." % res["network"]
        res["reason_ar"] = "صالح، لكنه عنوان %s مش الشبكة الرئيسية." % res["network"]
    else:
        res["reason_en"] = "Valid mainnet address."
        res["reason_ar"] = "عنوان صالح على الشبكة الرئيسية."
    return res


if __name__ == "__main__":
    import sys
    for arg in sys.argv[1:]:
        print(arg, verify_address(arg))
