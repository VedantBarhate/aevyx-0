"""Client-only autoregression on a persistent encrypted prediction session."""

import hashlib
from collections.abc import Callable
from time import perf_counter

import numpy as np

from aevyx.crypto.diagnostics import errors
from aevyx.crypto.encrypted_model import EncryptedOperationError
from aevyx.crypto.generation_state import GenerationState
from aevyx.crypto.weights import reference
from experiments.crypto.stage5 import greedy


def selector(strategy="greedy", temperature=1.0, top_k=None, top_p=None, seed=42):
    """Use stable greedy decoding or one persistent trusted sampling generator."""
    if strategy == "greedy":
        if temperature != 1 or top_k is not None or top_p is not None:
            raise ValueError("Sampling settings require sample strategy")
        return lambda logits: greedy(logits)[0]
    if strategy != "sample":
        raise ValueError("Unknown decoding strategy")
    import torch
    from aevyx.generation import Decoding, sampling_distribution

    policy = Decoding("sample", temperature, top_k, top_p, seed)
    rng = torch.Generator().manual_seed(seed)

    def sample(logits):
        greedy(logits)
        order, probabilities = sampling_distribution(torch.from_numpy(logits), policy)
        return int(order[torch.multinomial(probabilities, 1, generator=rng)].item())

    return sample


def plaintext(prompt, budget, weights, decoder, choose):
    """Generate an independent original Float64 trajectory."""
    state = GenerationState.start(prompt, budget)
    while state.stop_reason is None:
        state.append(choose(reference(state.embed(weights), decoder)))
    return state


def distance(left, right) -> int:
    """Compute sequence edit distance over tokens or characters."""
    row = list(range(len(right) + 1))
    for i, a in enumerate(left, 1):
        updated = [i]
        for j, b in enumerate(right, 1):
            updated.append(min(row[j] + 1, updated[-1] + 1, row[j - 1] + (a != b)))
        row = updated
    return row[-1]


def trajectory(actual, expected) -> dict:
    """Measure exact agreement and the first divergence separately from logits."""
    prefix = 0
    for a, b in zip(actual.generated, expected.generated):
        if a != b:
            break
        prefix += 1
    exact = actual.generated == expected.generated
    return dict(
        reference=expected.continuation,
        reference_ids=expected.generated,
        exact=exact,
        first_divergence=None if exact else prefix + 1,
        common_prefix=prefix,
        token_distance=distance(actual.generated, expected.generated),
        text_distance=distance(actual.continuation, expected.continuation),
        eos_agreement=(actual.stop_reason == "eos") == (expected.stop_reason == "eos"),
        stop_agreement=actual.stop_reason == expected.stop_reason,
    )


