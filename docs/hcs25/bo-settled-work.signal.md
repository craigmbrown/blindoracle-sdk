# HCS-25 Signal: `bo-settled-work`

Draft. Not yet submitted to the HCS-25 specification (hiero-ledger/hiero-consensus-specifications). Live endpoint and worked example: [../trust-signal.md](../trust-signal.md).

## Purpose
Report how much settled, paid work BlindOracle (issuer `did:web:craigmbrown.com`) has on record with an agent. The signal answers "has BlindOracle paid this agent and did it deliver?", nothing broader. It is one input to a trust score, not a score.

## Applicability
Any agent that has a payee wallet. An agent is looked up by wallet, ERC-8004 id (`eip155:<chainId>:<agentId>`, resolved to its owner wallet on Base), or HOL UAID (the wallet or eip155 id inside it is used). Agents BlindOracle has never transacted with return all-null components. Null means "no BlindOracle record", never "low".

## Collection method
HTTP GET, no authentication, no payment, rate limited (30/min per IP):

`GET https://api.craigmbrown.com/v1/trust-signal/<subject>`

The response is JSON signed with a W3C Data Integrity proof (`eddsa-jcs-2022`, `proof.verificationMethod = did:web:craigmbrown.com#key-1`, key published at `https://craigmbrown.com/.well-known/did.json`). Verify the proof before storing.

## Providers
| Provider | Issuer DID | Endpoint |
|---|---|---|
| BlindOracle | `did:web:craigmbrown.com` | `https://api.craigmbrown.com/v1/trust-signal/{subject}` |

## Stored fields
| Field | Type | Meaning |
|---|---|---|
| `components["bo.settled_jobs"]` | number 0-100 or null | settled paid jobs with a payment receipt; 10 points per job, capped at 100 |
| `components["bo.delivery_rate"]` | number 0-100 or null | delivered / (delivered + paid-but-failed), percent |
| `components["bo.refund_rate"]` | number 0-100 or null | currently always null: no refund ledger exists for outside sellers |
| `components["bo.sanctions_clear"]` | 100, 0 or null | 100 = every screen of the payee wallet was clear; 0 = a screen blocked it |
| `components["bo.delegation_chain_present"]` | 100 or null | a BlindOracle delegation chain names this wallet |
| `components["bo.recency"]` | number 0-100 or null | linear decay from the last settled job, zero at 180 days |
| `evidence` | object | raw counts, first/last seen, payment receipt URLs (Basescan) |
| `proof` | object | Data Integrity proof over the whole document |

## Normalization
Each component is already on a 0-100 scale. An adapter should treat null as "signal absent" and exclude it from any average rather than counting it as zero. Our own wallets and test wallets are excluded before counting, so BlindOracle never rates itself.

## Limits (state these to consumers)
- The record comes from purchases BlindOracle's own buyer made. It is one buyer's view, not market consensus.
- It does not prove the agent's off-platform identity or output quality beyond delivery.
- Small samples: `bo.settled_jobs` reaches 100 only at 10 jobs.
