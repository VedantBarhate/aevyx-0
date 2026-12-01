"""Independent math and protocol checks for the Stage 5 path."""

import io

import numpy as np
import pytest

from aevyx.crypto.protocol import MAX_PACKET, identity, read, read_json, write_json
from aevyx.crypto.weights import (
    SHAPES,
    derive,
    embeddings,
    export,
    load_bundle,
    reference,
)
from experiments.crypto.compare_graphs import group
from experiments.crypto.stage5 import greedy, profiles


@pytest.fixture(scope="module")
def weights(tmp_path_factory):
    path = tmp_path_factory.mktemp("weights")
    manifest = export(path)
    return (
        path,
        manifest,
        {name: load_bundle(name, path) for name in ("client", "original", "evaluator")},
    )


def test_weight_export_and_identity(weights):
    path, manifest, bundles = weights
    assert len(manifest["checkpoint"]) == 64
    assert {name: array.shape for name, array in bundles["original"].items()} == SHAPES
    for key, value in derive(bundles["original"]).items():
        np.testing.assert_array_equal(value, bundles["evaluator"][key])
    with pytest.raises(ValueError, match="identity"):
        load_bundle("evaluator", path, identity="0" * 64)


def test_float64_reference_across_all_contexts(weights):
    _, _, bundles = weights
    rng = np.random.default_rng(32)
    for n in range(1, 17):
        x = rng.uniform(-5, 5, size=(n, 8))
        np.testing.assert_allclose(
            reference(x, bundles["original"]),
            reference(x, bundles["evaluator"], optimized=True),
            atol=1e-9,
            rtol=1e-9,
        )
    assert embeddings("", bundles["client"]).shape == (1, 8)
    assert embeddings("a" * 50, bundles["client"]).shape == (16, 8)
    with pytest.raises(ValueError, match="shape"):
        reference(np.zeros((17, 8)), bundles["original"])


def test_protocol_frames_and_allowed_margin():
    f = io.BytesIO()
    write_json(f, {"request": "abc"})
    f.seek(0)
    with pytest.raises(ValueError, match="fields"):
        read_json(f, {"request", "context"})
    with pytest.raises(ValueError, match="frame"):
        read(io.BytesIO((MAX_PACKET + 1).to_bytes(8, "big")), MAX_PACKET)
    assert not identity("G" * 32, 32)
    logits = np.zeros(32)
    logits[[1, 30, 31]] = [1, 99, 3]
    assert greedy(logits) == (31, 2.0)
    assert sum(profiles()["extended_precision"].modulus) == 432


def test_agreement_keeps_failed_requests_in_denominator():
    trial = dict(
        agree=True,
        margin=0.01,
        sufficient_margin=True,
        errors=dict(mean=0.001, max=0.002, rmse=0.0015, nonfinite=0),
    )
    result = group([dict(status="ok", predictions=[trial]), dict(status="failed")])
    assert result["attempted"] == 2 and result["failed"] == 1
    assert result["greedy_agreement"] == 1 and result["end_to_end"] == 0.5


@pytest.mark.crypto
def test_complete_native_trace(weights):
    pytest.importorskip("tenseal")
    from aevyx.crypto.client import Client
    from aevyx.crypto.encrypted_model import EncryptedAevyxModel
    from aevyx.crypto.evaluator import Evaluator
    from experiments.crypto.stage5 import prediction

    _, _, bundles = weights
    client = Client(profiles()["extended_precision"])
    evaluator = Evaluator(client.profile, client.session, client.export_public())
    assert not evaluator.context.has_secret_key()
    model = EncryptedAevyxModel(evaluator, bundles["evaluator"])
    with pytest.raises(ValueError, match="width 32"):
        model.forward_last_encrypted([client.encrypt(np.zeros(8))])
    x = embeddings("", bundles["client"])
    trial = prediction(model, client, x, reference(x, bundles["original"]))
    assert trial["errors"]["count"] == 32 and not trial["errors"]["nonfinite"]
    assert trial["errors"]["max"] <= 0.01 and trial["agree"]
    nodes = {row["operation"]: row for row in trial["trace"]}
    assert nodes["load"]["chain_index"] - nodes["bias"]["chain_index"] == 8