def generate(
    state: GenerationState,
    weights: dict,
    client,
    session,
    *,
    choose: Callable,
    decoder: dict | None = None,
    expected=None,
    emit: Callable | None = None,
    progress: Callable | None = None,
    cancelled: Callable = lambda: False,
) -> dict:
    """Renew carriers each step and keep partial output on interruption."""
    start = perf_counter()
    rows = []
    attempts = 0
    first = None
    failure = None
    previous_hashes = set()
    while state.stop_reason is None:
        if cancelled():
            state.stop_reason = "cancelled"
            break
        began = perf_counter()
        ids = state.context
        attempted = False
        phase = "preparation"
        try:
            if progress is not None:
                progress(len(rows), state.budget, len(ids), began - start)
            x = state.embed(weights)
            embedded = perf_counter()
            carriers = np.zeros((len(x), 32))
            carriers[:, :8] = x
            carriers[:, 8] = 1
            packed = perf_counter()
            packets = []
            timing = []
            for carrier in carriers:
                detail = {}
                packets.append(client.encrypt(carrier, timing=detail))
                timing.append(detail)
            ready = perf_counter()
            hashes = {hashlib.sha256(packet.data).digest() for packet in packets}
            fresh_distinct = not previous_hashes & hashes and len(hashes) == len(
                packets
            )
            previous_hashes = hashes
            attempts += 1
            attempted = True
            phase = "protocol"
            response, trace = session.forward_last_encrypted(packets)
            evaluated = perf_counter()
            if response.length != 32:
                raise ValueError("Unexpected returned logit width")
            phase = "output"
            decrypt_timing = {}
            logits = client.decrypt(response, timing=decrypt_timing)
            decrypted = perf_counter()
            encrypted_greedy, margin = greedy(logits)
            token = choose(logits)
            selected = perf_counter()
            verification = None
            if decoder is not None:
                original = reference(x, decoder)
                reference_token, reference_margin = greedy(original)
                err = errors(logits, original)
                verification = dict(
                    errors=err,
                    original=reference_token,
                    encrypted=encrypted_greedy,
                    agree=reference_token == encrypted_greedy,
                    margin=reference_margin,
                    sufficient=reference_margin > 2 * err["max"],
                    candidate_errors=[
                        float(logits[i] - original[i])
                        for i in (reference_token, encrypted_greedy)
                    ],
                )
                if reference_token != encrypted_greedy:
                    verification["context_ids"] = ids
            phase = "output"
            before_emit = perf_counter()
            visible = state.append(token)
            accepted = perf_counter()
            if visible and first is None:
                first = accepted - start
            rows.append(
                dict(
                    context=len(ids),
                    token=token,
                    seconds=accepted - began,
                    embedding_seconds=embedded - began,
                    packing_seconds=packed - embedded,
                    encryption_seconds=sum(t["encrypt"] for t in timing),
                    serialization_seconds=sum(t["serialize"] for t in timing),
                    evaluator_seconds=evaluated - ready,
                    decryption=decrypt_timing,
                    decrypt_total_seconds=decrypted - evaluated,
                    selection_seconds=selected - decrypted,
                    history_update_seconds=accepted - before_emit,
                    input_bytes=sum(len(p.data) for p in packets),
                    output_bytes=len(response.data),
                    fresh_distinct=fresh_distinct,
                    verification=verification,
                    margin=margin,
                    logits_min=float(logits.min()),
                    logits_max=float(logits.max()),
                    start_indices=[
                        op["chain_index"] for op in trace if op["operation"] == "load"
                    ],
                    end_index=next(
                        (
                            op["chain_index"]
                            for op in reversed(trace)
                            if "chain_index" in op
                        ),
                        None,
                    ),
                    trace=trace,
                )
            )
            if visible and emit is not None:
                emit(visible)
            rows[-1]["emission_seconds"] = perf_counter() - accepted
            del packets, response
        except (
            KeyboardInterrupt,
            TimeoutError,
            MemoryError,
            EncryptedOperationError,
            EOFError,
            OSError,
            ValueError,
            RuntimeError,
        ) as exc:
            if isinstance(exc, KeyboardInterrupt):
                reason = "cancelled"
            elif isinstance(exc, TimeoutError):
                reason = "timeout"
            elif isinstance(exc, MemoryError):
                reason = "resource_limit"
            elif isinstance(exc, ValueError):
                reason = "invalid_output" if phase == "output" else "protocol_error"
            else:
                reason = "evaluator_failure"
            state.stop_reason = reason
            # Error text can contain unchecked data from the peer.
            failure = dict(
                type=type(exc).__name__, phase=phase, request_started=attempted
            )
            break
    return dict(
        prompt=state.prompt,
        continuation=state.continuation,
        generated=state.generated,
        tokens=len(state.generated),
        visible=len(state.continuation),
        stop_reason=state.stop_reason,
        complete=state.stop_reason in {"eos", "max_tokens"},
        attempts=attempts,
        successes=len(rows),
        failures=attempts - len(rows),
        failure=failure,
        warm_seconds=perf_counter() - start,
        first_character_seconds=first,
        steps=rows,
        trajectory=trajectory(state, expected) if expected is not None else None,
    )
