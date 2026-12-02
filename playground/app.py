"""AEVYX Playground Streamlit entry point."""

from concurrent.futures import CancelledError, ThreadPoolExecutor
from queue import Empty, SimpleQueue
from threading import BoundedSemaphore, Event

import pandas as pd
import streamlit as st

from aevyx.tokenizer import CharacterTokenizer
from playground.history import REPLAYS, TABLES, replay, table
from playground.inference import LIMITS, MODES, URL, export, prompt_details, run
from playground.model_loader import CHECKPOINT, load_model

PAGES = ("Playground", "Computation Inspector", "Model Architecture", "Benchmarks", "Research Status")
ACCENTS = {"plaintext": "blue", "ckks": "green", "tfhe": "orange"}
TOKENIZER = CharacterTokenizer()


@st.cache_resource
def frozen_model(file_revision):
    return load_model()


@st.cache_resource
def executor():
    return ThreadPoolExecutor(max_workers=1, thread_name_prefix="trusted-playground"), BoundedSemaphore(1)


def token_label(token):
    return f"{token:02} · {TOKENIZER.decode([token], skip_special_tokens=False)!r}"


def reset():
    for key in ("result", "run_error", "latest_progress"):
        st.session_state.pop(key, None)
    defaults = {"prompt": "the cat", "mode": "plaintext", "budget_plaintext": 20,
                "budget_ckks": 1, "budget_tfhe": 2, "verify": False,
                "diagnostic": False, "export_text": False}
    for key, value in defaults.items():
        if key in st.session_state:
            st.session_state[key] = value


def playground(loaded, task):
    info = loaded[1] if loaded else None
    cols = st.columns(3)
    cols[0].metric("Frozen model", "Aevyx-0R")
    cols[1].metric("Parameters", f"{info['parameters']:,}" if info else "Unavailable")
    cols[2].metric("Checkpoint", "SHA-256 verified" if info else "Unavailable")
    with st.container(border=True):
        mode = st.radio("Execution mode", list(MODES), format_func=MODES.get, horizontal=True,
                        disabled=task is not None, key="mode")
        diagnostic = False
        if mode != "plaintext":
            st.caption(f"Evaluation API · {URL} · authentication from the local Stage 9 token file")
        if mode == "tfhe":
            st.warning("Experimental. Preparation performs no native evaluation. The explicitly selected diagnostic uses the public-trivial two-step fixture.")
            diagnostic = st.checkbox("Run the public-trivial diagnostic", key="diagnostic",
                                     disabled=task is not None)
        prompt = st.text_area("Prompt", "the cat", key="prompt", max_chars=4096,
                              disabled=task is not None or diagnostic)
        if diagnostic:
            prompt = ""
            st.caption("Diagnostic input · frozen BOS-only fixture")
        defaults = {"plaintext": 20, "ckks": 1, "tfhe": 2}
        cols = st.columns([1, 2])
        budget = int(cols[0].number_input("New-token budget", min_value=1, max_value=LIMITS[mode],
                                         value=defaults[mode], key=f"budget_{mode}",
                                         disabled=task is not None or diagnostic))
        verify = cols[1].checkbox("Compare with the trusted reference", key="verify",
                                  disabled=mode == "plaintext" or diagnostic or task is not None)
        if diagnostic:
            budget = 2
        details = None
        try:
            details = prompt_details(prompt)
        except ValueError as exc:
            st.warning(str(exc))
        if details and details["truncated"]:
            st.warning(f"Rolling context drops {details['truncated']} initial token(s). Retained positions restart at zero.")
        if details:
            with st.expander("Tokenizer and retained context"):
                st.json({key: value for key, value in details.items() if key != "seconds"})
        buttons = st.columns([1, 1, 1])
        if buttons[0].button("Generate" if mode != "tfhe" or diagnostic else "Prepare",
                             type="primary", disabled=not loaded or not details or task is not None):
            pool, slot = executor()
            if slot.acquire(blocking=False):
                cancel = Event()
                messages = SimpleQueue()
                try:
                    future = pool.submit(run, mode, prompt, budget, loaded=loaded, verify=verify,
                                         diagnostic=diagnostic, progress=messages.put,
                                         cancelled=cancel.is_set)
                except BaseException:
                    slot.release()
                    raise
                future.add_done_callback(lambda _: slot.release())
                for key in ("result", "run_error", "latest_progress"):
                    st.session_state.pop(key, None)
                st.session_state.task = (future, cancel, messages)
                st.rerun()
            else:
                st.info("Another Playground run is active. Wait for it to finish before submitting.")
        buttons[1].button("Clear", disabled=task is not None, on_click=reset)
    result = st.session_state.get("result")
    if result:
        with st.container(border=True):
            if (mode, prompt, budget, diagnostic, verify) != (
                result["mode"], result["prompt"], result["budget"],
                "diagnostic" in result, result["reference_requested"],
            ):
                st.info("Previous run. The current settings have not been submitted.")
            st.badge(result["classification"], color=ACCENTS[result["mode"]])
            st.caption(result["verification_scope"])
            if "continuation" in result:
                st.code(result["continuation"], language=None, wrap_lines=True)
                with st.expander("Normalized prompt and continuation"):
                    st.text(result["input"]["normalized"] + result["continuation"])
                if result.get("stop_reason"):
                    st.write("Stop reason", result["stop_reason"])
            elif "trusted_reference" in result:
                st.write("Trusted reference", result["trusted_reference"])
            else:
                st.write("Prepared Q16 context rows", len(result["q16_rows"]))
            metrics = result["metrics"]
            cols = st.columns(3)
            cols[0].metric("Elapsed", f"{metrics['total_seconds']:.3f} s")
            cols[1].metric("Completed tokens", metrics["completed_tokens"])
            cols[2].metric("Tokens/s", f"{metrics['tokens_per_second']:.2f}"
                           if "tokens_per_second" in metrics else "—")
            if "token_ids" in result:
                with st.expander("Generated token IDs"):
                    st.write(result["token_ids"])
            include = st.checkbox("Include prompt, continuation and private token IDs", key="export_text")
            st.download_button("Export run summary", export(result, include_text=include),
                               file_name="aevyx-run.json", mime="application/json")


