# Encrypted generation benchmarks

The client and evaluator ran as separate Windows processes on an AMD Ryzen 5 5600H with 12 logical CPUs and 15.34 GiB physical memory. The runtime used Windows 11 build 26300, Python 3.12.10, NumPy 1.26.4, PyTorch 2.5.1+cpu, TenSEAL 0.3.16, and psutil 5.9.7. The Stage 5 native CKKS profile uses degree 16384, 432 coefficient-modulus bits and initial scale 2^39, with native TC128 parameter validation.

Cold setup covers key generation, public context export, pipe transfer, worker reconstruction and public decoder loading. Warm timings begin with generation state ready, after setup. Native operation time sums the operation trace. It includes native load and serialization where traced. Client load and decryption are measured separately. Visible throughput excludes EOS, and token throughput includes it. RSS values sample working sets throughout communication and evaluation. A sampled peak can miss short-lived allocations.

Reproduce the studies sequentially from the repository root with the optional CKKS dependencies on the Python import path.

```powershell
python -m experiments.crypto.stage6 --smoke
python -m experiments.crypto.stage6
python -m experiments.crypto.stage6 --extended
foreach ($n in 1,2,4) { python -m experiments.crypto.stage6 --thread-study --threads $n }
python -m experiments.crypto.generation_equivalence
python -m experiments.crypto.attention_associativity
python -m benchmarks.encrypted_generation
```

The runner resumes completed public cases and records each fresh key session with a new identity. Detailed traces, setup timings, and wire receipts are under `runs/stage_06`. The benchmark summarizes completed records without running inference.

## Measured results

One baseline evaluator served 17 predictions over 6 public prompts. The separate extended session served 4 more. The baseline produced 16 visible characters in 805.84 s at 1.19 warm characters/min and 1.27 warm tokens/min. Including one 40.51 s initialization, visible throughput was 1.13 characters/min.

Across both principal sessions, 20 visible characters and 21 predicted tokens took 932.53 s warm. That is 1.29 visible characters/min or 1.35 tokens/min, at a peak combined RSS of 5.34 GiB. Including both setups, visible throughput was 1.18 characters/min. The two sessions transferred 1,453,545,978 bytes in total.

| Context rows | Requests | Mean step s | Range s | Mean client encryption s | Mean native evaluator s | Mean client load/decrypt ms | Visible chars/min | Mean input bytes | Mean output bytes | Peak sampled combined GiB¹ |
| ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 8.05 | 8.05–8.05 | 0.047 | 7.92 | 4.23 | 7.46 | 1,824,337 | 262,291 | 2.20 |
| 2 | 1 | 11.97 | 11.97–11.97 | 0.085 | 11.75 | 4.46 | 5.01 | 3,648,149 | 262,291 | 2.22 |
| 3 | 1 | 14.93 | 14.93–14.93 | 0.123 | 14.61 | 4.52 | 4.02 | 5,472,704 | 262,291 | 2.22 |
| 6 | 1 | 26.18 | 26.18–26.18 | 0.260 | 25.51 | 3.59 | 2.29 | 10,944,945 | 262,291 | 2.23 |
| 7 | 1 | 29.51 | 29.51–29.51 | 0.297 | 28.77 | 3.95 | 2.03 | 12,769,962 | 262,291 | 2.23 |
| 8 | 2 | 33.21 | 32.95–33.47 | 0.344 | 32.32 | 3.76 | 1.81 | 14,593,816 | 262,291 | 2.24 |
| 9 | 2 | 36.72 | 35.93–37.52 | 0.369 | 35.76 | 4.30 | 1.63 | 16,417,983 | 262,291 | 2.24 |
| 10 | 1 | 40.95 | 40.95–40.95 | 0.405 | 39.92 | 3.50 | 1.47 | 18,242,761 | 262,291 | 2.25 |
| 12 | 1 | 45.86 | 45.86–45.86 | 0.523 | 44.57 | 4.02 | 1.31 | 21,893,003 | 262,291 | 0.44 |
| 15 | 1 | 59.52 | 59.52–59.52 | 0.597 | 58.04 | 3.80 | 1.01 | 27,363,734 | 262,291 | 2.26 |
| 16 | 9 | 61.74 | 58.93–64.39 | 0.659 | 60.08 | 4.06 | 0.86 | 29,187,286 | 262,291 | 2.27 |

