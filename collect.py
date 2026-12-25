"""Raw noise sample collector and physical ADC noise source simulator (bias, correlation, mains hum)."""

import math
import random
from pathlib import Path


def simulate_physical_noise(
    num_bytes: int,
    p_one: float = 0.5,
    correlation: float = 0.0,
    mains_hum_amplitude: float = 0.0,
    seed: int = 42,
) -> bytes:
    """Simulate raw packed ADC LSB bytes under configurable physical operating conditions.

    - p_one: DC bias in [0.0, 1.0] (e.g. 0.58 when warm or supply voltage drifts)
    - correlation: probability in [0.0, 1.0] of repeating the previous bit due to fast sampling
    - mains_hum_amplitude: finite non-negative 50 Hz periodic bias pickup on a floating pin
    """
    if isinstance(num_bytes, bool) or not isinstance(num_bytes, int) or num_bytes < 0:
        raise ValueError("num_bytes must be a non-negative integer")
    if isinstance(p_one, bool) or not isinstance(p_one, (int, float)) or not math.isfinite(p_one):
        raise ValueError("p_one must be a finite number in [0.0, 1.0]")
    if not (0.0 <= float(p_one) <= 1.0):
        raise ValueError("p_one must be within [0.0, 1.0]")
    if isinstance(correlation, bool) or not isinstance(correlation, (int, float)) or not math.isfinite(correlation):
        raise ValueError("correlation must be a finite number in [0.0, 1.0]")
    if not (0.0 <= float(correlation) <= 1.0):
        raise ValueError("correlation must be within [0.0, 1.0]")
    if (
        isinstance(mains_hum_amplitude, bool)
        or not isinstance(mains_hum_amplitude, (int, float))
        or not math.isfinite(mains_hum_amplitude)
        or float(mains_hum_amplitude) < 0.0
    ):
        raise ValueError("mains_hum_amplitude must be a finite non-negative number")

    rng = random.Random(seed)
    out = bytearray(num_bytes)
    prev_bit = 0
    sample_idx = 0

    for b_idx in range(num_bytes):
        val = 0
        for _ in range(8):
            if correlation > 0.0 and (correlation == 1.0 or rng.random() < correlation):
                bit = prev_bit
            else:
                hum = mains_hum_amplitude * math.sin(2.0 * math.pi * sample_idx / 16.0)
                prob = min(1.0, max(0.0, float(p_one) + hum))
                bit = 1 if rng.random() < prob else 0
            prev_bit = bit
            val = (val << 1) | bit
            sample_idx += 1
        out[b_idx] = val
    return bytes(out)


def save_samples(path: str | Path, data: bytes) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
