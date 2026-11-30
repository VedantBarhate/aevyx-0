# Initial threat model

Assume an honest-but-curious inference server follows the future protocol while trying to infer as much as possible from the information it observes. The client will hold the secret decryption key and decrypt its output locally. The server must never receive plaintext prompts, plaintext token IDs, plaintext embeddings, plaintext intermediate activations, plaintext generated output, or the client's secret decryption keys.

Network metadata and request timing may expose patterns even when payloads are encrypted. Malicious server behavior, compromised clients, and implementation or hardware side channels require separate threat models and controls. Stage 1 establishes these design objectives. Production-grade cryptographic security and any future protocol guarantees require implementation and evaluation.
