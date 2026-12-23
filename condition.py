"""Von Neumann debiasing and SHA-256 entropy conditioning pipeline."""

import hashlib


def von_neumann_extract(data: bytes) -> bytes:
    """Debias independent bit pairs: 01 -> 0, 10 -> 1, discard 00 and 11."""
    bits: list[int] = []
    for byte in data:
        for shift in (6, 4, 2, 0):
            pair = (byte >> shift) & 0b11
            if pair == 0b01:
                bits.append(0)
            elif pair == 0b10:
                bits.append(1)

    out = bytearray()
    for i in range(0, len(bits) - 7, 8):
        val = 0
        for b in bits[i : i + 8]:
            val = (val << 1) | b
        out.append(val)
    return bytes(out)


def sha256_condition(data: bytes, block_size: int = 64) -> bytes:
    """Hash each 64-byte raw block with SHA-256 into 32 conditioned bytes (2:1 compression)."""
    if block_size < 32:
        raise ValueError("Conditioning block_size should be at least 32 bytes")
    out = bytearray()
    for i in range(0, len(data) - block_size + 1, block_size):
        out.extend(hashlib.sha256(data[i : i + block_size]).digest())
    return bytes(out)


def condition_pipeline(raw_data: bytes, block_size: int = 64) -> bytes:
    """Apply von Neumann debiasing followed by SHA-256 block conditioning."""
    debiased = von_neumann_extract(raw_data)
    return sha256_condition(debiased, block_size=block_size)
