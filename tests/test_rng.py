"""Tests for Hardware Random Number Tester."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from collect import simulate_physical_noise
from condition import condition_pipeline, sha256_condition, von_neumann_extract
from rng_tests import (
    autocorrelation_test,
    chi_square_test,
    ent_summary,
    monobit_test,
    runs_test,
)


def test_urandom_control_passes_all_statistical_tests():
    rand_data = os.urandom(32768)
    assert monobit_test(rand_data, sigma_limit=4.5)[0] is True
    assert chi_square_test(rand_data, sigma_limit=4.5)[0] is True
    assert runs_test(rand_data, sigma_limit=4.5)[0] is True
    assert autocorrelation_test(rand_data, max_lag=16, sigma_limit=4.5)[0] is True

    ent = ent_summary(rand_data)
    assert ent["entropy_bits_per_byte"] > 7.95
    assert 124.0 < ent["mean"] < 131.0

    zeros = b"\x00" * 16384
    assert monobit_test(zeros)[0] is False
    assert chi_square_test(zeros)[0] is False
    assert runs_test(zeros)[0] is False


def test_environmental_conditions_and_conditioning_pipeline():
    # 1. Warm/voltage-drifted biased source fails monobit & chi-square
    biased_raw = simulate_physical_noise(16384, p_one=0.60, seed=10)
    assert monobit_test(biased_raw)[0] is False
    assert chi_square_test(biased_raw)[0] is False

    # Von Neumann alone removes first-order bias on independent bit pairs
    vn = von_neumann_extract(biased_raw)
    assert len(vn) < len(biased_raw)
    assert monobit_test(vn, sigma_limit=4.5)[0] is True

    # 2. Fast-sampled correlated source + mains hum fails runs and lag autocorrelation
    fast_hum_raw = simulate_physical_noise(
        32768, p_one=0.52, correlation=0.35, mains_hum_amplitude=0.15, seed=20
    )
    ac_ok, worst_lag, worst_z = autocorrelation_test(fast_hum_raw, max_lag=16)
    assert ac_ok is False and 1 <= worst_lag <= 16 and worst_z > 4.0
    assert runs_test(fast_hum_raw)[0] is False

    # 3. Full conditioning pipeline (von Neumann + SHA-256 64B->32B) passes all 4 tests with fewer bits
    conditioned = condition_pipeline(fast_hum_raw)
    assert 0 < len(conditioned) < len(fast_hum_raw)
    assert monobit_test(conditioned, sigma_limit=4.5)[0] is True
    assert chi_square_test(conditioned, sigma_limit=4.5)[0] is True
    assert runs_test(conditioned, sigma_limit=4.5)[0] is True
    assert autocorrelation_test(conditioned, max_lag=16, sigma_limit=4.5)[0] is True
    assert len(sha256_condition(b"A" * 128)) == 64
