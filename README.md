# hardware-rng-tester

Physical noise statistical test suite, NIST SP 800-90B continuous health checks, von Neumann + chained SHA-256 conditioner, and ADC firmware collector.

## Architecture

Evaluates raw noise streams using 4-sigma monobit, 256-bin Wilson-Hilferty byte chi-square (`>= 1280` bytes), NIST SP 800-22 runs, lag 1..16 autocorrelation, and `ent` byte-entropy metrics. Runs NIST SP 800-90B Repetition Count Test (RCT) and Adaptive Proportion Test (APT) before conditioning samples through von Neumann debiasing and counter-chained SHA-256 (`>= 64`-byte blocks). Includes a C11 ADC LSB firmware collector with stuck-ADC detection and host test harness.

## Usage & Verification

```bash
make test && make clean
pytest -q tests/test_rng.py
```
