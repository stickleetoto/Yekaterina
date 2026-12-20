# Yekaterina Benchmark - v1.5.0

Scope: **MCP-only; no LLM, no network.**

## Environment

| Field | Value |
|---|---|
| Harness / workload set | v1.0 / v1 |
| Platform | Windows-11-10.0.26300-SP0 |
| Logical / physical CPUs | 16 / 10 |
| rustc | rustc 1.98.0 (88d9e12ae 2026-08-18) |
| Workers arg | `(default)` |
| Binary | 5,184,512 B, sha256 `d243fb6ca8ca526a...` |
| Source fingerprint | `d505a59e9a43d74c...` (77 files) |
| Runs x reps | 3 |

## MCP surface (frozen invariant)

- Tools: **3** -> ['yk.compute', 'yk.find', 'yk.spec']
- Schema bytes: **1725**
- Schema tokens: **412** (tiktoken:o200k_base)
- Frozen surface (3 tools / 412 tokens / 1725 bytes): **PASS**
- Serialization: `json.dumps({'tools':...}, separators=(',',':'), sort_keys=True)`

## Cold start

- p50 **13.004 ms**, p95 14.482 ms, min 12.261 ms (n=15, process spawn through MCP initialize)

## Workloads

### batch

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `batch.scalar_10` | 0.179 ms | 0.202 ms | 0.186 ms | 47.2% | 55,835 | 17.91 | ok |
| `batch.scalar_100` | 0.361 ms | 0.495 ms | 0.367 ms | 37.8% | 277,239 | 3.61 | ok |
| `batch.scalar_1000` | 2.308 ms | 2.572 ms | 2.344 ms | 43.4% | 433,332 | 2.31 | ok |
| `batch.scalar_10000_chunked` | 23.261 ms | 34.492 ms | 23.296 ms | 36.4% | 429,913 | 2.33 | ok |

### bigarg

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `bigarg.ref_sum1000_x16` | 0.612 ms | 0.679 ms | 0.612 ms | 17.7% | 26,140 | 38.26 | ok |
| `bigarg.sum10000_x4` | 15.417 ms | 21.705 ms | 15.618 ms | 32.0% | 259 | 3854.20 | ok |
| `bigarg.sum1000_x16` | 5.998 ms | 6.942 ms | 6.059 ms | 24.3% | 2,668 | 374.86 | ok |

### cheap

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `cheap.scalar_16` | 0.201 ms | 0.271 ms | 0.200 ms | 5.3% | 79,582 | 12.57 | ok |
| `cheap.scalar_2` | 0.163 ms | 0.306 ms | 0.164 ms | 7.6% | 12,274 | 81.47 | ok |
| `cheap.scalar_32` | 0.232 ms | 0.444 ms | 0.222 ms | 25.8% | 137,694 | 7.26 | ok |
| `cheap.scalar_4` | 0.167 ms | 0.222 ms | 0.172 ms | 32.5% | 23,959 | 41.74 | ok |
| `cheap.scalar_8` | 0.186 ms | 0.287 ms | 0.186 ms | 2.0% | 42,941 | 23.29 | ok |

### dependent

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `dependent.chain_64` | 0.308 ms | 0.395 ms | 0.297 ms | 36.2% | 208,062 | 4.81 | ok |
| `dependent.half_64` | 0.306 ms | 1.126 ms | 0.301 ms | 42.1% | 209,082 | 4.78 | ok |

### heavy

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `heavy.fft512_x16` | 7.386 ms | 7.983 ms | 7.437 ms | 35.6% | 2,166 | 461.59 | ok |
| `heavy.fft512_x32` | 16.735 ms | 29.217 ms | 16.735 ms | 45.9% | 1,912 | 522.98 | ok |
| `heavy.fft512_x8` | 3.389 ms | 8.193 ms | 3.589 ms | 30.9% | 2,360 | 423.69 | ok |
| `heavy.integrate1000_x16` | 1.763 ms | 2.058 ms | 1.797 ms | 53.7% | 9,074 | 110.21 | ok |
| `heavy.integrate1000_x4` | 0.575 ms | 0.625 ms | 0.578 ms | 50.3% | 6,960 | 143.68 | ok |
| `heavy.integrate1000_x64` | 6.620 ms | 7.549 ms | 6.638 ms | 54.5% | 9,668 | 103.44 | ok |
| `heavy.mixed_skew_16` | 15.797 ms | 31.470 ms | 15.970 ms | 49.7% | 1,013 | 987.29 | ok |

### iopath

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `iopath.count_1000` | 0.473 ms | 0.768 ms | 0.477 ms | 23.9% | 2,114 | - | ok |
| `iopath.count_10000` | 3.283 ms | 4.223 ms | 3.459 ms | 22.0% | 305 | - | ok |
| `iopath.count_50000` | 18.113 ms | 22.607 ms | 18.334 ms | 17.3% | 55 | - | ok |
| `iopath.cumsum_1000` | 0.570 ms | 1.020 ms | 0.541 ms | 44.2% | 1,755 | - | ok |
| `iopath.cumsum_10000` | 4.288 ms | 5.188 ms | 4.337 ms | 32.4% | 233 | - | ok |
| `iopath.cumsum_50000` | 24.286 ms | 57.194 ms | 24.790 ms | 70.4% | 41 | - | ok |

