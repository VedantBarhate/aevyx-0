import math

import pytest
import torch

from aevyx.attention import CausalAttention


def test_attention_reference():
    attention = CausalAttention(2, 4).double()
    with torch.no_grad():
        for module in (attention.query, attention.key, attention.value, attention.output):
            module.weight.copy_(torch.eye(2))
            module.bias.zero_()
    x = torch.tensor([[[1., 2.], [3., 4.]]], dtype=torch.float64)
    expected = torch.tensor([[[5., 10.], [86., 122.]]], dtype=torch.float64) / (4 * math.sqrt(2))
    torch.testing.assert_close(attention(x), expected, rtol=0, atol=1e-14)
    torch.testing.assert_close(attention(x, last=True), expected[:, -1:], rtol=0, atol=1e-14)
    assert attention.mask.tolist() == [[1, 0, 0, 0], [1, 1, 0, 0], [1, 1, 1, 0], [1, 1, 1, 1]]
    modified = x.clone()
    modified[:, 1] *= 7
    torch.testing.assert_close(attention(modified)[:, 0], attention(x)[:, 0], rtol=0, atol=0)


@pytest.mark.parametrize("length", [1, 7, 16])
def test_finite_shapes(length):
    values = CausalAttention(8, 16)(torch.rand(2, length, 8))
    assert values.shape == (2, length, 8)
    assert values.isfinite().all()


@pytest.mark.parametrize("shape", [(4, 8), (0, 2, 8), (1, 2, 7), (1, 0, 8), (1, 17, 8)])
def test_invalid_shapes(shape):
    with pytest.raises(ValueError, match="shaped|length"):
        CausalAttention(8, 16)(torch.zeros(shape))