@st.fragment(run_every=0.5)
def observe_task():
    task = st.session_state.get("task")
    if task is None:
        return
    future, cancel, messages = task
    while True:
        try:
            st.session_state.latest_progress = messages.get_nowait()
        except Empty:
            break
    if future.done():
        try:
            st.session_state.result = future.result()
        except (CancelledError, InterruptedError):
            st.session_state.run_error = "Cancelled by the trusted client."
        except (ValueError, RuntimeError, OSError) as exc:
            st.session_state.run_error = str(exc)
        except Exception:
            st.session_state.run_error = "The backend failed. Check the local evaluation service and artifact configuration."
        del st.session_state.task
        st.rerun()
    if cancel.is_set():
        st.info("Cancellation requested. Waiting for the current operation to finish or the evaluator to stop.")
    else:
        st.info("Waiting for the local operation. Evaluator progress appears after submission.")
        if st.button("Cancel run"):
            cancel.set()
            future.cancel()
    public = st.session_state.get("latest_progress")
    if public:
        st.write(public)


def inspector(result):
    if not result:
        st.info("Run an inference or prepare a context to inspect it here.")
        return
    st.badge(result["classification"], color=ACCENTS[result["mode"]])
    stages = result["steps"]
    step = (st.selectbox("Prediction", range(len(stages)), format_func=lambda i: f"Step {i + 1}")
            if stages else None)
    data = stages[step] if step is not None else {}
    receipt = data.get("receipt", {})
    left, right = st.columns(2)
    with left:
        st.subheader("Trusted client")
        st.code(result["prompt"], language=None)
        st.write("Tokenized input", result["input"]["ids"])
        st.write("Current context", data.get("context", result["input"]["retained"]))
        if "embeddings" in data or "q16_rows" in result:
            with st.expander("Context embeddings"):
                st.dataframe(data.get("embeddings", result.get("q16_rows")))
        if "token_ids" in result:
            st.write("Selected token IDs", result["token_ids"])
        if "continuation" in result:
            st.write("Continuation", result["continuation"])
        if receipt:
            st.caption("Secret key stays with trusted setup and decryption. Only public evaluation material crosses the API boundary.")
    with right:
        st.subheader("Evaluation server")
        if receipt:
            st.json({"backend": MODES[result["mode"]], "context_rows": len(data["context"]),
                     "public_job_steps": receipt.get("steps"), "request_id": receipt.get("job"),
                     "status": receipt.get("status"), "request_bytes": receipt.get("input_bytes"),
                     "response_bytes": receipt.get("output_bytes")})
            st.write("Input embedding ciphertext", data["request_ciphertext"],
                     f"{data['request_ciphertexts']} input ciphertexts")
            output_kind = "Selected token" if result["mode"] == "tfhe" else "Output logits"
            st.write(f"{output_kind} ciphertext", data["response_ciphertext"])
        else:
            st.caption("No evaluator request for this operation.")
    st.subheader("Operation timeline")
    rows = [("Trusted tokenization", result["metrics"]["tokenization_seconds"])]
    if "timing" in data:
        rows.extend((label, data["timing"][key]) for key, label in (
            ("embedding", "Positioned embeddings"), ("forward", "Plaintext forward"),
            ("selection", "Eligible token selection")))
        rows.append(("Frozen model load and identity check (may be cached)",
                     result["metrics"]["model_load_seconds"]))
    if receipt:
        setup = result["metrics"].get("key_setup_seconds")
        if setup:
            rows.append(("Trusted key preparation", sum(setup.values())))
        for key, label in (("key_export_seconds", "Public key export"),
                           ("http_session_seconds", "HTTP session initialization")):
            if key in result["metrics"]:
                rows.append((label, result["metrics"][key]))
        if "encryption" in receipt:
            rows.append(("Client input encryption and serialization",
                         sum(t["encrypt"] + t["serialize"] for t in receipt["encryption"])))
        rows.extend((label, receipt[key]) for key, label in (
            ("http_submit_seconds", "HTTP request"), ("seconds", "Evaluator job"),
            ("http_download_seconds", "HTTP response")) if key in receipt)
        if "decryption" in receipt:
            rows.append(("Trusted result load and decryption", sum(receipt["decryption"].values())))
        if result["mode"] == "tfhe":
            rows.append(("Trusted public-trivial setup", result["diagnostic"]["setup"]["seconds"]))
            rows.extend((f"Native integrated step {i}", elapsed)
                        for i, elapsed in enumerate(result["diagnostic"]["native"]["step_seconds"], 1))
    st.dataframe([{"Operation": label, "Seconds": value} for label, value in rows], hide_index=True)
    if receipt.get("metrics"):
        with st.expander("Public evaluator resource measurements"):
            st.json(receipt["metrics"])
    if "sampled_trusted_process_rss_bytes" in result["metrics"]:
        st.caption(f"Peak sampled trusted process RSS · {result['metrics']['sampled_trusted_process_rss_bytes'] / 1024**2:.1f} MiB")
    if "logits" in data:
        st.subheader("Vocabulary logits")
        full = st.toggle("Show all vocabulary entries", value=False)
        logits = data["logits"]
        eligible = [i for i in range(len(logits)) if i != TOKENIZER.bos_id]
        ids = list(range(len(logits))) if full else sorted(eligible, key=lambda i: (-logits[i], i))[:5]
        measured = "Plaintext logit" if result["mode"] == "plaintext" else "Decrypted CKKS logit"
        chart = pd.DataFrame({measured: [logits[i] for i in ids]}, index=[token_label(i) for i in ids])
        if "reference_logits" in data:
            chart["Same-history Float64"] = [data["reference_logits"][i] for i in ids]
        st.bar_chart(chart)
        st.caption(f"Selected {token_label(data['token'])}. BOS {TOKENIZER.bos_id} is excluded from selection. EOS {TOKENIZER.eos_id} is eligible.")
        if "comparison" in data:
            st.dataframe(chart.assign(**{"Absolute difference":
                         (chart[measured] - chart["Same-history Float64"]).abs()}))
            st.write(data["comparison"])
    elif result["mode"] == "tfhe":
        st.caption("Individual logit values are unavailable here. The native diagnostic only reports trusted final verification.")


