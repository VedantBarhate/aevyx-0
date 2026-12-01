# Encrypted inference benchmarks

A persistent local worker reused one checked public context. The clock starts after initialization for every warm request. The evaluator column with IPC captures packet transmission, the remote graph, and result transfer. The native evaluator column sums measured operations, including native ciphertext reconstruction and output serialization. Total latency includes client encryption and final decryption. Preparation timings are reported separately.

| Context | Warm requests | Encryption median s | Native evaluator median s | Evaluator with IPC median s | Total median s | Float64 PyTorch median µs | Native overhead |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 3 | 0.099 | 8.026 | 8.036 | 8.132 | 411.20 | 19,519× |
| 4 | 1 | 0.375 | 18.432 | 18.455 | 18.833 | 629.20 | 29,295× |
| 8 | 1 | 0.718 | 31.262 | 31.305 | 32.025 | 400.00 | 78,154× |
| 12 | 1 | 0.941 | 45.298 | 45.360 | 46.305 | 185.70 | 243,932× |
| 16 | 1 | 1.444 | 57.781 | 57.863 | 59.310 | 415.60 | 139,030× |

| Context | Input ciphertext bytes (median) | Output ciphertext bytes (median) | Tokenization µs | Embedding µs | Decrypt and load ms |
| --- | --- | --- | --- | --- | --- |
| 1 | 1,824,540 | 262,291 | 293.50 | 790.20 | 3.51 |
| 4 | 7,296,324 | 262,291 | 43.80 | 649.00 | 3.07 |
| 8 | 14,593,795 | 262,291 | 40.30 | 61.00 | 1.70 |
| 12 | 21,891,344 | 262,291 | 34.00 | 51.50 | 3.25 |
| 16 | 29,186,848 | 262,291 | 58.50 | 125.10 | 3.48 |

The length-one case has three repetitions. Other context lengths have one timed request each. Mean, median, minimum, maximum, population standard deviation, and sample counts are recorded in `runs/stage_05/comparison.json`. Samples were too small for useful tail latency estimates.

Stage 3 recorded 406.30 µs historical optimized plaintext latency. The fresh Float64 measurements use the same context lengths as the encrypted benchmark and exclude tokenization, embedding, and key setup. Performance is measured per independent request.

See the [Stage 5 verification report](stage_05_report.md) for setup, peak working set, evaluators, and model accuracy.
