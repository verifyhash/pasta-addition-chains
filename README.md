# Pasta Curves (`Pallas` & `Vesta`) — Constant-Time Addition Chains for Inversion & Square Root

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25037410.svg)](https://doi.org/10.5281/zenodo.25037410)

Author: **VerifyHash** (<https://verifyhash.com>)  
Date: 2026

Verified, constant-time addition chains for all four core field/scalar exponentiations of the **Pasta curve cycle** (**Pallas** and **Vesta**, powering Zcash Orchard, Halo 2, Mina Protocol, and Nova):

```text
p_pallas = q_vesta  = 0x40000000000000000000000000000000224698FC094CF91B992D30ED00000001
p_vesta  = q_pallas = 0x40000000000000000000000000000000224698FC0994A8DD8C46EB2100000001
```

## Summary & Strict Dominance Over Live `zcash/pasta_curves`

| Exponent | Previous / Live `zcash/pasta_curves` | **VerifyHash Chain** | **Ops Saved** | `0.80S + M` | `0.92S + M` | Peak Live Regs *(In-Place / SSA)* |
|---|---|---|---:|---:|---:|---:|
| **`Vesta Fp / Pallas Fq` Sqrt** `((T-1)/2)` | `247` (`223S + 24M`, `fq.rs`) | **`238` (`218S + 20M`)** | **`-9 ops` (`-5S, -4M`)** | **194.40** *(vs 202.40)* | **220.56** *(vs 229.16)* | **6 / 7** *(192 B)* |
| **`Pallas Fp / Vesta Fq` Sqrt** `((T-1)/2)` | `246` (`223S + 23M`, `fp.rs`) | **`239` (`218S + 21M`)** | **`-7 ops` (`-5S, -2M`)** | **195.40** *(vs 201.40)* | **221.56** *(vs 228.16)* | **9 / 10** *(288 B)* |
| **`Vesta Fp / Pallas Fq` Inv** `(q - 2)` | `327` *(plain binary¹)* | **`275` (`253S + 22M`)** | **`-52 vs bin`** | **224.40** | **254.76** | **8 / 9** *(256 B)* |
| **`Pallas Fp / Vesta Fq` Inv** `(p - 2)` | `330` *(plain binary¹)* | **`276` (`253S + 23M`)** | **`-54 vs bin`** | **225.40** | **255.76** | **7 / 8** *(224 B)* |

¹ `zcash/pasta_curves` does not invert with an addition chain: its `invert()` uses constant-time Bernstein–Yang divsteps. The inversion rows are therefore compared with plain square-and-multiply (`254S + 73M` / `254S + 76M`), not with zcash. The square-root rows are compared with the `pow_by_t_minus1_over2` chains in `zcash/pasta_curves` v0.6.4 (commit `a9460f8`).

### Against `mmcloughlin/addchain`

The standard tool for generating addition chains, [`mmcloughlin/addchain`](https://github.com/mmcloughlin/addchain) v0.4.0 (`addchain search`, default settings), finds these chains for the same exponents:

| Exponent | `addchain` v0.4.0 | **VerifyHash Chain** | **Length** | `0.80S + M` |
|---|---|---|---:|---:|
| **`Vesta Fp / Pallas Fq` Sqrt** `((T-1)/2)` | `243` (`217S + 26M`) | **`238` (`218S + 20M`)** | **`-5`** | **194.40** *(vs 199.60)* |
| **`Pallas Fp / Vesta Fq` Sqrt** `((T-1)/2)` | `244` (`218S + 26M`) | **`239` (`218S + 21M`)** | **`-5`** | **195.40** *(vs 200.40)* |
| **`Vesta Fp / Pallas Fq` Inv** `(q - 2)` | `282` (`249S + 33M`) | **`275` (`253S + 22M`)** | **`-7`** | **224.40** *(vs 232.20)* |
| **`Pallas Fp / Vesta Fq` Inv** `(p - 2)` | `283` (`249S + 34M`) | **`276` (`253S + 23M`)** | **`-7`** | **225.40** *(vs 233.20)* |

The VerifyHash chains are shorter in every case. They are also cheaper at every practical S/M ratio: Pallas sqrt has the same squarings and 5 fewer multiplications; Vesta sqrt trades 1 extra squaring for 6 fewer multiplications; the inversions trade 4 extra squarings for 11 fewer multiplications. None of these lengths is proved optimal.

### Highlights
- **Zero-tradeoff square-root speedups (`pow_by_t_minus1_over2`):** Unlike modular inversion, constant-time Tonelli–Shanks square roots cannot be replaced by Bernstein–Yang divsteps and rely directly on fixed addition chains in production libraries.
  - **`vesta_sqrt_218s_20m.acc`** cuts **both 5 squarings AND 4 multiplications** (`-9` total ops) vs. live `zcash/pasta_curves` `fq.rs` (`247 → 238`), while needing **only 6 live 256-bit registers (`192 bytes`)** — strictly faster for **every `S/M` ratio** and smaller in memory.
  - **`pallas_sqrt_218s_21m.acc`** cuts **both 5 squarings AND 2 multiplications** (`-7` total ops) vs. live `zcash/pasta_curves` `fp.rs` (`246 → 239`) — strictly faster for **every `S/M` ratio**.
- **Ultra-low-multiplication Fermat inversions (`p - 2` / `q - 2`):** Only **22 multiplications** (`275` ops, `8` regs) for Vesta and **23 multiplications** (`276` ops, **`7` regs = 224 B**) for Pallas.

## Quick Verification

```bash
python3 verify.py
```

Verifies all 4 `.acc` schedules and all 4 `*_steps.txt` index files starting strictly from `{1}`, confirms exact `(S, M)` counts and peak live registers, and checks **100/100** random 255-bit modular exponentiations per chain (`400/400` total).

## Cite

VerifyHash (2026). *Pasta curves (Pallas & Vesta): constant-time addition chains for square root and inversion.* Zenodo. <https://doi.org/10.5281/zenodo.25037410>

## License

MIT License — free for use in cryptographic libraries with attribution.
