# Autonomous generation security boundary

Trusted setup and trusted verification are separate invocations. The evaluator accepts only versioned request metadata, the public model, a compressed server key and the expected set of encrypted token-only coordinates. Missing or unexpected names and non-regular entries are rejected. The public request identifies the session and bounds context length and step count. The Python supervisor checks the frozen model hash before forwarding the archive.

The worker serializes encrypted slots, a final finished flag and diagnostic logits. Trusted verification decrypts them only after the complete worker exits. On timeout, the supervisor stops the worker, retains partial encrypted outputs and removes the temporary private key. The retained output then serves as non-resumable evidence. The threat model is an honest-but-curious local evaluator with no cryptographic or OS isolation certification.

The separate-process public-trivial protocol check passed both the valid request and a negative archive test with a dummy client-key filename. The trial used a single server-key restore and verified the complete encrypted response after exit. Private multi-token evaluator verification is deferred to Stage 10.
