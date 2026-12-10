# Yekaterina Benchmark - v1.4.0-frozen

Scope: **MCP-only; no LLM, no network.**

## Environment

| Field | Value |
|---|---|
| Harness / workload set | v1.0 / v1 |
| Platform | Windows-11-10.0.26300-SP0 |
| Logical / physical CPUs | 16 / 10 |
| rustc | rustc 1.98.0 (88d9e12ae 2026-08-18) |
| Workers arg | `(default)` |
| Binary | 4,895,744 B, sha256 `00c9859fc6414932...` |
| Source fingerprint | `7bede41f92514697...` (70 files) |
| Runs x reps | 3 |

## MCP surface (frozen invariant)

- Tools: **3** -> ['yk.compute', 'yk.find', 'yk.spec']
- Schema bytes: **1725**
- Schema tokens: **412** (tiktoken:o200k_base)
- Frozen surface (3 tools / 412 tokens / 1725 bytes): **PASS**
- Serialization: `json.dumps({'tools':...}, separators=(',',':'), sort_keys=True)`

## Cold start

- p50 **7.234 ms**, p95 8.836 ms, min 6.950 ms (n=15, process spawn through MCP initialize)

## Workloads

### batch

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `batch.scalar_10` | 0.082 ms | 0.114 ms | 0.081 ms | 22.0% | 122,100 | 8.19 | ok |
| `batch.scalar_100` | 0.193 ms | 0.260 ms | 0.197 ms | 5.5% | 518,135 | 1.93 | ok |
| `batch.scalar_1000` | 1.379 ms | 1.470 ms | 1.399 ms | 2.5% | 725,005 | 1.38 | ok |
| `batch.scalar_10000_chunked` | 14.066 ms | 14.704 ms | 14.056 ms | 6.4% | 710,939 | 1.41 | ok |

### bigarg

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `bigarg.ref_sum1000_x16` | 0.351 ms | 0.398 ms | 0.347 ms | 2.6% | 45,532 | 21.96 | ok |
| `bigarg.sum10000_x4` | 9.345 ms | 9.759 ms | 9.345 ms | 0.7% | 428 | 2336.30 | ok |
| `bigarg.sum1000_x16` | 3.563 ms | 3.688 ms | 3.568 ms | 2.4% | 4,490 | 222.72 | ok |

### cheap

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `cheap.scalar_16` | 0.092 ms | 0.141 ms | 0.088 ms | 32.7% | 174,102 | 5.74 | ok |
| `cheap.scalar_2` | 0.073 ms | 0.111 ms | 0.070 ms | 22.0% | 27,248 | 36.70 | ok |
| `cheap.scalar_32` | 0.109 ms | 0.155 ms | 0.105 ms | 20.9% | 292,505 | 3.42 | ok |
| `cheap.scalar_4` | 0.073 ms | 0.111 ms | 0.074 ms | 15.8% | 54,422 | 18.38 | ok |
| `cheap.scalar_8` | 0.080 ms | 0.123 ms | 0.078 ms | 16.3% | 100,313 | 9.97 | ok |

### dependent

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `dependent.chain_64` | 0.162 ms | 0.227 ms | 0.165 ms | 16.7% | 394,089 | 2.54 | ok |
| `dependent.half_64` | 0.146 ms | 0.187 ms | 0.146 ms | 10.6% | 437,158 | 2.29 | ok |

### heavy

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `heavy.fft512_x16` | 4.374 ms | 4.730 ms | 4.374 ms | 3.5% | 3,658 | 273.36 | ok |
| `heavy.fft512_x32` | 8.943 ms | 9.840 ms | 8.858 ms | 4.4% | 3,578 | 279.47 | ok |
| `heavy.fft512_x8` | 2.142 ms | 2.319 ms | 2.143 ms | 4.5% | 3,734 | 267.80 | ok |
| `heavy.integrate1000_x16` | 0.860 ms | 0.988 ms | 0.860 ms | 2.0% | 18,602 | 53.76 | ok |
| `heavy.integrate1000_x4` | 0.282 ms | 0.334 ms | 0.284 ms | 2.4% | 14,179 | 70.53 | ok |
| `heavy.integrate1000_x64` | 3.117 ms | 3.326 ms | 3.117 ms | 2.2% | 20,531 | 48.71 | ok |
| `heavy.mixed_skew_16` | 6.914 ms | 7.165 ms | 6.914 ms | 2.4% | 2,314 | 432.14 | ok |

