"""NIST SP 800-90B continuous health checks, von Neumann debiasing, and chained SHA-256 conditioning."""

import hashlib
import struct


class HealthTestError(ValueError):
    """Raised when NIST SP 800-90B continuous health tests (RCT/APT) detect stuck or low-entropy input."""


def repetition_count_test(data: bytes, cutoff: int = 20) -> None:
    """NIST SP 800-90B Section 4.4.1 Repetition Count Test (RCT) over byte symbols."""
    if cutoff < 2:
        raise ValueError("RCT cutoff must be >= 2")
    if not data:
        raise HealthTestError("RCT failed: empty noise sample")
    prev = data[0]
    run_len = 1
    for byte in data[1:]:
        if byte == prev:
            run_len += 1
            if run_len >= cutoff:
                raise HealthTestError(
                    f"NIST SP 800-90B RCT failed: byte 0x{byte:02x} repeated {run_len} consecutive times"
                )
        else:
            prev = byte
            run_len = 1


def adaptive_proportion_test(data: bytes, window_size: int = 512, cutoff: int = 200) -> None:
    """NIST SP 800-90B Section 4.4.2 Adaptive Proportion Test (APT) over non-overlapping windows."""
    if window_size < 2 or not (2 <= cutoff <= window_size):
        raise ValueError("Invalid APT window_size or cutoff")
    if not data:
        raise HealthTestError("APT failed: empty noise sample")

    for start in range(0, len(data), window_size):
        window = data[start : start + window_size]
        if len(window) < window_size:
            break
        target = window[0]
        count = sum(1 for b in window if b == target)
        if count >= cutoff:
            raise HealthTestError(
                f"NIST SP 800-90B APT failed: byte 0x{target:02x} appeared {count}/{window_size} times"
            )


def continuous_health_check(
    data: bytes,
    *,
    rct_cutoff: int = 20,
    apt_window: int = 512,
    apt_cutoff: int = 200,
) -> None:
    """Run both NIST SP 800-90B RCT and APT continuous health tests on raw noise samples."""
    repetition_count_test(data, cutoff=rct_cutoff)
    adaptive_proportion_test(data, window_size=apt_window, cutoff=apt_cutoff)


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
    """Chained counter-mode SHA-256 conditioner: SHA256(counter || prev || block) with >= 2:1 compression."""
    if isinstance(block_size, bool) or not isinstance(block_size, int) or block_size < 64:
        raise ValueError("Conditioning block_size must be an integer >= 64 bytes (minimum 2:1 compression)")
    out = bytearray()
    prev = b"\x00" * 32
    counter = 0
    for i in range(0, len(data) - block_size + 1, block_size):
        block = data[i : i + block_size]
        prev = hashlib.sha256(struct.pack(">Q", counter) + prev + block).digest()
        out.extend(prev)
        counter += 1
    return bytes(out)


def condition_pipeline(
    raw_data: bytes,
    block_size: int = 64,
    *,
    health_check: bool = True,
) -> bytes:
    """Run NIST SP 800-90B continuous health checks, von Neumann debiasing, and chained SHA-256 conditioning."""
    if health_check:
        continuous_health_check(raw_data)
    debiased = von_neumann_extract(raw_data)
    return sha256_condition(debiased, block_size=block_size)
