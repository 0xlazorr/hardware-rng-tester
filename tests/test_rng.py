"""Tests for Hardware Random Number Tester (statistical tests, SP 800-90B health tests, and C firmware harness)."""

import hashlib
import math
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from collect import simulate_physical_noise
from condition import (
    HealthTestError,
    adaptive_proportion_test,
    condition_pipeline,
    continuous_health_check,
    repetition_count_test,
    sha256_condition,
    von_neumann_extract,
)
from rng_tests import (
    autocorrelation_lags,
    autocorrelation_test,
    chi_square_test,
    ent_summary,
    monobit_test,
    runs_test,
)


def test_deterministic_prng_control_passes_all_statistical_tests_and_edge_cases():
    # Deterministic uniform stream via SHAKE-256 (zero statistical flake across runs)
    rand_data = hashlib.shake_256(b"hardware-rng-tester-control-v1").digest(32768)
    assert monobit_test(rand_data, sigma_limit=4.5)[0] is True
    assert chi_square_test(rand_data, sigma_limit=4.5)[0] is True
    assert runs_test(rand_data, sigma_limit=4.5)[0] is True
    assert autocorrelation_test(rand_data, max_lag=16, sigma_limit=4.5)[0] is True

    ent = ent_summary(rand_data)
    assert ent["entropy_bits_per_byte"] > 7.95
    assert 124.0 < ent["mean"] < 131.0

    # Empty / undersized / invalid edge cases
    ok_empty, z_empty = monobit_test(b"")
    assert ok_empty is False and math.isinf(z_empty)

    assert chi_square_test(rand_data[:1279])[0] is False
    assert chi_square_test(rand_data[:1280], sigma_limit=4.5)[0] is True

    with pytest.raises(ValueError, match="max_lag"):
        autocorrelation_test(rand_data, max_lag=0)
    with pytest.raises(ValueError, match="max_lag"):
        autocorrelation_lags(rand_data, max_lag=-2)

    zeros = b"\x00" * 16384
    assert monobit_test(zeros)[0] is False
    assert chi_square_test(zeros)[0] is False
    assert runs_test(zeros)[0] is False


def test_runs_test_analytical_z_score_and_proportion_pretest():
    # Alternating 0x55 = 01010101 repeated 20 times -> n=160 bits, pi=0.5, v_obs=160
    # Expected = 1 + 2*160*0.25 = 81.0; std = 2*sqrt(160)*0.25 = sqrt(160)/2
    alt = b"\x55" * 20
    passed, z = runs_test(alt, sigma_limit=4.0)
    n = 160
    expected_z = abs(160 - (1.0 + 2.0 * n * 0.25)) / (2.0 * math.sqrt(n) * 0.25)
    assert passed is False
    assert math.isclose(z, expected_z, rel_tol=1e-12)

    # Pre-test proportion check: n=400 bits (50 bytes), sigma_limit=4.0 -> bound = (4*0.5)/20 = 0.10
    # 248 ones (pi = 0.62) => |pi - 0.5| = 0.12 >= 0.10 (would have missed old 0.20 bound) -> z = inf
    biased_pretest = b"\xff" * 31 + b"\x00" * 19
    ok_pre, z_pre = runs_test(biased_pretest, sigma_limit=4.0)
    assert ok_pre is False and math.isinf(z_pre)

    # 232 ones (pi = 0.58) => |pi - 0.5| = 0.08 < 0.10 -> passes pre-test and computes finite z
    within_pretest = b"\xff" * 29 + b"\x00" * 21
    _, z_fin = runs_test(within_pretest, sigma_limit=4.0)
    assert math.isfinite(z_fin)


def test_environmental_conditions_health_checks_and_chained_sha256():
    # Input validation in collect.py
    with pytest.raises(ValueError, match="p_one"):
        simulate_physical_noise(64, p_one=1.2)
    with pytest.raises(ValueError, match="p_one"):
        simulate_physical_noise(64, p_one=-0.1)
    with pytest.raises(ValueError, match="correlation"):
        simulate_physical_noise(64, correlation=1.5)
    with pytest.raises(ValueError, match="correlation"):
        simulate_physical_noise(64, correlation=-0.01)

    # 1. Warm/voltage-drifted biased source fails monobit & chi-square
    biased_raw = simulate_physical_noise(16384, p_one=0.60, seed=10)
    assert monobit_test(biased_raw)[0] is False
    assert chi_square_test(biased_raw)[0] is False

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

    # 3. Full conditioning pipeline passes health checks and all 4 statistical tests
    conditioned = condition_pipeline(fast_hum_raw)
    assert 0 < len(conditioned) < len(fast_hum_raw)
    assert monobit_test(conditioned, sigma_limit=4.5)[0] is True
    assert chi_square_test(conditioned, sigma_limit=4.5)[0] is True
    assert runs_test(conditioned, sigma_limit=4.5)[0] is True
    assert autocorrelation_test(conditioned, max_lag=16, sigma_limit=4.5)[0] is True

    # 4. Chained counter SHA-256 produces distinct blocks for identical input blocks & requires block_size >= 64
    chained = sha256_condition(b"A" * 128, block_size=64)
    assert len(chained) == 64
    assert chained[:32] != chained[32:]
    with pytest.raises(ValueError, match=">= 64"):
        sha256_condition(b"A" * 128, block_size=32)

    # 5. NIST SP 800-90B continuous health checks (RCT & APT) reject stuck ADC streams
    with pytest.raises(HealthTestError, match="RCT"):
        repetition_count_test(b"\x00" * 32)
    with pytest.raises(HealthTestError, match="RCT"):
        condition_pipeline(b"\x00" * 1024)

    # Alternating two bytes evades RCT (run_len=1) but MUST trip APT (256/512 >= 200)
    alternating = b"\x00\x01" * 512
    repetition_count_test(alternating)  # passes RCT
    with pytest.raises(HealthTestError, match="APT"):
        adaptive_proportion_test(alternating)
    with pytest.raises(HealthTestError, match="APT"):
        continuous_health_check(alternating)
    with pytest.raises(HealthTestError, match="APT"):
        condition_pipeline(alternating)


def test_firmware_adc_rng_compiles_with_strict_gcc_and_passes_host_stub(tmp_path: Path):
    bin_path = tmp_path / "test_adc_rng_host"
    subprocess.run(
        [
            "gcc",
            "-std=c11",
            "-O2",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-Wpedantic",
            "-Wconversion",
            str(ROOT / "firmware" / "adc_rng.c"),
            str(ROOT / "firmware" / "test_adc_rng_host.c"),
            "-o",
            str(bin_path),
        ],
        check=True,
    )
    res = subprocess.run([str(bin_path)], capture_output=True, text=True, check=True, timeout=5)
    assert "OK:" in res.stdout
