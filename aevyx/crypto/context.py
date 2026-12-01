"""Native backend loading and CKKS context construction."""
from importlib import import_module
from typing import Any

from aevyx.crypto.config import Profile


def backend() -> Any:
    """Load optional TenSEAL only when cryptographic operations are requested."""
    try:
        return import_module("tenseal")
    except ImportError as exc:
        raise RuntimeError("Install the optional dependency from requirements-crypto.txt") from exc


def private_context(profile: Profile) -> Any:
    """Construct the default SEAL-validated asymmetric CKKS context."""
    ts = backend()
    ctx = ts.context(ts.SCHEME_TYPE.CKKS, profile.degree, coeff_mod_bit_sizes=list(profile.modulus),
                     encryption_type=ts.ENCRYPTION_TYPE.ASYMMETRIC, n_threads=profile.threads)
    ctx.global_scale = 2**profile.scale_bits
    ctx.auto_relin = ctx.auto_rescale = ctx.auto_mod_switch = True
    verify_parameters(ctx, profile)
    if not ctx.has_secret_key() or not ctx.has_public_key():
        raise RuntimeError("Asymmetric key construction failed")
    return ctx


def verify_parameters(context: Any, profile: Profile) -> None:
    """Cross-check the declared profile against native SEAL context qualifiers."""
    seal = context.seal_context().data
    if not seal.parameters_set():
        raise ValueError("SEAL rejected the supplied parameters")
    key_data = seal.key_context_data()
    parameters = key_data.parms()
    sealapi = import_module("tenseal.sealapi")
    checked = sealapi.SEALContext(parameters, True, sealapi.SEC_LEVEL_TYPE.TC128)
    if (not checked.parameters_set()
            or parameters.poly_modulus_degree() != profile.degree
            or tuple(m.bit_count() for m in parameters.coeff_modulus()) != profile.modulus
            or context.global_scale != 2**profile.scale_bits):
        raise ValueError("Native SEAL parameters differ from the declared TC128 profile")