¹ Maximum of the last periodic RSS sample saved per request, grouped by length. The session-wide high-water mark below includes all sampled points.

| Public fixture | Warm first visible character s | Cold first visible character s if first in session |
| --- | ---: | ---: |
| empty | 8.05 | 48.56 |
| cat | 32.95 | 73.47 |
| slide | 59.52 | 100.04 |
| full | 63.94 | 104.46 |
| eos | — | — |
| low-margin | 45.86 | 86.38 |
| a-dog | 26.18 | 66.32 |

The cold fixture column projects its measured setup plus its measured warm first-character latency. Only the first fixture of each session actually incurs setup.

## Session and communication

| Run | Worker PID | Initialization / public transfers | Requests successful / failed | Setup s | Client / worker / combined peak GiB | Closed / exit | On-wire bytes |
| --- | ---: | --- | --- | ---: | --- | --- | ---: |
| Baseline | 35312 | 1 / 1 | 17 / 0 | 40.51 | 1.82 / 3.44 / 5.26 | Yes / 0 | 887,360,624 |
| Extended | 14256 | 1 / 1 | 4 / 0 | 40.14 | 1.82 / 3.52 / 5.34 | Yes / 0 | 566,185,354 |
| Smoke | 29760 | 1 / 1 | 3 / 0 | 38.57 | 1.82 / 3.50 / 5.32 | Yes / 0 | 522,078,600 |
| 1 threads | 5500 | 1 / 1 | 3 / 0 | 46.36 | 1.82 / 3.58 / 5.40 | Yes / 0 | 522,087,243 |
| 2 threads | 19800 | 1 / 1 | 3 / 0 | 40.43 | 1.82 / 3.46 / 5.21 | Yes / 0 | 522,087,249 |
| 4 threads | 21844 | 1 / 1 | 3 / 0 | 38.74 | 1.82 / 3.46 / 5.27 | Yes / 0 | 522,075,732 |

Baseline bytes by category were 510,328,954 public context, 397 setup metadata and framing, 372,140,497 input ciphertexts, 4,458,947 output ciphertexts, 23,608 request framing, 1,802 response framing, and 406,419 response diagnostics. The byte categories sum to the measured pipe total.

Baseline context/key creation took 6.76 s, Galois keys 5.69 s, export 16.36 s, pipe write/flush 0.134 s, worker reconstruction 11.35 s, and weight load 0.046 s. Transfer and reconstruction timers can overlap. First and last request-end RSS samples were 2.20 and 0.44 GiB combined. The highest such sample was 2.27 GiB. The measurements show transient evaluator allocations. The worker processes fresh windows without a generation cache.

The largest native operation totals were `k` 253.6 s, `v` 252.6 s, `packed_score_reduce` 174.9 s, `q` 20.7 s. The native trace and the context-dependent step times identify evaluator work as the dominant cost. Client history and token selection contribute little compared with native ciphertext operations.

## Matched 1/2/4-thread runs

Every row used fresh keys and the same empty prompt, greedy policy, three requests, and growing lengths 1, 2 and 3. Each row is one observed session. CPU/wall is evaluator process CPU seconds divided by evaluator-call wall seconds.

| Native threads | Mean step s | Mean evaluator-call s | Setup s | CPU/wall | Warm chars/min | Max error | Local | Exact | Combined peak GiB |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| 1 | 17.79 | 17.60 | 46.36 | 0.95 | 3.37 | 0.0004 | 100% | 1/1 | 5.40 |
| 2 | 11.60 | 11.40 | 40.43 | 1.53 | 5.17 | 0.000401 | 100% | 1/1 | 5.21 |
| 4 | 10.57 | 10.37 | 38.74 | 1.78 | 5.68 | 0.000401 | 100% | 1/1 | 5.27 |

The best observed length-16 step was 58.93 s and the median was 62.07 s. Four threads was fastest in the short-context comparison at 31.71 s for three predictions versus 34.79 s for two threads. The 30-second full-context aspiration remains open. Two threads remain the selected profile because the public sliding and full-window study verified that setting; the thread comparison only measures short contexts.
