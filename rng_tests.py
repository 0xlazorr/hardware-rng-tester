"""Statistical randomness tests: monobit, byte chi-square, runs, lags 1..16 autocorrelation, and ent metrics."""

import math
from collections import Counter

MIN_CHI_SQUARE_BYTES = 1280  # >= 5 expected counts per 256-bin byte bucket


def _unpack_bits(data: bytes) -> list[int]:
    return [(b >> shift) & 1 for b in data for shift in range(7, -1, -1)]


def monobit_test(data: bytes, sigma_limit: float = 4.0) -> tuple[bool, float]:
    """Check whether the fraction of ones is within +/- sigma_limit standard deviations of 0.5."""
    n_bits = len(data) * 8
    if n_bits == 0:
        return False, float("inf")
    ones = sum(b.bit_count() for b in data)
    frac = ones / n_bits
    std = 0.5 / math.sqrt(n_bits)
    z = abs(frac - 0.5) / std
    return z <= sigma_limit, z


def chi_square_bytes(data: bytes) -> float:
    """Compute 256-bucket byte-histogram chi-square statistic (255 degrees of freedom)."""
    if not data:
        return 0.0
    counts = Counter(data)
    expected = len(data) / 256.0
    return sum(((counts.get(i, 0) - expected) ** 2) / expected for i in range(256))


def chi_square_test(data: bytes, sigma_limit: float = 4.0) -> tuple[bool, float, float]:
    """Evaluate byte chi-square test using Wilson-Hilferty normal z-score for df=255 (requires >= 1280 bytes)."""
    if len(data) < MIN_CHI_SQUARE_BYTES:
        return False, 0.0, float("inf")
    chi2 = chi_square_bytes(data)
    df = 255.0
    if chi2 <= 0.0:
        return False, chi2, float("inf")
    # Wilson-Hilferty cube-root transformation to standard normal Z
    term = (chi2 / df) ** (1.0 / 3.0)
    mean = 1.0 - (2.0 / (9.0 * df))
    std = math.sqrt(2.0 / (9.0 * df))
    z = abs(term - mean) / std
    return z <= sigma_limit, chi2, z


def runs_test(data: bytes, sigma_limit: float = 4.0) -> tuple[bool, float]:
    """NIST SP 800-22 runs test checking total 0<->1 oscillation frequency."""
    bits = _unpack_bits(data)
    n = len(bits)
    if n < 100:
        return False, float("inf")

    pi = sum(bits) / n
    # Pre-test proportion bound: |pi - 0.5| >= sigma_limit * SE(pi) = (sigma_limit * 0.5) / sqrt(n)
    if abs(pi - 0.5) >= (sigma_limit * 0.5) / math.sqrt(n):
        return False, float("inf")

    v_obs = 1 + sum(1 for i in range(n - 1) if bits[i] != bits[i + 1])
    expected = 1.0 + 2.0 * n * pi * (1.0 - pi)
    std = 2.0 * math.sqrt(n) * pi * (1.0 - pi)
    if std == 0.0:
        return False, float("inf")
    z = abs(v_obs - expected) / std
    return z <= sigma_limit, z


def autocorrelation_lags(data: bytes, max_lag: int = 16) -> dict[int, float]:
    """Compute bit autocorrelation coefficient in [-1, 1] for lags 1..max_lag."""
    if isinstance(max_lag, bool) or not isinstance(max_lag, int) or max_lag < 1:
        raise ValueError("max_lag must be an integer >= 1")
    bits = _unpack_bits(data)
    n = len(bits)
    results: dict[int, float] = {}
    for lag in range(1, max_lag + 1):
        if n <= lag:
            results[lag] = 0.0
            continue
        span = n - lag
        matches = sum(1 for i in range(span) if bits[i] == bits[i + lag])
        results[lag] = (2.0 * matches / span) - 1.0
    return results


def autocorrelation_lag1(data: bytes) -> float:
    return autocorrelation_lags(data, max_lag=1)[1]


def autocorrelation_test(
    data: bytes, max_lag: int = 16, sigma_limit: float = 4.0
) -> tuple[bool, int, float]:
    """Test lags 1..max_lag; return (passed, worst_lag, worst_z_score)."""
    if isinstance(max_lag, bool) or not isinstance(max_lag, int) or max_lag < 1:
        raise ValueError("max_lag must be an integer >= 1")
    n_bits = len(data) * 8
    if n_bits <= max_lag:
        return False, 1, float("inf")
    corrs = autocorrelation_lags(data, max_lag=max_lag)
    worst_lag = 1
    worst_z = -1.0
    for lag, coeff in corrs.items():
        span = n_bits - lag
        z = abs(coeff) * math.sqrt(span)
        if z > worst_z:
            worst_z = z
            worst_lag = lag
    return worst_z <= sigma_limit, worst_lag, worst_z


def ent_summary(data: bytes) -> dict[str, float]:
    """Compute `ent`-equivalent byte entropy (0..8 bits/byte) and arithmetic mean."""
    if not data:
        return {"entropy_bits_per_byte": 0.0, "mean": 0.0, "chi_square": 0.0}
    n = len(data)
    counts = Counter(data)
    entropy = -sum((c / n) * math.log2(c / n) for c in counts.values())
    mean = sum(data) / n
    return {
        "entropy_bits_per_byte": entropy,
        "mean": mean,
        "chi_square": chi_square_bytes(data),
    }
