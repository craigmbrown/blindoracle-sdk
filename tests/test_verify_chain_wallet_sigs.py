"""verify_chain.py re-checks the delegate's EIP-191 wallet signatures (accept / deliver /
countersign) and reports smart-wallet signatures honestly. Offline: no network, no funds."""
import os
import sys
from pathlib import Path

import pytest

SDK_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SDK_ROOT / "examples"))

import verify_chain as vc  # noqa: E402

DLG = "dlg-40ccf16d3bf2a2134b04"
TASK = "9dbab53d271ddd0ca81218ae85ee01d4f60bddd1e90fe3c8e786c925eac934e7"
DELIV = "9d5df2d12c94bf01f771251bd08f77c147788a80a608a61e3d2ed403e9d4acba"
WALLET = "0xb6261932f754DcbA0D1231BaCccF6B0B2151ad84"
# Real signatures from the live chain dlg-40ccf16d3bf2a2134b04 (2026-12-06).
ACCEPT_SIG = ("0x8a422532e6e605954655444b83922a63da0b65dbcb5aee8bda9a75897f0e1ba16c7acc9dfd51fd3ceeb7af44"
              "f7405986c1dac37d818506e3570fed1e1d8360131b")
DELIVER_SIG = ("0xbc8d63a00414c0ecc91919b14dd5b24ad159da2391d81809eb9a2d7bba08af003222920cab4165e9ea97cea7"
               "0ef354180c2f2eaed04d7c8e6d564f125f896b011b")
ACCEPT_MSG = f"BlindOracle delegation accept\n{DLG}\n{TASK}"
DELIVER_MSG = f"BlindOracle delegation deliver\n{DLG}\n{DELIV}"


def _flip(sig: str, pos: int = 40) -> str:
    c = sig[pos]
    return sig[:pos] + ("0" if c != "0" else "1") + sig[pos + 1:]


def _chain(accept_sig=ACCEPT_SIG, deliver_sig=DELIVER_SIG, signed_by=WALLET, accept_strength="wallet"):
    rec = {"type": ["VerifiableCredential", "AgentDelegationRecord"],
           "credentialSubject": {"delegationId": DLG, "taskSha256": TASK,
                                 "delegate": {"id": "inbox-steward-cb", "wallet": WALLET}}}
    acc_s = {"delegationId": DLG, "acceptanceStrength": accept_strength, "taskSha256": TASK}
    if accept_strength == "wallet":
        acc_s.update(signedBy=signed_by, signedMessage=ACCEPT_MSG, eip191Signature=accept_sig,
                     signatureMethod="ecdsa")
    acc = {"type": ["VerifiableCredential", "AgentDelegationAcceptance"], "credentialSubject": acc_s}
    seal = {"type": ["VerifiableCredential", "AgentDeliverySeal"],
            "credentialSubject": {"delegationId": DLG, "deliverableSha256": DELIV, "deliveryStrength": "wallet",
                                  "signedBy": signed_by, "signedMessage": DELIVER_MSG,
                                  "eip191Signature": deliver_sig, "signatureMethod": "ecdsa"}}
    return [rec, acc, seal]


# --- recovery primitives ----------------------------------------------------------------

def test_eip191_hash_matches_known_prefix_form():
    # keccak256("\x19Ethereum Signed Message:\n5hello")
    assert vc.eip191_hash("hello").hex() == \
        "50b2c43fd39106bafbba0da34fc430e1f91e3c96ea2acee2bc34119f92b37750"


@pytest.mark.parametrize("msg,sig", [(ACCEPT_MSG, ACCEPT_SIG), (DELIVER_MSG, DELIVER_SIG)])
def test_builtin_recovers_real_chain_vectors(msg, sig):
    addr, backend = vc.recover_signer(msg, sig, backend="builtin")
    assert backend == "builtin" and addr == WALLET.lower()


def test_builtin_matches_eth_account_on_random_vectors():
    eth_account = pytest.importorskip("eth_account")
    from eth_account.messages import encode_defunct
    for i in range(12):
        acct = eth_account.Account.from_key(os.urandom(32))
        msg = f"BlindOracle delegation accept\ndlg-{i:020x}\n{os.urandom(32).hex()}" if i % 2 else \
            "x" * i + "é unicode ✓"
        sig = acct.sign_message(encode_defunct(text=msg)).signature.hex()
        sig = sig if sig.startswith("0x") else "0x" + sig
        assert vc.recover_signer(msg, sig, "builtin")[0] == acct.address.lower()
        assert vc.recover_signer(msg, sig, "eth_account")[0] == acct.address.lower()