### iopath

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `iopath.count_1000` | 0.250 ms | 0.279 ms | 0.250 ms | 4.2% | 4,006 | - | ok |
| `iopath.count_10000` | 2.066 ms | 2.431 ms | 2.121 ms | 7.4% | 484 | - | ok |
| `iopath.count_50000` | 12.057 ms | 12.620 ms | 12.057 ms | 6.8% | 83 | - | ok |
| `iopath.cumsum_1000` | 0.303 ms | 0.372 ms | 0.310 ms | 10.5% | 3,298 | - | ok |
| `iopath.cumsum_10000` | 2.752 ms | 3.153 ms | 2.646 ms | 22.0% | 363 | - | ok |
| `iopath.cumsum_50000` | 15.399 ms | 16.031 ms | 15.091 ms | 4.4% | 65 | - | ok |

### optimize

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `heavy.optimize_gd2d_x32` | 4.976 ms | 5.096 ms | 4.976 ms | 1.4% | 6,432 | 155.48 | ok |
| `heavy.optimize_nelder_x32` | 0.484 ms | 0.526 ms | 0.478 ms | 7.4% | 66,157 | 15.12 | ok |
| `single.optimize_argmin_100k` | 8.842 ms | 9.123 ms | 8.842 ms | 0.7% | 113 | - | ok |

### pipeline

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `pipeline.chain_10` | 0.078 ms | 0.100 ms | 0.078 ms | 3.7% | 128,700 | 7.77 | ok |
| `pipeline.chain_100` | 0.174 ms | 0.223 ms | 0.171 ms | 23.2% | 574,713 | 1.74 | ok |
| `pipeline.chain_256` | 0.342 ms | 0.394 ms | 0.343 ms | 0.9% | 748,538 | 1.34 | ok |
| `pipeline.cumsum100_all_10` | 0.305 ms | 0.360 ms | 0.305 ms | 3.6% | 32,787 | 30.50 | ok |
| `pipeline.cumsum100_all_100` | 2.603 ms | 2.863 ms | 2.617 ms | 5.2% | 38,417 | 26.03 | ok |
| `pipeline.cumsum100_all_256` | 6.865 ms | 7.306 ms | 6.865 ms | 5.0% | 37,288 | 26.82 | ok |

### protocol

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `protocol.find` | 0.195 ms | 0.238 ms | 0.197 ms | 4.0% | 5,122 | - | ok |
| `protocol.floor_arg_error` | 0.064 ms | 0.091 ms | 0.064 ms | 6.0% | 15,748 | - | ok |
| `protocol.spec` | 0.067 ms | 0.099 ms | 0.067 ms | 8.9% | 14,837 | - | ok |
| `protocol.tools_list` | 0.088 ms | 0.129 ms | 0.086 ms | 7.6% | 11,351 | - | ok |

### rescan

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `rescan.cumsum100_x10` | 0.320 ms | 0.356 ms | 0.320 ms | 0.6% | 31,279 | 31.97 | ok |
| `rescan.cumsum100_x100` | 3.010 ms | 3.288 ms | 3.012 ms | 3.5% | 33,223 | 30.10 | ok |
| `rescan.cumsum100_x200` | 5.883 ms | 6.136 ms | 5.805 ms | 3.2% | 33,994 | 29.42 | ok |
| `rescan.cumsum100_x400` | 11.731 ms | 12.189 ms | 11.820 ms | 3.2% | 34,098 | 29.33 | ok |
| `rescan.cumsum100_x50` | 1.519 ms | 1.688 ms | 1.571 ms | 9.9% | 32,908 | 30.39 | ok |

### single

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `single.dec_mul_exact` | 0.070 ms | 0.119 ms | 0.070 ms | 14.9% | 14,347 | - | ok |
| `single.expr_eval` | 0.069 ms | 0.086 ms | 0.068 ms | 9.4% | 14,577 | - | ok |
| `single.int_pow_exact` | 0.092 ms | 0.125 ms | 0.094 ms | 8.1% | 10,834 | - | ok |
| `single.mat_mul_100` | 5.275 ms | 5.565 ms | 5.327 ms | 2.6% | 190 | - | ok |
| `single.mat_shape_100` | 2.107 ms | 2.335 ms | 2.101 ms | 6.0% | 475 | - | ok |
| `single.math_add` | 0.075 ms | 0.119 ms | 0.079 ms | 23.3% | 13,245 | - | ok |
| `single.num_integrate_10k` | 0.565 ms | 0.631 ms | 0.565 ms | 1.9% | 1,770 | - | ok |
| `single.ode_rk4_10k` | 1.748 ms | 1.951 ms | 1.745 ms | 3.1% | 572 | - | ok |
| `single.signal_fft_2048` | 1.235 ms | 1.389 ms | 1.235 ms | 5.5% | 810 | - | ok |
| `single.stat_mean_100` | 0.089 ms | 0.135 ms | 0.088 ms | 35.8% | 11,198 | - | ok |

