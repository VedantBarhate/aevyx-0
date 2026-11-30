"""Greedy autoregressive generation for local smoke tests."""
import torch

from aevyx.model import AevyxModel
from aevyx.tokenizer import CharacterTokenizer


@torch.inference_mode()
def generate_text(model: AevyxModel, tokenizer: CharacterTokenizer, prompt: str,
                  max_new_tokens: int) -> str:
    """Return the normalized prompt plus deterministic greedy continuation."""
    if type(max_new_tokens) is not int or max_new_tokens < 0:
        raise ValueError("max_new_tokens must be a nonnegative integer")
    model.eval()
    tokens = tokenizer.encode(prompt, add_bos=True)
    for _ in range(max_new_tokens):
        ids = torch.tensor([tokens[-model.context_length:]], dtype=torch.long, device="cpu")
        logits = model.forward_last_embeddings(model.embed(ids))[0]
        if not bool(torch.isfinite(logits).all()):
            raise FloatingPointError("Non-finite generation logits")
        # The first 30 IDs are visible characters. EOS competes with them directly.
        visible = logits[:tokenizer.bos_id]
        token = tokenizer.eos_id if logits[tokenizer.eos_id] > visible.max() else int(visible.argmax())
        if token == tokenizer.eos_id:
            break
        tokens.append(token)
    return tokenizer.decode(tokens)
