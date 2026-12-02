# Deferred validation register

Every item below remains deferred. The optional private replay commands require fresh approval. [Reproducibility](REPRODUCIBILITY.md).

| Item | Purpose and prerequisite | Required experiment and acceptance | Cost and reason for deferral |
| --- | --- | --- | --- |
| Private two-token autonomy | Verify the original end-to-end objective. Stage 7.6 private token and Stage 8 public-trivial loop. | Run the frozen BOS fixture for two steps in one session. Exact IDs 19 and 7 and Q16 logits, zero intermediate calls and decryptions. | Estimate 1 h 55 min, prior cap 3 h. Private replay exceeds Stage 10 budget. |
| Private full-context inference | Verify 16 encrypted rows. Stage 7.6 short private and public-trivial context 16. | Run the frozen 16-row fixture. Exactly match all Q16 logits, selection, embedding and reuse. | 3.61 h forward projection plus integration. Private replay exceeds Stage 10 budget. |
| Broader numerical fixtures | Estimate native error and agreement across inputs. 47 selection fixtures and 31 natural simulations. | Run preregistered native contexts, ties and margins. Report denominators, errors and disagreement by profile. | Multiple CPU hours likely, measure per context. Native sample is costly. |
| Private EOS path | Verify encrypted EOS masking on private input. Public-trivial EOS and private non-EOS integrated witness. | Run a frozen private EOS fixture with a subsequent masked slot. Verify encrypted EOS and suppressed visibility after EOS. | Multiple private radix steps. Private multi-step verification pending. |
| Private sliding-window generation | Verify position correction across rollover. Public-trivial sliding schedule. | Start at a full private window and generate across a slide. Exact integer state and visible tokens across rollover. | Multiple near-full private steps. Full private context prerequisite pending. |
| Long sequences | Characterize stability over many steps. Public-trivial runs up to three steps. | Run fixed budgets across EOS and slides. Exact final output and resource/timeout record. | Substantial CPU time and ciphertext I/O. Short private verification first. |
| Performance optimization | Reduce native evaluation cost. Boolean and radix component projections plus one measured integration. | Profile guarded identical native workloads before and after a candidate change. Measure time and memory at equal parameters and numerical correctness. | Dedicated benchmark budget. Outside final consolidation. |
| Independent cryptographic assessment | Validate claims beyond the source review. Documented profiles and honest-but-curious boundary. | Commission independent scheme, parameter and implementation review. Publish findings and remediations with scope. | Specialist time. Independent review not commissioned. |
| Remote deployment | Evaluate hardened network and host isolation. Authenticated local loopback prototype. | Test TLS, identity, quotas, abuse controls and isolation on an approved host. Independent tests of isolation, transport and resource policy. | Infrastructure and security review. Local scope and approval required. |
| Larger model feasibility | Understand scaling to deeper and wider architectures. One-block 1240-parameter model. | Analyze growth then run bounded public and private components. Document depth, bounds, memory, latency and measured correctness. | Unknown, likely materially larger. New architecture outside Stage 10. |

[Machine-readable register](../results/stage_10/deferred_experiments.json).
