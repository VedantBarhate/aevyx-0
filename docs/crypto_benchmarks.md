# Stage 4 CPU benchmarks

Timings are native Windows measurements. Context setup is separate from request timings. The evaluator medians below time only operation execution on loaded ciphertexts. The round-trip row in that table measures identity dispatch. The client table measures encryption and serialization separately.

The full benchmark matrix uses vector lengths 1, 8, 16, 32 and 128, with a warm-up and fresh encryptions in each trial. The small-sample timing p95 is descriptive. It records mean, median, minimum, maximum, p95, standard deviation and repetition count for each lifecycle step. Error summaries use a denominator floor of 1e-6 for the mean relative error. Tail quantiles are reported only when enough values were measured.

| Profile | Encrypt ms | Input serialize ms | Result deserialize ms | Decrypt ms | Maximum round-trip error |
| --- | --- | --- | --- | --- | --- |
| basic | 6.928 | 4.776 | 1.375 | 2.044 | 2.530e-9 |
| intermediate | 31.450 | 34.317 | 12.347 | 15.786 | 5.499e-6 |
| higher_precision | 28.104 | 35.308 | 10.286 | 13.319 | 7.265e-9 |

| Profile | Operation | Input → output | Median evaluate ms | Measured repeats | Mean abs error | Max abs error | Moduli consumed |
| --- | --- | --- | --- | --- | --- | --- | --- |
| basic | roundtrip | 8 → 8 | 0.008 | 5 | 7.936e-10 | 3.334e-9 | 0 |
| basic | add | 8 → 8 | 0.101 | 5 | 1.418e-9 | 3.381e-9 | 0 |
| basic | subtract | 8 → 8 | 0.123 | 5 | 1.252e-9 | 3.752e-9 | 0 |
| basic | add_plain | 8 → 8 | 1.414 | 5 | 8.116e-10 | 3.256e-9 | 0 |
| basic | mul_plain | 8 → 8 | 2.587 | 5 | 3.521e-6 | 2.575e-5 | 1 |
| basic | multiply | 8 → 8 | 5.668 | 5 | 3.522e-6 | 2.578e-5 | 1 |
| basic | square | 8 → 8 | 5.430 | 5 | 4.850e-6 | 3.437e-5 | 1 |
| basic | constant scaling | 8 → 8 | 1.560 | 5 | 5.786e-8 | 2.691e-7 | 1 |
| basic | dot | 8 → 1 | 13.554 | 5 | 1.168e-6 | 1.185e-6 | 1 |
| basic | dot_plain | 8 → 1 | 11.378 | 5 | 1.171e-6 | 1.185e-6 | 1 |
| basic | sum | 8 → 1 | 13.168 | 5 | 9.020e-7 | 9.134e-7 | 0 |
| basic | matrix | 8 → 16 | 52.048 | 5 | 4.863e-7 | 1.085e-6 | 1 |
| basic | affine | 8 → 16 | 56.409 | 5 | 4.868e-7 | 1.093e-6 | 1 |
| basic | polynomial | 11 → 11 | 6.759 | 5 | 4.188e-6 | 1.449e-5 | 2 |
| basic | factored | 11 → 11 | 4.933 | 5 | 4.657e-6 | 2.253e-5 | 2 |
| intermediate | roundtrip | 8 → 8 | 0.008 | 5 | 1.513e-6 | 4.487e-6 | 0 |
| intermediate | add | 8 → 8 | 0.504 | 5 | 2.398e-6 | 1.157e-5 | 0 |
| intermediate | subtract | 8 → 8 | 0.505 | 5 | 2.016e-6 | 6.818e-6 | 0 |
| intermediate | add_plain | 8 → 8 | 6.083 | 5 | 1.602e-6 | 6.875e-6 | 0 |
| intermediate | mul_plain | 8 → 8 | 13.779 | 5 | 2.404e-3 | 1.760e-2 | 1 |
| intermediate | multiply | 8 → 8 | 58.942 | 5 | 2.402e-3 | 1.766e-2 | 1 |
| intermediate | square | 8 → 8 | 52.133 | 5 | 3.308e-3 | 2.350e-2 | 1 |
| intermediate | constant scaling | 8 → 8 | 9.280 | 5 | 4.017e-5 | 1.918e-4 | 1 |
| intermediate | dot | 8 → 1 | 160.575 | 5 | 1.630e-3 | 1.654e-3 | 1 |
| intermediate | dot_plain | 8 → 1 | 126.734 | 5 | 1.603e-3 | 1.661e-3 | 1 |
| intermediate | sum | 8 → 1 | 129.615 | 5 | 1.819e-3 | 1.862e-3 | 0 |
| intermediate | matrix | 8 → 16 | 421.707 | 5 | 3.321e-4 | 7.458e-4 | 1 |
| intermediate | affine | 8 → 16 | 403.177 | 5 | 3.323e-4 | 7.401e-4 | 1 |
| intermediate | polynomial | 11 → 11 | 62.896 | 5 | 1.747e-3 | 6.066e-3 | 2 |
| intermediate | factored | 11 → 11 | 54.358 | 5 | 1.899e-3 | 9.017e-3 | 2 |
| higher_precision | roundtrip | 8 → 8 | 0.008 | 5 | 1.905e-9 | 1.049e-8 | 0 |
| higher_precision | add | 8 → 8 | 0.452 | 5 | 2.317e-9 | 7.998e-9 | 0 |
| higher_precision | subtract | 8 → 8 | 0.432 | 5 | 2.472e-9 | 7.306e-9 | 0 |
| higher_precision | add_plain | 8 → 8 | 4.811 | 5 | 1.945e-9 | 1.325e-8 | 0 |
| higher_precision | mul_plain | 8 → 8 | 12.273 | 5 | 3.755e-5 | 2.747e-4 | 1 |
| higher_precision | multiply | 8 → 8 | 43.223 | 5 | 3.756e-5 | 2.748e-4 | 1 |
| higher_precision | square | 8 → 8 | 42.493 | 5 | 5.172e-5 | 3.664e-4 | 1 |
| higher_precision | constant scaling | 8 → 8 | 7.618 | 5 | 6.152e-7 | 2.863e-6 | 1 |
| higher_precision | dot | 8 → 1 | 129.350 | 5 | 1.363e-6 | 1.392e-6 | 1 |
| higher_precision | dot_plain | 8 → 1 | 98.148 | 5 | 1.344e-6 | 1.377e-6 | 1 |
| higher_precision | sum | 8 → 1 | 106.268 | 5 | 1.457e-6 | 1.497e-6 | 0 |
| higher_precision | matrix | 8 → 16 | 326.869 | 5 | 5.193e-6 | 1.158e-5 | 1 |
| higher_precision | affine | 8 → 16 | 323.327 | 5 | 5.192e-6 | 1.158e-5 | 1 |
| higher_precision | polynomial | 11 → 11 | 50.042 | 5 | 2.404e-5 | 8.316e-5 | 2 |
| higher_precision | factored | 11 → 11 | 43.563 | 5 | 2.589e-5 | 1.215e-4 | 2 |

All length-specific results, shapes, input and output byte sizes, and per-call timings are in `runs/stage_04/benchmarks/`. The profile results in the [Stage 4 report](stage_04_report.md) record key and context setup costs, peak working set, and packing payload sizes.

basic recorded 65 benchmark operation rows with repetition counts 5 and 10. intermediate recorded 65 benchmark operation rows with repetition counts 5 and 10. higher_precision recorded 65 benchmark operation rows with repetition counts 5 and 10.
