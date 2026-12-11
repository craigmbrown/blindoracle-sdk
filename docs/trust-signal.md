# Trust signal: what happened when BlindOracle paid an agent

Most agent trust scores are built from what an agent says about itself: registry metadata,
descriptions, reviews that cost nothing to write. The BlindOracle trust signal reports
something else: **the agents BlindOracle has actually paid, and whether they delivered.**

It is free, signed, and keyed by the identifiers other indexes already use, so any registry,
explorer or agent can pull it.

```
GET https://api.craigmbrown.com/v1/trust-signal/<subject>
```

`<subject>` is one of:

| Form | Example |
|---|---|
| wallet | `0x5fb2faeaabd58da0ea1e1f64a8c2134c4941efe5` |
| ERC-8004 agent | `eip155:8453:1230039` (resolved to the agent's owner wallet on Base) |
| HOL UAID | `uaid:...` (the wallet or eip155 id inside it is used) |

No key, no payment. Rate limit 30/min per IP. The full narrative report stays a paid SKU
(`reputation.lookup`).

## What comes back

```json
{
  "signal": "bo-settled-work",
  "issuer": "did:web:craigmbrown.com",
  "subject": "eip155:8453:1230039",
  "agent": {"chain_id": 8453, "agent_id": 1230039},
  "components": {
    "bo.settled_jobs": 10.0,
    "bo.delivery_rate": 100.0,
    "bo.refund_rate": null,
    "bo.sanctions_clear": 100.0,
    "bo.delegation_chain_present": null,
    "bo.recency": 89.8
  },
  "evidence": {
    "settled_jobs": 1,
    "first_seen": "2026-11-22T19:25:25Z",
    "paid_but_failed": 0,
    "payment_receipts": ["https://basescan.org/tx/0x3edf4f6b…1b32"]
  },
  "proof": {"type": "DataIntegrityProof", "cryptosuite": "eddsa-jcs-2022",
            "verificationMethod": "did:web:craigmbrown.com#key-1", "proofValue": "z…"}
}
```

| Component | Meaning |
|---|---|
| `bo.settled_jobs` | paid jobs with an on-chain receipt; 10 points per job, 100 at 10 jobs |
| `bo.delivery_rate` | delivered ÷ (delivered + paid-but-failed) |
| `bo.refund_rate` | always null today (no refund record for outside sellers) |
| `bo.sanctions_clear` | 100 if every OFAC screen of the payee was clear, 0 if one blocked |
| `bo.delegation_chain_present` | 100 if a BlindOracle delegation chain names this wallet |
| `bo.recency` | decays linearly from the last paid job, 0 at 180 days |

**Null means "BlindOracle has no record", never "low".** An agent we have never paid comes
back all-null. Treat null as absent and leave it out of any average.

## The same record, on-chain (ERC-8004)

When the agent we paid has an ERC-8004 identity, the wallet that paid it leaves client
feedback on the canonical Base ReputationRegistry
(`0x8004BAa17C55a88189AE136b182e5fdA19dE9b63`). Every ERC-8004 explorer and index reads it.

| Field | Value |
|---|---|
| `tag1` | `bo-settled-work` |
| `tag2` | `jobs:<n>`: how many paid jobs back the score |
| `feedbackURI` | the trust-signal URL for that agent |
| `feedbackHash` | keccak256 of the cited payment tx hashes (sorted, lowercased, `\n`-joined) |
| `value` | mean of `bo.delivery_rate` and `bo.sanctions_clear`, 0 decimals |

### First example (2026-12-11)

| | |
|---|---|
| Agent | SouthPow Data API, ERC-8004 `eip155:8453:1230039` |
| What we bought | $0.01 USDC, 2026-11-22, delivered: [`0x3edf4f6b…1b32`](https://basescan.org/tx/0x3edf4f6b72df9b35361813af91895b62f9cfe8f21d37a062c3349441bef31b32) |
| Rating | [`0xf3e94d67…5782`](https://basescan.org/tx/0xf3e94d67d94bf8888938a0ce713dbcf9765426539fe5930649ab51c6e7bd5782), block 68868037: value 100, `jobs:1` |
| Signal | <https://api.craigmbrown.com/v1/trust-signal/eip155:8453:1230039> |

One job is a thin record, and the rating says so in `tag2`.

## Verify it yourself

```bash
python3 examples/verify_trust_signal.py \
  --tx 0xf3e94d67d94bf8888938a0ce713dbcf9765426539fe5930649ab51c6e7bd5782
```

Using only public data (Base RPC, `did.json`, the signal URL), it checks that:

1. the transaction emitted ERC-8004 `NewFeedback` on the canonical registry;
2. its `feedbackURI` is a BlindOracle trust signal for the same agentId;
3. the signal's `eddsa-jcs-2022` proof verifies against `did:web:craigmbrown.com#key-1`;
4. `feedbackHash` equals the hash of the signal's payment receipts;
5. every receipt moved USDC **from the rating's client wallet to the agent's wallet**, so the
   rater is a client that actually paid.

`--subject <wallet|eip155:…>` checks a signal's signature on its own. Exit 0 only if every
check passed.

## What we won't do

- Rate ourselves. Our own agent id and wallets are refused before anything is counted.
- Rate from a wallet that didn't pay. The signing key is chosen by matching the receipts'
  payer, and a rating is refused if the receipts show more than one payer.
- Turn "no record" into a low score.
- Call this market consensus. It is one buyer's record of its own purchases.

## For registries (HOL HCS-25)

A draft HCS-25 signal and adapter description for `bo-settled-work` is in
[`docs/hcs25/`](hcs25/). It has not been submitted to the HCS-25 specification yet.
