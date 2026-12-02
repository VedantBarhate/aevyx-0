# Stage 8 autonomous generation benchmarks

The first private candidate is frozen fixture stage_05/1-58/0, starting with token ID 30 (BOS). Its public budget is two steps at context lengths 1 and 2. Both independent references select IDs 19 and 7, which decode to `th`, without EOS. No private Stage 8 execution has been launched.

The planning estimate is 6,874 seconds, or about 1 hour 55 minutes. It uses the measured Stage 7.6 context-1 round trip and scales measured forward time for the second step using the existing context-2 workload ratio. It also includes Stage 7.6 selection and bridge costs as proxies for the second step. This estimate includes protocol overhead through the measured baseline and remains sensitive to ciphertext carries and machine load.

The deferred Stage 10 plan records a proposed 10,800-second cap for the whole private operation. Stage 7.6 measured about 240 MiB peak RSS. The two-step experiment is expected to remain below 1 GiB RSS, pending private measurement. The existing supervisor retains the 512 MiB guest reserve, 384 MiB host reserve where measurable, 8 GiB process-tree ceiling and disk guards.

The independent plaintext audit matched full Q16 and Float64 trajectories on all 31 frozen natural starting contexts at two steps. Its Float64 mean absolute logit error was 0.000228717 and maximum error was 0.00251436, using corresponding integer histories for the numeric comparison. This is plaintext evidence.

## Native public-trivial protocol trial

The fresh evaluator completed two steps with an exact trusted result in 19.67 seconds. Step times were 9.02 and 9.40 seconds. The sampled process-tree peak was 258,686,976 bytes. The trusted comparison of its 64 final diagnostic codes gave Float64 MAE 0.0000970678 and maximum error 0.000441296 for this fixture. The separate private estimate is retained for Stage 10 planning.

At the Stage 8 planning checkpoint, Windows reported 5,297 MiB available and WSL reported 7,067 MiB available. Private peak RSS remains an estimate below 1 GiB. The proposed three-hour cap includes trusted setup, evaluation and verification. Cancellation uses the existing supervisor, with encrypted partial evidence preserved and temporary private-key material removed.
