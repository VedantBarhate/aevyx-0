# Stage 9 client/server research application

**Completion level 5 for local application integration.** Genuine private CKKS inference and the public-trivial TFHE-rs autonomous circuit both completed over TCP loopback. The CKKS client retains the secret key, decrypts final logits locally and chooses the next token. The deployed TFHE diagnostic uses public-trivial inputs and completes its fixed-budget sequence inside one job. Stage 8 remains at Level 3 pending genuine private multi-token verification. Stage 7.6 remains at Level 5 for its genuine short-context, single-token integrated inference witness. Private full-context inference is deferred.

## Implementation and security

The FastAPI service authenticates bearer credentials, checks resource ownership, bounds binary uploads, verifies the declared public key digest, and binds jobs to a backend, frozen model, profile and cryptographic session ID. The session and job managers run one expensive evaluation at a time. Owners can poll public telemetry, cancel work and fetch complete encrypted results. Job data is staged under generated names and removed on cancellation, session expiry, deletion or graceful shutdown. Test-only backends are injected in the automated tests and are absent from the normal launcher.

TenSEAL uses the existing Stage 6 worker and reuses its public context across predictions. The worker loads the pinned evaluator bundle and rejects a context containing a secret key. The trusted client emits existing ciphertext packets and verifies result metadata before decryption. Reference checks use the frozen Float64 model exclusively on the trusted side.

The TFHE adapter restores the same frozen Q16 model and existing TFHE-rs 1.4.3 evaluator. It accepts a bounded serialized compressed server key and checks that every signed input ciphertext is trivial before running the circuit. The guard checks the ciphertext representation without decrypting it. The client and server use separate scratch paths. The trusted setup and verification roles handle expected outputs and the private key. WSL runs the existing timeout, disk and process-tree supervisor with a 512 MiB guest reserve, 384 MiB host reserve where measurable and an 8 GiB tree ceiling. Cancellation uses a marker observed by the supervisor, which kills its Rust process group.

The deployment uses the honest-but-curious model with a trusted local OS. Request sizes, context lengths, public generation limits, timing and resource usage can be observed. The access-control and bounded-job tests exercise the deployment boundary as a research service. Independent security assessment, hard multi-tenant isolation and remote deployment remain outside the verified scope.

## Reproduction and environment

The test environment used Windows Python 3.12, local TenSEAL 0.3.16, FastAPI 0.115.12, Uvicorn 0.27.0, HTTPX 0.28.1, Pydantic 2.12.5 and psutil 5.9.7. The application packages were already present. The Rust guard was built against the existing WSL TFHE-rs 1.4.3 release dependency. No environment upgrades or WSL configuration changes were needed. [FastAPI 0.115.12](https://github.com/fastapi/fastapi/tree/0.115.12), [Uvicorn 0.27.0](https://github.com/encode/uvicorn/tree/0.27.0), [HTTPX 0.28.1](https://github.com/encode/httpx/tree/0.28.1).

Use the CLI for the trusted interface. The optional browser interface was omitted. The startup commands, API routes, binary protocol, storage lifecycle and local threat model are described in the deployment guide. [Local deployment](local_deployment.md).

```powershell
$env:PYTHONPATH = (Resolve-Path .crypto-deps).Path
python -m experiments.crypto.stage09_smoke private_ckks
python -m experiments.crypto.stage09_smoke autonomous_tfhe
```

The TFHE command requires the existing Stage 8 binary and the Stage 9 guard build described in the deployment guide. Each smoke binds an ephemeral TCP loopback port, uses a fresh credential and cryptographic session, and exits after verification. The smoke runner hosts the ASGI server on a separate thread and the crypto evaluator in an independent process. The documented server launcher was also started independently and verified with the trusted CLI's capability request and a graceful cleanup.

## Preservation and automated checks

The repository baseline is `main` at `cd1e515`, with the local `v0.8.0-beta.1` tag pointing at that commit and `origin` configured for `VedantBarhate/aevyx-0`. Reverified 128 prior artifact fingerprints, the frozen Q16 model archive and all 32 retained Stage 7.6 encrypted-logit digests through the existing Stage 8 preflight. The checkpoint SHA-256 matched `59e096606309870951b09e1c7ab76fdd8ae8da0c55da920863a14a77459c3ba7`. The 47 frozen selection fixtures remain present.

The regression suite reported 192 passed, including 187 existing tests and five Stage 9 API/wire tests. The latter exercise authentication, ownership, key fingerprint and metadata validation, size limits, progress, binary result transport, cancellation, expiry, cleanup and malformed frames. Native loopback smoke results are reported separately below.

## Measured loopback results

| Measurement | Private CKKS | TFHE-rs public-trivial diagnostic |
| --- | --- | --- |
| Trusted result | IDs 19 and 7, matching both Float64 greedy selections | IDs 19 and 7, with exact integer logits and validity, EOS and finished flags |
| Maximum absolute logit error vs Float64 | 0.000339 across two requests | 0.000441 across two generated positions |
| API startup | 0.202 s | 0.202 s |
| Public evaluation material | 510,325,921 bytes | 30,146,955 bytes |
| HTTP session setup | 18.44 s, including 11.89 s to restore the public context | 3.08 s, including typed server-key validation |
| Request bytes | 1,824,305 then 3,648,519 | 2,112,864 |
| Result bytes | 262,389 each | 34,047,577 |
| HTTP submission and result retrieval | 21–28 ms per operation | 22 ms to submit, 605 ms to retrieve |
| Server job time | 8.81 s then 11.50 s | 42.44 s, including a 36.26 s native run |
| Observed peak RSS | 4.85 GiB combined for the smoke process and worker, including session setup | 243 MiB native worker tree |

The native TFHE response reported one server-key restore, zero intermediate client calls, and zero intermediate decryptions. The CKKS worker acknowledged a public-only context and served both client-assisted predictions with that same context. Its timings include separate encryption, serialization, deserialization and decryption samples. HTTP timings include localhost transport and application work and were measured separately from job execution. The compact evidence records per-run timing and resource telemetry. Raw ciphertexts, key archives and transient identifiers are excluded from the shareable evidence. [Loopback evidence](stage_09_loopback_evidence.json).

## Deferred work

Stage 10 retains private two-token autonomous generation, private full-context TFHE inference, broader native numerical coverage, private EOS verification, longer sequences, performance work, independent security assessment and any separately approved remote deployment. The recommended milestone after review is `v0.9.0-beta.1`. No milestone was created.