### stateful

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `stateful.udo_formula_define` | 1.848 ms | 2.760 ms | 1.848 ms | 6.4% | 541 | - | ok |

## Process metrics (end of each run)

| Run | RSS | Peak RSS | CPU user | CPU sys | Threads |
|---:|---:|---:|---:|---:|---:|
| 1 | 10.37 MiB | 20.31 MiB | 1.047 s | 0.359 s | 24 |
| 2 | 10.50 MiB | 21.56 MiB | 1.109 s | 0.391 s | 24 |
| 3 | 10.77 MiB | 21.64 MiB | 1.109 s | 0.344 s | 24 |

## Integrity

- Non-deterministic responses across runs: **0** (none)
- Unexpected error envelopes: **0** (none)

## Comparison against baseline

Baseline: `bench_results\v1.2.0-frozen\result.json` (v1.2.0-frozen)

Regression rule: delta > 2.0% **and** greater than the workload's own run-to-run spread, for workloads whose baseline p50 is at least 0.2 ms. Faster-but-noisy and below-floor rows are reported as `watch`, not as regressions.

| Workload | baseline p50 | current p50 | delta | noise band | speedup | fp |
|---|---:|---:|---:|---:|---:|:--:|
| `stateful.udo_formula_define` | 1.684 ms | 1.848 ms | +9.7% (watch) | +/-21% | 0.91x | ok |
| `protocol.find` | 0.182 ms | 0.197 ms | +7.8% (watch) _below floor_ | +/-22% | 0.93x | ok |
| `heavy.integrate1000_x64` | 2.982 ms | 3.117 ms | +4.5% **REGRESSION** | +/-3% | 0.96x | ok |
| `heavy.optimize_gd2d_x32` | 4.790 ms | 4.976 ms | +3.9% **REGRESSION** | +/-2% | 0.96x | ok |
| `heavy.mixed_skew_16` | 6.825 ms | 6.914 ms | +1.3%  | +/-6% | 0.99x | ok |
| `single.ode_rk4_10k` | 1.728 ms | 1.745 ms | +1.0%  | +/-4% | 0.99x | ok |
| `heavy.integrate1000_x16` | 0.852 ms | 0.860 ms | +0.9%  | +/-9% | 0.99x | ok |
| `single.num_integrate_10k` | 0.567 ms | 0.565 ms | -0.3%  | +/-30% | 1.00x | ok |
| `single.optimize_argmin_100k` | 8.936 ms | 8.842 ms | -1.0%  | +/-4% | 1.01x | ok |
| `heavy.optimize_nelder_x32` | 0.489 ms | 0.478 ms | -2.3%  | +/-11% | 1.02x | ok |
| `heavy.integrate1000_x4` | 0.291 ms | 0.284 ms | -2.6%  | +/-15% | 1.03x | ok |
| `batch.scalar_10000_chunked` | 14.808 ms | 14.056 ms | -5.1%  | +/-22% | 1.05x | ok |
| `batch.scalar_1000` | 1.486 ms | 1.399 ms | -5.9%  | +/-16% | 1.06x | ok |
| `dependent.chain_64` | 0.179 ms | 0.165 ms | -8.3%  _below floor_ | +/-40% | 1.09x | ok |
| `heavy.fft512_x8` | 2.351 ms | 2.143 ms | -8.9%  | +/-19% | 1.10x | ok |
| `pipeline.chain_256` | 0.380 ms | 0.343 ms | -9.8%  | +/-20% | 1.11x | ok |
| `heavy.fft512_x16` | 4.875 ms | 4.374 ms | -10.3%  | +/-18% | 1.11x | ok |
| `rescan.cumsum100_x50` | 1.759 ms | 1.571 ms | -10.7%  | +/-26% | 1.12x | ok |
| `rescan.cumsum100_x400` | 13.496 ms | 11.820 ms | -12.4%  | +/-22% | 1.14x | ok |
| `batch.scalar_100` | 0.227 ms | 0.197 ms | -13.3%  | +/-30% | 1.15x | ok |
| `cheap.scalar_4` | 0.086 ms | 0.074 ms | -14.1%  _below floor_ | +/-43% | 1.16x | ok |
| `heavy.fft512_x32` | 10.375 ms | 8.858 ms | -14.6%  | +/-26% | 1.17x | ok |
| `single.mat_mul_100` | 6.290 ms | 5.327 ms | -15.3%  | +/-19% | 1.18x | ok |
| `rescan.cumsum100_x100` | 3.574 ms | 3.012 ms | -15.7%  | +/-26% | 1.19x | ok |
| `single.signal_fft_2048` | 1.472 ms | 1.235 ms | -16.1%  | +/-20% | 1.19x | ok |
| `rescan.cumsum100_x200` | 6.951 ms | 5.805 ms | -16.5%  | +/-25% | 1.20x | ok |
| `pipeline.cumsum100_all_256` | 8.384 ms | 6.865 ms | -18.1%  | +/-34% | 1.22x | ok |
| `iopath.count_50000` | 14.728 ms | 12.057 ms | -18.1%  | +/-24% | 1.22x | ok |
| `dependent.half_64` | 0.178 ms | 0.146 ms | -18.1%  _below floor_ | +/-26% | 1.22x | ok |
| `cheap.scalar_2` | 0.085 ms | 0.070 ms | -18.2%  _below floor_ | +/-38% | 1.22x | ok |
| `single.math_add` | 0.096 ms | 0.079 ms | -18.6%  _below floor_ | +/-36% | 1.23x | ok |
| `iopath.count_10000` | 2.619 ms | 2.121 ms | -19.0%  | +/-33% | 1.23x | ok |
| `pipeline.cumsum100_all_100` | 3.238 ms | 2.617 ms | -19.2%  | +/-34% | 1.24x | ok |
| `bigarg.ref_sum1000_x16` | 0.430 ms | 0.347 ms | -19.2%  | +/-28% | 1.24x | ok |
| `pipeline.chain_100` | 0.214 ms | 0.171 ms | -19.8%  | +/-35% | 1.25x | ok |
| `rescan.cumsum100_x10` | 0.399 ms | 0.320 ms | -19.9%  | +/-31% | 1.25x | ok |
| `bigarg.sum10000_x4` | 11.689 ms | 9.345 ms | -20.0%  | +/-26% | 1.25x | ok |
| `iopath.cumsum_50000` | 18.948 ms | 15.091 ms | -20.4%  | +/-28% | 1.26x | ok |
| `single.mat_shape_100` | 2.659 ms | 2.101 ms | -21.0%  | +/-23% | 1.27x | ok |
| `iopath.cumsum_1000` | 0.395 ms | 0.310 ms | -21.5%  | +/-29% | 1.27x | ok |
| `cheap.scalar_32` | 0.134 ms | 0.105 ms | -21.5%  _below floor_ | +/-33% | 1.27x | ok |
| `bigarg.sum1000_x16` | 4.558 ms | 3.568 ms | -21.7%  | +/-27% | 1.28x | ok |
| `pipeline.cumsum100_all_10` | 0.398 ms | 0.305 ms | -23.3%  | +/-27% | 1.30x | ok |
| `iopath.cumsum_10000` | 3.454 ms | 2.646 ms | -23.4%  | +/-35% | 1.31x | ok |
| `iopath.count_1000` | 0.329 ms | 0.250 ms | -24.2%  | +/-42% | 1.32x | ok |
| `cheap.scalar_16` | 0.116 ms | 0.088 ms | -24.2%  _below floor_ | +/-33% | 1.32x | ok |
| `single.int_pow_exact` | 0.124 ms | 0.094 ms | -24.7%  _below floor_ | +/-33% | 1.33x | ok |
| `cheap.scalar_8` | 0.106 ms | 0.078 ms | -26.1%  _below floor_ | +/-36% | 1.35x | ok |
| `batch.scalar_10` | 0.111 ms | 0.081 ms | -27.4%  _below floor_ | +/-38% | 1.38x | ok |
| `single.stat_mean_100` | 0.121 ms | 0.088 ms | -27.4%  _below floor_ | +/-40% | 1.38x | ok |
| `pipeline.chain_10` | 0.109 ms | 0.078 ms | -28.1%  _below floor_ | +/-33% | 1.39x | ok |
| `single.dec_mul_exact` | 0.098 ms | 0.070 ms | -28.8%  _below floor_ | +/-39% | 1.41x | ok |
| `protocol.spec` | 0.096 ms | 0.067 ms | -30.0%  _below floor_ | +/-38% | 1.43x | ok |
| `single.expr_eval` | 0.099 ms | 0.068 ms | -31.2%  _below floor_ | +/-40% | 1.45x | ok |
| `protocol.floor_arg_error` | 0.094 ms | 0.064 ms | -32.0%  _below floor_ | +/-37% | 1.47x | ok |
| `protocol.tools_list` | 0.130 ms | 0.086 ms | -33.4%  _below floor_ | +/-41% | 1.50x | ok |

- Significant regressions: **2** -> ['heavy.integrate1000_x64', 'heavy.optimize_gd2d_x32']
- Watch (over threshold but within noise): **2** -> ['stateful.udo_formula_define', 'protocol.find']
- Fingerprint mismatches: **0**