def test_builtin_matches_eth_account_on_tampered_signature():
    pytest.importorskip("eth_account")
    bad = _flip(ACCEPT_SIG, 80)  # inside s: still a valid curve recovery, different signer
    a, _ = vc.recover_signer(ACCEPT_MSG, bad, "builtin")
    b, _ = vc.recover_signer(ACCEPT_MSG, bad, "eth_account")
    assert a == b != WALLET.lower()


# --- chain-level results ------------------------------------------------------------------

@pytest.mark.parametrize("backend", ["builtin", "auto"])
def test_real_chain_signatures_all_verified(backend):
    out = vc.wallet_signatures(_chain(), backend)
    assert out["problems"] == []
    assert out["wallet_signatures_status"] == "all_verified"
    assert out["wallet_signatures_rechecked"] is True
    assert [(r["link"], r["ok"], r["recovered"]) for r in out["wallet_signatures"]] == \
        [("accept", True, WALLET.lower()), ("deliver", True, WALLET.lower())]


@pytest.mark.parametrize("which", ["accept", "deliver"])
def test_tampered_signature_is_a_mismatch(which):
    kw = {f"{which}_sig": _flip(ACCEPT_SIG if which == "accept" else DELIVER_SIG)}
    out = vc.wallet_signatures(_chain(**kw), "builtin")
    row = next(r for r in out["wallet_signatures"] if r["link"] == which)
    assert row["ok"] is False and row["recovered"] != WALLET.lower()
    assert out["wallet_signatures_status"] == "mismatch"
    assert out["wallet_signatures_rechecked"] is False
    assert any(p.startswith(f"{which}: wallet signature does not match") for p in out["problems"])


def test_signed_by_must_be_the_record_wallet():
    out = vc.wallet_signatures(_chain(signed_by="0x" + "11" * 20), "builtin")
    assert out["wallet_signatures_rechecked"] is False
    assert any("is not the record's delegate wallet" in p for p in out["problems"])


def test_token_strength_step_is_not_applicable():
    out = vc.wallet_signatures(_chain(accept_strength="token"), "builtin")
    acc = out["wallet_signatures"][0]
    assert acc["link"] == "accept" and acc["ok"] == "not_applicable"
    assert out["wallet_signatures_status"] == "all_verified" and out["problems"] == []


def test_smart_wallet_signature_reported_not_checked_not_failed():
    long_sig = "0x" + "00" * 31 + "20" + "ab" * 300  # ABI-wrapped smart-wallet shape, > 65 bytes
    chain = _chain(accept_sig=long_sig)
    chain[1]["credentialSubject"]["signatureMethod"] = "erc1271"
    out = vc.wallet_signatures(chain, "builtin")
    acc = out["wallet_signatures"][0]
    assert acc["ok"] == "contract_wallet_not_checked"
    assert out["wallet_signatures_status"] == "contract_wallet_not_checked"
    assert out["wallet_signatures_rechecked"] is False  # never claims a check it did not make
    assert out["problems"] == []  # the server checked it; this run cannot, which is not a failure


def test_ecdsa_method_with_wrong_signer_is_not_excused_as_contract_wallet():
    out = vc.wallet_signatures(_chain(deliver_sig=ACCEPT_SIG), "builtin")  # valid sig, wrong message
    row = out["wallet_signatures"][1]
    assert row["ok"] is False and out["wallet_signatures_status"] == "mismatch"


def test_countersignature_link_is_checked():
    chain = _chain(accept_strength="token")
    chain.append({"type": ["VerifiableCredential", "AgentDelegationCountersignature"],
                  "credentialSubject": {"delegationId": DLG, "step": "accept", "signedBy": WALLET,
                                        "signedMessage": ACCEPT_MSG, "eip191Signature": ACCEPT_SIG,
                                        "signatureMethod": "ecdsa"}})
    out = vc.wallet_signatures(chain, "builtin")
    cs = next(r for r in out["wallet_signatures"] if r["link"] == "accept_countersign")
    assert cs["ok"] is True and out["wallet_signatures_rechecked"] is True
