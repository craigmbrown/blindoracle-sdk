"""Offline tests for examples/verify_trust_signal.py (no network).

The NewFeedback fixture is the real log of Base tx
0xf3e94d67d94bf8888938a0ce713dbcf9765426539fe5930649ab51c6e7bd5782 (2026-12-11, block 68868037).
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "examples"))

import verify_chain as vc  # noqa: E402
import verify_trust_signal as vts  # noqa: E402

FIXTURE = json.loads((HERE / "fixtures_new_feedback_1230039.json").read_text())
RECEIPT = "0x3edf4f6b72df9b35361813af91895b62f9cfe8f21d37a062c3349441bef31b32"


def test_decode_real_new_feedback_log():
    fb = vts.decode_new_feedback(FIXTURE)
    assert fb["agentId"] == 1230039
    assert fb["clientAddress"] == "0x42a09a72ec47647fe9be1f450ab8f835d0ff556a"
    assert (fb["value"], fb["valueDecimals"]) == (100, 0)
    assert (fb["tag1"], fb["tag2"], fb["endpoint"]) == ("bo-settled-work", "jobs:1", "")
    assert fb["feedbackURI"] == "https://api.craigmbrown.com/v1/trust-signal/eip155:8453:1230039"


def test_feedback_hash_commits_to_the_payment_receipt():
    fb = vts.decode_new_feedback(FIXTURE)
    assert vts.evidence_hash([RECEIPT]) == fb["feedbackHash"]
    assert vts.evidence_hash([RECEIPT.upper().replace("0X", "0x")]) == fb["feedbackHash"]
    assert vts.evidence_hash([RECEIPT, "0x" + "00" * 32]) != fb["feedbackHash"]


def test_event_topic_is_the_erc8004_new_feedback_signature():
    assert FIXTURE["topics"][0] == vts.NEW_FEEDBACK
    assert FIXTURE["address"].lower() == vts.REPUTATION


def test_receipts_are_read_from_signal_evidence():
    sig = {"evidence": {"payment_receipts": ["https://basescan.org/tx/" + RECEIPT.upper().replace("0X", "0x")]}}
    assert vts.receipts_of(sig) == [RECEIPT]
    assert vts.receipts_of({}) == []


def test_jcs_writes_whole_floats_as_integers_and_keeps_fractions():
    assert vc.jcs({"b": 10.0, "a": 89.8, "c": [1.0, None]}) == b'{"a":89.8,"b":10,"c":[1,null]}'
    # documents without floats canonicalize exactly as before
    assert vc.jcs({"z": 1, "a": "x"}) == b'{"a":"x","z":1}'
