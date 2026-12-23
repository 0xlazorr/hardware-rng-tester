# hardware-rng-tester

Physical noise statistical test suite and von Neumann + SHA-256 entropy conditioner.

## Architecture

Evaluates raw noise streams using 4-sigma monobit, 256-bin Wilson-Hilferty byte chi-square, NIST runs, lag 1..16 autocorrelation, and ent byte-entropy metrics, and conditions biased or correlated ADC LSB samples through von Neumann debiasing and 2:1 SHA-256 block hashing.

## Usage & Verification

```bash
pytest -q tests/test_rng.py
```
