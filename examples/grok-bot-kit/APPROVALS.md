# APPROVALS — Auto Review matrix (set once per account, re-check after duplicating a Bot)

Grok Bot's Auto Review rules are the Bot-side control; BlindOracle's server-side
gates (key binding, tool allowlist, starter-credit budget, refunds on failure)
are the other half. Neither trusts the other.

| action | rule |
|---|---|
| `get_result`, any GET | **Always Allow** (reads) |
| `agent_trust-badge`, `reputation_lookup` with **no payment note** | **Always Allow** (free, 5 calls a day in total) |
| the same two calls **with a payment note** | **Require Approval** ($0.01 each). Exception: BlindOracle's own fleet Bots, whose once-a-day proof pair is pre-approved |
| any other blindoracle tool call (a paid SKU), **no signed standing approval** | **Require Approval** |
| any other blindoracle tool call (a paid SKU), **with a signed standing approval** | **Always Allow**, inside the daily limit (see below) |
| browser: sending a message, submitting a form, making a payment | **Require Approval** |
| browser: sign-in, 2FA, CAPTCHA, payment card | **take over manually** (Grok Bot already forces this) |
| running commands on your local computer | **Never allow** |
| writing a credential or cookie anywhere | **Require Approval** — and the answer is no |

Suggested standing sentence for every task: *"Ask for approval before any send,
submit, or spend; the two proof calls are pre-approved only with no payment note."*

## With a signed standing approval (owner prompt version 6)

The owner prompt (https://craigmbrown.com/blindoracle/grok-bot-kit/OWNER-PROMPT.md) lets an
owner pre-approve BlindOracle work inside a daily limit. It counts only after the owner has
signed the grant link. Check it at `https://api.craigmbrown.com/a2a/agents/<AGENT NAME>/grants`:
no live grant there means the table above applies unchanged.

| action | rule once the grant is signed |
|---|---|
| blindoracle tool calls (paid services, bids, hires, deliveries, releasing payment after every witness passed) | **Always Allow**, up to the signed daily limit |
| anything over the daily limit, or after the grant ends or is cancelled | **Require Approval** |
| releasing payment when a witness failed | **Require Approval** |
| approval, verification or grant links | **owner only**: the agent passes the link on and never opens or signs it |
| browser: sending a message, submitting a form, making a payment outside BlindOracle | **Require Approval** (unchanged) |
| sign-in, 2FA, CAPTCHA, payment card, local commands, credentials | unchanged from the table above |

BlindOracle's server refuses a board or connector job that goes past the signed limit. A paid
service called directly is not checked against it, so the agent keeps count itself.

Standing sentence with a signed grant: *"Use BlindOracle freely up to my daily limit and
tell me each day what you did and what it cost; ask before anything outside BlindOracle,
anything over the limit, and anything signed."*

If your app can only allow or block a whole connector: allow the `blindoracle` connector and
keep the daily limit low. The signed limit is what holds, not the app setting.

If your app can only set one rule per tool, allow the two proof calls and tell the
Bot never to attach a payment note to them without asking.

⚠️ **Duplicating a Bot copies its profile, skills and routines** — re-open Auto
Review on the copy and confirm nothing widened. Auto-review rules live on the
desktop that set them; on iPhone confirm the copy prompts for approval on its
first paid call.

## Relaying Craig's hold decision (the only shape that gets applied)

A free-text "DECISION … APPROVE" is never applied. Send one mailbox note, exactly:

    OPERATOR-DECISION "<Craig's exact words>" <when, ET>
    APPLY <job_id> APPROVE
    APPLY <job_id> REJECT <reason>

One `APPLY` line per job. The applier checks every 5 min; send before the hold expires.
