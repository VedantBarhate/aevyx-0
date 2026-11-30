import pytest
import torch

from aevyx.activations import polynomial_activation


@pytest.mark.parametrize("dtype", [torch.float32, torch.float64])
def test_polynomial(dtype):
    x = torch.tensor([[-2, -1, 0, 1, 2]], dtype=dtype, requires_grad=True)
    result = polynomial_activation(x)
    torch.testing.assert_close(result, x.new_tensor([[-1.5, -.875, 0, 1.125, 2.5]]))
    result.sum().backward()
    torch.testing.assert_close(x.grad, x.new_tensor([[.5, .75, 1, 1.25, 1.5]]))
    torch.testing.assert_close(polynomial_activation(x, 0.0), x)