def architecture(loaded):
    if not loaded:
        return
    info = loaded[1]
    st.write("Character tokenizer → token and position embeddings → Q/K/V → causal attention → output projection and residual → feed-forward expansion → quadratic activation → contraction and residual → vocabulary head → eligible token selection")
    st.dataframe([{"Tensor": name, **spec} for name, spec in info["tensors"].items()], hide_index=True)
    with st.expander("Architecture and equations", expanded=True):
        st.json(info["architecture"])
        st.latex(r"s=Kq^	op/sqrt{8},quad a=s^	op V/16,quad f(z)=z+z^2/8")
        st.caption("The fixed divisor and polynomial avoid input-dependent normalization and support homomorphic arithmetic. Both residual connections remain. The single-block last query uses all retained keys and values.")


def main():
    st.set_page_config(page_title="AEVYX Playground", layout="wide")
    st.title("AEVYX Playground")
    st.caption("Encrypted transformer research · Trusted local interface")
    page = st.sidebar.radio("Sections", PAGES)
    try:
        stat = CHECKPOINT.stat() if CHECKPOINT.is_file() else None
        loaded = frozen_model((stat.st_size, stat.st_mtime_ns) if stat else None)
    except (ValueError, OSError) as exc:
        loaded = None
        st.error(str(exc))
    if st.session_state.get("task"):
        observe_task()
    if st.session_state.get("run_error"):
        st.error(st.session_state.run_error)
    if page == "Playground":
        playground(loaded, st.session_state.get("task"))
    elif page == "Computation Inspector":
        inspector(st.session_state.get("result"))
    elif page == "Model Architecture":
        architecture(loaded)
    elif page == "Benchmarks":
        st.subheader("Archived benchmark evidence")
        name = st.selectbox("Benchmark table", list(TABLES))
        st.dataframe(table(name), hide_index=True)
        with st.expander("Recorded experiment replay"):
            st.caption("Recorded historical experiment — not live inference")
            evidence = replay(st.selectbox("Experiment", list(REPLAYS)))
            st.markdown(evidence) if isinstance(evidence, str) else st.json(evidence)
    else:
        st.subheader("Research verification")
        st.table({"Stage": ["7", "8", "9", "10"], "Level": [5, 3, 5, 4],
                  "Scope": ["Genuine private short-context inference", "Public-trivial autonomous circuit",
                            "Local application integration", "Research release preparation"]})
        st.write("Deferred: private multi-token and context-16 TFHE-rs, broader native fixtures, long sequences, independent security review and a fresh Rust rebuild.")
        st.write("Historical timing: 51m 54s measured private single-token prediction, approximately 1h 55m estimated private two-token run, and 3.61h projected context-16 forward evaluation.")
        st.write("No tracked project license. Redistribution of the frozen checkpoint requires an authorized source.")


if __name__ == "__main__":
    main()
