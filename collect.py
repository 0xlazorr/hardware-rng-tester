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

    - p_one: DC bias (e.g. 0.58 when warm or supply voltage drifts)
    - correlation: probability [0..1) of repeating the previous bit due to sampling too fast
    - mains_hum_amplitude: 50 Hz periodic bias pickup on a floating pin
    """
    rng = random.Random(seed)
    out = bytearray(num_bytes)
    prev_bit = 0
    sample_idx = 0

    for b_idx in range(num_bytes):
        val = 0
        for _ in range(8):
            if correlation > 0.0 and rng.random() < correlation:
                bit = prev_bit
            else:
                hum = mains_hum_amplitude * math.sin(2.0 * math.pi * sample_idx / 16.0)
                prob = min(0.999, max(0.001, p_one + hum))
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
