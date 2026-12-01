"""Secure OpenFHE experiment contexts. Secret keys belong to the laboratory client."""

from importlib.metadata import version

PIN = "1.5.1.0.24.4"


def backend(pin=PIN):
    """Load the isolated binding and require the reviewed release."""
    import openfhe as fhe

    if version("openfhe") != pin:
        raise RuntimeError(f"Stage 7 requires OpenFHE {pin}")
    return fhe


def context(
    slots,
    depth,
    switching,
    scale_bits=50,
    first_bits=60,
    flexible=False,
    digits=3,
    pin=PIN,
):
    """Let OpenFHE derive a ring dimension under its classical security table."""
    fhe = backend(pin)
    params = fhe.CCParamsCKKSRNS()
    params.SetSecurityLevel(fhe.HEStd_128_classic)
    params.SetMultiplicativeDepth(depth)
    params.SetScalingModSize(scale_bits)
    params.SetFirstModSize(first_bits)
    params.SetScalingTechnique(fhe.FLEXIBLEAUTO if flexible else fhe.FIXEDAUTO)
    params.SetSecretKeyDist(fhe.UNIFORM_TERNARY)
    params.SetKeySwitchTechnique(fhe.HYBRID)
    params.SetNumLargeDigits(digits)
    params.SetBatchSize(slots)
    cc = fhe.GenCryptoContext(params)
    for feature in (fhe.PKE, fhe.KEYSWITCH, fhe.LEVELEDSHE, fhe.ADVANCEDSHE):
        cc.Enable(feature)
    if switching:
        cc.Enable(fhe.SCHEMESWITCH)
    return fhe, cc


def switching_setup(
    fhe,
    cc,
    slots,
    argmax,
    alternative,
    forward_only=False,
    *,
    log_q=25,
    arbitrary=False,
):
    """Set up native standard-security FHEW and bounded signed encoding."""
    params = fhe.SchSwchParams()
    params.SetSecurityLevelCKKS(fhe.HEStd_128_classic)
    params.SetSecurityLevelFHEW(fhe.STD128)
    params.SetCtxtModSizeFHEWLargePrec(log_q)
    if arbitrary:
        params.SetArbitraryFunctionEvaluation(True)
    params.SetNumSlotsCKKS(slots)
    params.SetNumValues(slots)
    params.SetComputeArgmin(argmax)
    if alternative:
        params.SetUseAltArgmin(True)
    setup = cc.EvalCKKStoFHEWSetup if forward_only else cc.EvalSchemeSwitchingSetup
    lwe_key = setup(params)
    lwe = cc.GetBinCCForSchemeSwitch()
    return lwe_key, lwe


def decrypt(cc, key, ciphertext, size):
    """Decode final verification ciphertext in the trusted lab process."""
    output = cc.Decrypt(key, ciphertext)
    output.SetLength(size)
    return output.GetRealPackedValue()