### optimize

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `heavy.optimize_gd2d_x32` | 9.505 ms | 10.670 ms | 9.728 ms | 53.8% | 3,367 | 297.03 | ok |
| `heavy.optimize_nelder_x32` | 0.895 ms | 4.013 ms | 0.921 ms | 120.6% | 35,750 | 27.97 | ok |
| `single.optimize_argmin_100k` | 21.238 ms | 22.354 ms | 21.374 ms | 60.7% | 47 | - | ok |

### pipeline

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `pipeline.chain_10` | 0.197 ms | 0.499 ms | 0.181 ms | 24.5% | 50,761 | 19.70 | ok |
| `pipeline.chain_100` | 0.372 ms | 1.606 ms | 0.377 ms | 15.5% | 268,528 | 3.72 | ok |
| `pipeline.chain_256` | 0.643 ms | 0.907 ms | 0.641 ms | 32.2% | 397,824 | 2.51 | ok |
| `pipeline.cumsum100_all_10` | 0.575 ms | 1.036 ms | 0.569 ms | 20.8% | 17,379 | 57.54 | ok |
| `pipeline.cumsum100_all_100` | 4.344 ms | 4.882 ms | 4.405 ms | 27.4% | 23,019 | 43.44 | ok |
| `pipeline.cumsum100_all_256` | 12.079 ms | 25.569 ms | 12.340 ms | 30.0% | 21,193 | 47.18 | ok |

### protocol

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `protocol.find` | 0.750 ms | 1.172 ms | 0.669 ms | 56.7% | 1,334 | - | ok |
| `protocol.floor_arg_error` | 0.152 ms | 0.229 ms | 0.160 ms | 29.2% | 6,598 | - | ok |
| `protocol.spec` | 0.163 ms | 0.243 ms | 0.163 ms | 6.7% | 6,139 | - | ok |
| `protocol.tools_list` | 0.196 ms | 0.314 ms | 0.200 ms | 31.0% | 5,109 | - | ok |

### rescan

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `rescan.cumsum100_x10` | 0.562 ms | 0.905 ms | 0.555 ms | 14.0% | 17,778 | 56.25 | ok |
| `rescan.cumsum100_x100` | 4.975 ms | 6.311 ms | 5.013 ms | 28.7% | 20,100 | 49.75 | ok |
| `rescan.cumsum100_x200` | 9.788 ms | 10.737 ms | 9.788 ms | 40.6% | 20,433 | 48.94 | ok |
| `rescan.cumsum100_x400` | 19.873 ms | 22.724 ms | 19.890 ms | 29.8% | 20,128 | 49.68 | ok |
| `rescan.cumsum100_x50` | 2.411 ms | 2.704 ms | 2.468 ms | 31.1% | 20,739 | 48.22 | ok |

### single

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `single.dec_mul_exact` | 0.173 ms | 0.257 ms | 0.170 ms | 21.2% | 5,790 | - | ok |
| `single.expr_eval` | 0.162 ms | 0.210 ms | 0.167 ms | 38.8% | 6,188 | - | ok |
| `single.int_pow_exact` | 0.218 ms | 0.307 ms | 0.214 ms | 30.2% | 4,581 | - | ok |
| `single.mat_mul_100` | 8.610 ms | 18.337 ms | 8.751 ms | 28.2% | 116 | - | ok |
| `single.mat_shape_100` | 3.326 ms | 4.205 ms | 3.333 ms | 24.1% | 301 | - | ok |
| `single.math_add` | 0.168 ms | 0.221 ms | 0.176 ms | 24.1% | 5,956 | - | ok |
| `single.num_integrate_10k` | 1.110 ms | 1.355 ms | 1.131 ms | 45.9% | 901 | - | ok |
| `single.ode_rk4_10k` | 3.610 ms | 6.138 ms | 3.694 ms | 49.7% | 277 | - | ok |
| `single.signal_fft_2048` | 2.107 ms | 3.710 ms | 2.121 ms | 23.5% | 475 | - | ok |
| `single.stat_mean_100` | 0.201 ms | 0.302 ms | 0.211 ms | 23.4% | 4,983 | - | ok |

### stateful

| Workload | p50 | p95 | stable p50 | spread | ops/s | us/op | det |
|---|---:|---:|---:|---:|---:|---:|:--:|
| `stateful.udo_formula_define` | 3.115 ms | 4.784 ms | 3.300 ms | 46.2% | 321 | - | ok |

## Process metrics (end of each run)

| Run | RSS | Peak RSS | CPU user | CPU sys | Threads |
|---:|---:|---:|---:|---:|---:|
| 1 | 12.15 MiB | 21.68 MiB | 2.312 s | 0.484 s | 24 |
| 2 | 12.17 MiB | 21.22 MiB | 2.281 s | 0.453 s | 23 |
| 3 | 12.40 MiB | 20.51 MiB | 1.266 s | 0.453 s | 24 |

## Integrity

- Non-deterministic responses across runs: **0** (none)
- Unexpected error envelopes: **0** (none)

