# Stage 9 local research deployment

The trusted client prepares prompts and holds the keys. The authenticated FastAPI service receives public evaluation material, ciphertexts and bounded request metadata. Launch both on Windows. TenSEAL evaluates in a persistent Windows subprocess. The opt-in TFHE-rs diagnostic uses the existing WSL2 Rust evaluator and supervisor over the repository mount. The API binds to IPv4 loopback.

## Run locally

Run these commands from the repository root. Use the existing Python research environment or an isolated equivalent. Install the application pins into that environment if needed.

```powershell
python -m pip install -r requirements-app.txt
$env:PYTHONPATH = (Resolve-Path .crypto-deps).Path
python -m scripts.aevyx_server --create-token
python -m scripts.aevyx_server
```

The CKKS mode requires the pinned TenSEAL dependency and the frozen public evaluator weights at `runs/stage_05/weights`. If the weights are absent, use the existing Stage 5 preparation workflow. Apply the same Python environment to the trusted-client terminal. If the token already exists, keep it or specify a new private file with `--token-file` on both commands.

```powershell
python -m scripts.aevyx_client capabilities
python -m scripts.aevyx_client generate --mode private_ckks --prompt= --max-new-tokens 2 --verify-reference
python -m scripts.aevyx_client generate --mode autonomous_tfhe --prompt= --max-new-tokens 2 --prepare-only
```

Private Mode is client-assisted. The client decrypts each final logit vector, selects the next eligible token and re-encrypts the updated context. Results and optional Float64 comparisons are printed locally. The ordinary Autonomous Mode command reports preparation status.

For the explicit public-trivial diagnostic, the existing Stage 8 binary and native build inputs must be present. The build command links the input guard with the existing TFHE-rs toolchain. It requires no WSL networking or firewall changes.

```powershell
wsl.exe --cd /mnt/d/aevyx-0 -- bash scripts/build_stage09_guard.sh
python -m scripts.aevyx_server --enable-tfhe
```

In the separate trusted-client terminal, run `python -m scripts.aevyx_client diagnose-autonomous`. It uses one frozen public-trivial fixture and returns locally verified output. It makes no intermediate HTTP inference requests. It does not run a private autonomous experiment.

## HTTP v1

| Method and route | Purpose |
| --- | --- |
| `GET /health` | Local liveness |
| `GET /v1/capabilities` | Enabled modes, model and profile identities, limits and verification status |
| `POST /v1/sessions` | Upload public evaluation material with its SHA-256 |
| `GET /v1/sessions/{sid}` | Read session status |
| `DELETE /v1/sessions/{sid}` | Release worker and remove session artifacts |
| `POST /v1/sessions/{sid}/predict` | Submit one CKKS encrypted prediction |
| `POST /v1/sessions/{sid}/generate` | Submit an explicitly enabled TFHE-rs public-trivial generation job |
| `GET /v1/sessions/{sid}/jobs/{jid}` | Poll public job status and telemetry |
| `GET /v1/sessions/{sid}/jobs/{jid}/result` | Download a complete encrypted result |
| `DELETE /v1/sessions/{sid}/jobs/{jid}` | Cancel a queued or running job |

All v1 routes require a local bearer credential. The server checks the credential owner on every session and job route. The trusted CLI supports `job-status SESSION JOB` and `cancel SESSION JOB`.

Uploads use `application/octet-stream`, a bounded `Content-Length` and strict versioned JSON in `X-Aevyx-Metadata`. Session metadata includes the backend, frozen model digest, arithmetic profile, cryptographic session ID and public key digest. Job metadata includes context count and public step budget. Key uploads contain one native archive. Requests use big-endian 64-bit length frames in model order. The CKKS response contains one existing ciphertext envelope. The TFHE response frames encrypted token, active, visibility, EOS and logit files per step, then the encrypted finished flag and original public response metadata. Every artifact name used by the server is derived internally. Neither API filenames nor ZIP or tar extraction are supported.

## Isolation and limits

The defaults are recorded in `configs/stage_09.json`. The server permits one active native job, one outstanding job per session, and at most four sessions with one persistent CKKS worker. It retains up to 16 job records per session. Idle sessions expire after 10 minutes. Successful encrypted results remain available until session deletion or expiration. Cancellation removes staged input and partial output. CKKS cancellation terminates its worker and invalidates the session. The WSL cancellation marker signals the supervisor, which terminates the Rust process group. The native TFHE evaluator uses two threads and a 180-second timeout with the existing resource guards.

The server uses a fresh spool under ignored `runs/stage_09` each start. A graceful shutdown cancels jobs and cleans up the spool. Remove an abandoned spool after confirming its server and worker have exited. The smoke runner puts trusted material in a separate temporary directory with expected outputs never copied to the server spool. File removal is ordinary cleanup. Use a private Windows account and restrict access to the token file and workspace.

The threat model assumes an honest-but-curious evaluator and trusted local OS. API credentials authorize local operations. Context length, job budgets, timing and resource usage are observable. Public-trivial TFHE inputs are intentionally public. The application does not establish malicious-evaluator security, comprehensive timing resistance, audited confidentiality, or hardened tenant isolation. Remote deployment would require TLS, stronger authentication and isolation, quotas, auditing and network controls. This stage uses loopback only.
