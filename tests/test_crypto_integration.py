"""Native CKKS integration. Run the crypto demo when backend presence is required."""
import io
from dataclasses import replace

import numpy as np
import pytest

from aevyx.crypto.client import Client
from aevyx.crypto.config import load_profiles
from aevyx.crypto.diagnostics import cipher_metadata
from aevyx.crypto.encrypted_ops import apply
from aevyx.crypto.evaluator import Evaluator
from aevyx.crypto.serialization import Packet
from experiments.crypto.process_isolation import frames, read_frames, remote_operation

pytestmark = pytest.mark.crypto


@pytest.fixture(scope="module")
def pair():
    pytest.importorskip("tenseal")
    profile = load_profiles()["basic"]
    client = Client(profile)
    return client, Evaluator(profile, client.session, client.export_public())


def test_key_boundary_and_randomness(pair):
    client, evaluator = pair
    assert client.context.has_secret_key()
    assert not evaluator.context.has_secret_key()
    assert evaluator.context.has_galois_keys() and evaluator.context.has_relin_keys()
    assert not hasattr(evaluator, "decrypt")
    one = client.encrypt([-.5, 1.])
    two = client.encrypt([-.5, 1.])
    assert len(one.data) > 0 and one.data != two.data
    vector = evaluator.load(Packet.decode(one.encode()))
    with pytest.raises((ValueError, RuntimeError)):
        vector.decrypt()
    with pytest.raises(ValueError, match="session"):
        evaluator.load(replace(one, session="wrong"))
    with pytest.raises(ValueError, match="length"):
        evaluator.load(replace(one, length=1))
    with pytest.raises(ValueError, match="public-only"):
        Evaluator(client.profile, client.session, client.context.serialize(save_secret_key=True))
    np.testing.assert_allclose(client.decrypt(evaluator.export(vector)), [-.5, 1.], atol=1e-6)


@pytest.mark.parametrize("name", ["add", "subtract", "multiply", "square", "add_plain", "mul_plain"])
def test_arithmetic(pair, name):
    client, evaluator = pair
    a = np.array([2., -3., 4., .5])
    b = np.array([1.5, 2., -1., 4.])
    x = evaluator.load(client.encrypt(a))
    y = evaluator.load(client.encrypt(b))
    arguments = dict(add=y, subtract=y, multiply=y, square=None, add_plain=b, mul_plain=b)
    expected = dict(add=a+b, subtract=a-b, multiply=a*b, square=a*a, add_plain=a+b, mul_plain=a*b)
    result = apply(name, x, arguments[name])
    np.testing.assert_allclose(client.decrypt(evaluator.export(result)), expected[name], atol=1e-4)
    consumed = cipher_metadata(x)["moduli"] - cipher_metadata(result)["moduli"]
    assert consumed == int(name in {"multiply", "square", "mul_plain"})


def test_linear_orientation_and_shape(pair):
    client, evaluator = pair
    a = np.array([-1.5, 2.])
    w = np.array([[1., -2.], [0., 3.], [-2., 1.]])
    b = np.array([.5, -.5, 1.])
    x = evaluator.load(client.encrypt(a))
    y = evaluator.load(client.encrypt([2., 1.]))
    actual = client.decrypt(evaluator.export(apply("affine", x, (w.T, b))))
    np.testing.assert_allclose(actual, a@w.T+b, atol=1e-4)
    np.testing.assert_allclose(client.decrypt(evaluator.export(apply("dot", x, y))), [-1.], atol=1e-4)
    with pytest.raises(ValueError, match="Matrix"):
        apply("matrix", x, w)
    with pytest.raises(ValueError, match="finite"):
        client.encrypt([float("inf")])


@pytest.mark.parametrize("strategy", ["polynomial", "factored"])
def test_polynomial(pair, strategy):
    client, evaluator = pair
    values = np.array([-12., -8., -4., -2., -1., 0., 1., 2., 4., 8., 12.])
    original = evaluator.load(client.encrypt(values))
    output = evaluator.export(apply(strategy, original))
    np.testing.assert_allclose(client.decrypt(output), values+.125*values**2, atol=1e-4)


def test_process_isolation(pair):
    client, _ = pair
    values = np.array([-.5, 2., 5.])
    packet, metadata = remote_operation(client.export_public(), client.encrypt(values), "square")
    assert metadata["has_secret_key"] is False
    assert metadata["request_fields"] == ["operation"]
    assert metadata["received_frames"] == ["operation", "public_context", "ciphertext"]
    np.testing.assert_allclose(client.decrypt(packet), values**2, atol=1e-4)
    assert read_frames(io.BytesIO(frames(b"a", b"b")), 2) == [b"a", b"b"]
    with pytest.raises(ValueError, match="Unexpected"):
        read_frames(io.BytesIO(frames(b"a", b"b")), 1)
