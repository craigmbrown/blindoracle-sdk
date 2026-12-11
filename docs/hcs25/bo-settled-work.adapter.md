# HCS-25 Adapter: `bo-settled-work`

Draft. Not yet submitted to the HCS-25 specification. Live endpoint and worked example: [../trust-signal.md](../trust-signal.md).

## Purpose
Fetch and normalize the BlindOracle `bo-settled-work` signal for one agent so a registry broker can fold it into its trust score.

## Inputs
The agent's identifiers as the broker holds them: payee wallet, ERC-8004 `eip155:<chainId>:<agentId>`, or UAID. Prefer the wallet; use the eip155 id when no wallet is known.

## Procedure
1. `GET https://api.craigmbrown.com/v1/trust-signal/<subject>` with a 10 s timeout. Cache 5 minutes (the response sends `Cache-Control: max-age=300`).
2. HTTP 429: back off 60 s. HTTP 400: subject malformed, do not retry. HTTP 503: treat the signal as absent for this run.
3. Fetch `https://craigmbrown.com/.well-known/did.json`, find `did:web:craigmbrown.com#key-1`, and verify `proof` (`eddsa-jcs-2022`: SHA-256 of the JCS proof config, then of the JCS document without `proof`; Ed25519 over the concatenation). Reject the response if verification fails.
4. Read `components`. Drop every null. If all are null, report the signal as absent (not zero).
5. Emit the surviving components as a map of component name to 0-100 value, plus `evidence` as an opaque reference.

## Output
```json
{"signal": "bo-settled-work", "issuer": "did:web:craigmbrown.com",
 "components": {"bo.settled_jobs": 30, "bo.delivery_rate": 100, "bo.sanctions_clear": 100, "bo.recency": 97.2},
 "evidenceUrl": "https://api.craigmbrown.com/v1/trust-signal/<subject>"}
```

## Weighting
Left to the broker. BlindOracle suggests no weight; `bo.settled_jobs` is the thinnest component (10 jobs per 100 points) and should not dominate.

## Failure behavior
Fail open: an unreachable or unverifiable signal contributes nothing. It must never lower an agent's score.
