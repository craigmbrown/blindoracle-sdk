#!/usr/bin/env python3
"""Verify a BlindOracle trust signal and the on-chain ERC-8004 rating that cites it.

Trusts nothing BlindOracle says about itself. It checks, using only public data:

  1. the signal at api.craigmbrown.com/v1/trust-signal/<subject> carries a valid
     eddsa-jcs-2022 proof by did:web:craigmbrown.com#key-1 (key read from did.json);
  2. the rating transaction emitted ERC-8004 NewFeedback on the canonical Base
     ReputationRegistry for the agent;
  3. the rating's feedbackURI is that signal, and its feedbackHash is keccak256 of the
     signal's payment-receipt tx hashes (sorted, lowercased, newline-joined);
  4. every cited payment receipt moved USDC from the rating's client wallet to the
     wallet the signal is about (so the rater is a client that actually paid).

    python3 examples/verify_trust_signal.py \
        --tx 0xf3e94d67d94bf8888938a0ce713dbcf9765426539fe5930649ab51c6e7bd5782
    python3 examples/verify_trust_signal.py --subject 0x5fb2...efe5     # signal only

Needs `cryptography` (same as verify_chain.py). Output is JSON; exit 0 only if every
check that ran passed. It does not judge the agent's quality: one buyer's view, stated
by `tag2` (jobs:<n>).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_chain import BASE_RPC, _rpc, get_json, keccak256, proof_variant  # noqa: E402

SIGNAL_BASE = "https://api.craigmbrown.com/v1/trust-signal/"
DID_URL = "https://craigmbrown.com/.well-known/did.json"
REPUTATION = "0x8004baa17c55a88189ae136b182e5fda19de9b63"
USDC_BASE = "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913"
TRANSFER = "0x" + keccak256(b"Transfer(address,address,uint256)").hex()
NEW_FEEDBACK = "0x" + keccak256(
    b"NewFeedback(uint256,address,uint64,int128,uint8,string,string,string,string,string,bytes32)").hex()


def _word(data: bytes, i: int) -> bytes:
    return data[32 * i:32 * (i + 1)]


def _string_at(data: bytes, head_index: int) -> str:
    off = int.from_bytes(_word(data, head_index), "big")
    n = int.from_bytes(data[off:off + 32], "big")
    return data[off + 32:off + 32 + n].decode("utf-8", "replace")


def decode_new_feedback(log: dict) -> dict:
    """Non-indexed: feedbackIndex, value, valueDecimals, tag1, tag2, endpoint, feedbackURI, feedbackHash."""
    data = bytes.fromhex(log["data"][2:])
    value = int.from_bytes(_word(data, 1), "big", signed=True)
    return {
        "agentId": int(log["topics"][1], 16),
        "clientAddress": "0x" + log["topics"][2][-40:],
        "feedbackIndex": int.from_bytes(_word(data, 0), "big"),
        "value": value,
        "valueDecimals": int.from_bytes(_word(data, 2), "big"),
        "tag1": _string_at(data, 3),
        "tag2": _string_at(data, 4),
        "endpoint": _string_at(data, 5),
        "feedbackURI": _string_at(data, 6),
        "feedbackHash": "0x" + _word(data, 7).hex(),
    }


def check_signal(subject: str, did_doc: dict) -> dict:
    sig = get_json(SIGNAL_BASE + subject)
    variant, problem = proof_variant(sig, did_doc)
    return {"subject": subject, "signal": sig, "proof_ok": variant is not None,
            "proof_variant": variant, "proof_problem": problem}


def receipts_of(signal: dict) -> list:
    urls = (signal.get("evidence") or {}).get("payment_receipts") or []
    return sorted(u.rsplit("/", 1)[-1].lower() for u in urls)


def evidence_hash(txs: list) -> str:
    return "0x" + keccak256("\n".join(sorted(t.lower() for t in txs)).encode()).hex()


def paid_by(tx: str, payer: str, payee: str, rpc: str) -> dict:
    rc = _rpc(rpc, "eth_getTransactionReceipt", [tx]) or {}
    for lg in rc.get("logs", []):
        t = lg.get("topics", [])
        if (lg.get("address", "").lower() == USDC_BASE and t and t[0] == TRANSFER
                and ("0x" + t[1][-40:]) == payer.lower() and ("0x" + t[2][-40:]) == payee.lower()):
            return {"tx": tx, "ok": rc.get("status") == "0x1",
                    "usdc": int(lg["data"], 16) / 1e6, "block": int(rc["blockNumber"], 16)}
    return {"tx": tx, "ok": False, "problem": "no USDC transfer from the rater to the subject wallet"}


def verify_rating(tx: str, rpc: str, did_doc: dict) -> dict:
    out: dict = {"rating_tx": tx, "checks": {}}
    rc = _rpc(rpc, "eth_getTransactionReceipt", [tx]) or {}
    out["checks"]["tx_success"] = rc.get("status") == "0x1"
    logs = [lg for lg in rc.get("logs", []) if lg.get("address", "").lower() == REPUTATION
            and lg.get("topics", [None])[0] == NEW_FEEDBACK]
    if not logs:
        out["checks"]["new_feedback_event"] = False
        return out
    fb = decode_new_feedback(logs[0])
    out["feedback"] = fb
    out["checks"]["new_feedback_event"] = True
    subject = fb["feedbackURI"][len(SIGNAL_BASE):] if fb["feedbackURI"].startswith(SIGNAL_BASE) else None
    out["checks"]["feedbackURI_is_bo_signal"] = subject is not None
    if subject is None:
        return out
    s = check_signal(subject, did_doc)
    sig = s.pop("signal")
    out["signal"] = {"subject": subject, "wallet": sig.get("wallet"), "agent": sig.get("agent"),
                     "components": sig.get("components"), "evidence": sig.get("evidence"),
                     "proof_variant": s["proof_variant"], "proof_problem": s["proof_problem"]}
    out["checks"]["signal_signature"] = s["proof_ok"]
    out["checks"]["signal_is_about_this_agent"] = (sig.get("agent") or {}).get("agent_id") == fb["agentId"]
    txs = receipts_of(sig)
    out["checks"]["feedbackHash_matches_receipts"] = bool(txs) and evidence_hash(txs) == fb["feedbackHash"]
    payments = [paid_by(t, fb["clientAddress"], sig.get("wallet") or "", rpc) for t in txs]
    out["payments"] = payments
    out["checks"]["rater_paid_subject"] = bool(payments) and all(p["ok"] for p in payments)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--tx", help="ERC-8004 giveFeedback transaction hash on Base")
    g.add_argument("--subject", help="wallet, eip155:<chain>:<agentId> or uaid: (signal only)")
    ap.add_argument("--rpc", default=BASE_RPC)
    a = ap.parse_args(argv)
    did_doc = get_json(DID_URL)
    if a.subject:
        r = check_signal(a.subject, did_doc)
        print(json.dumps(r, indent=2))
        return 0 if r["proof_ok"] else 1
    r = verify_rating(a.tx, a.rpc, did_doc)
    r["ok"] = bool(r["checks"]) and all(r["checks"].values())
    print(json.dumps(r, indent=2))
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
