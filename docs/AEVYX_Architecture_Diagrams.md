# Aevyx architecture diagrams

The private evidence applies to the Stage 7.6 single-token witness and client-assisted CKKS. Autonomous feedback and sliding are verified with public-trivial ciphertexts.

## Original research objective

```mermaid
flowchart LR
    P[Private prompt] --> C[Trusted encryption]
    C --> I[Encrypted transformer]
    I --> S[Encrypted selection]
    S --> U[Encrypted embedding and context update]
    U --> I
    S --> D[Final trusted decode]
    D --> V[Private multi-token validation deferred]
```

## Frozen transformer

```mermaid
flowchart LR
    E[Token plus learned position] --> Q[Final query and all keys and values]
    Q --> A[Scaled unnormalized causal attention]
    A --> H[Output affine plus residual]
    H --> F[Feed-forward with quadratic activation]
    F --> R[Second residual and vocabulary head]
```

## Client-assisted CKKS

```mermaid
flowchart LR
    C[Trusted window and encryption] --> W[Public CKKS evaluator]
    W --> L[Encrypted final logits]
    L --> T[Trusted decrypt and greedy selection]
    T --> C
```

## Private integrated TFHE-rs

```mermaid
flowchart LR
    X[Private Q16 rows] --> T[Radix transformer]
    T --> S[Stable encrypted tournament]
    S --> O[Encrypted token and one-hot and EOS]
    O --> E[Encrypted embedding and position]
    E --> Q[Encrypted reuse query verified at context 1]
```

## Autonomous generation loop

```mermaid
flowchart LR
    K[One public key restore] --> P[Position encrypted rows]
    P --> M[Forward and encrypted selection]
    M --> E[Gather embedding and mask EOS]
    E --> B{Public budget remains}
    B -->|Yes| P
    B -->|No| F[Encrypted sequence for trusted decode]
```

## Context growth and sliding

```mermaid
flowchart LR
    A[Token-only rows] --> B{Window length below 16}
    B -->|Yes| C[Append encrypted row]
    B -->|No| D[Drop oldest and append encrypted row]
    C --> E[Reassign learned positions]
    D --> E
```

## Client/server trust boundary

```mermaid
flowchart LR
    subgraph Trusted
    P[Prompt and secret key] --> C[Encryption and final decryption]
    end
    subgraph Evaluation
    A[Authenticated local API] --> W[Public-only evaluator]
    end
    C -->|Ciphertext and public material| A
    A -->|Encrypted result| C
```

## Backend research evolution

```mermaid
flowchart LR
    A[Plaintext polynomial model] --> C[TenSEAL approximate inference]
    C --> S[OpenFHE switching probes]
    S --> B[Exact Boolean selector]
    B --> Q[Boolean Q16 schedule]
    Q --> R[TFHE-rs radix integration]
```

## Final verification status

```mermaid
flowchart LR
    A[Stage 7 Level 5 private short context] --> C[Stage 8 Level 3 public-trivial autonomy]
    C --> D[Stage 9 Level 5 local application]
    D --> E[Stage 10 research release preparation]
    E --> F[Private autonomous multi-token and context 16 deferred]
```

