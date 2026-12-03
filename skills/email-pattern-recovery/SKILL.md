---
name: email-pattern-recovery
description: Recover verified work emails for named contacts by learning each company domain's real address pattern from addresses already on file, generating the person's address in that pattern, and verifying it. Use when a contact list has named people with no email, when blind pattern guessing returns almost nothing, when a paid address vendor is too expensive, or when catch-all domains make verification look impossible.
metadata:
  author: measured-osint-skills
  version: 1.0.0
---

# Email pattern recovery

**The unlock is not a new vendor.** The addresses that teach you a domain's pattern are usually already in your own
data, attached to other people at the same company. Learn the pattern, apply it, verify the result.

## Measured result

| Method | Yield |
|---|---|
| Blind guessing across five common patterns, 100 contacts | **2%** |
| Pattern learned per domain from >=2 known addresses, then verified | **~50% accepted**, mixing `verified` and catch-all-accepted rows of 4,159 processed |

Cost: verifier calls only. No paid contact vendor, no scraping, no social-network credits.

## When to use
- You have named contacts with no email and their company has other people with known addresses.
- A verifier returns mostly `risky` / catch-all and you think that means "unverifiable".
- You are about to buy addresses at $0.30 to $1.00 each for people whose colleagues you already hold.

## When not to use
- Nobody at the domain has a known address. There is no pattern to learn; go to discovery instead.
- You need a *person*, not an address. This skill never invents names.

## Procedure

1. **Learn patterns from known addresses.** For every contact holding an address and a first and last name, compare
   the local part to the seven shapes: `first.last`, `flast`, `first`, `f.last`, `firstl`, `first_last`, `last`.
   Record, per domain, the shape and how often it occurs.
2. **Select only where the pattern is proven.** Require **at least two known addresses at that domain** agreeing on
   a shape. One address is an anecdote, not a pattern. Record the sample size with every decision.
3. **Generate the address** for each no-email contact at that domain using the learned shape, and **verify it**
   against a generic verifier interface. Persist each result before any write.
4. **Classify the verdict:**
   - `deliverable` -> write `verified`, with the verifier receipt.
   - `risky` with `details.is_catch_all = true` -> acceptable **only** where the owner has ruled catch-all acceptable
     with a published pattern plus current employment. Write the catch-all class, `probable` confidence, and a proof
     block carrying the pattern, its sample size, the person's title at that company, and the verifier's catch-all
     reason. Never label these `verified`.
   - `undeliverable`, `unknown`, `error` -> leave the row empty. A null is honest; a guessed address is not.
5. **Guard every write** on the email column being null so a real address is never overwritten.

## The seven shapes

| Shape | Example for Ada Lovelace at `example.com` |
|---|---|
| `first.last` | `ada.lovelace@example.com` |
| `flast` | `alovelace@example.com` |
| `first` | `ada@example.com` |
| `f.last` | `a.lovelace@example.com` |
| `firstl` | `adal@example.com` |
| `first_last` | `ada_lovelace@example.com` |
| `last` | `lovelace@example.com` |

## Traps that cost this run time

- **Catch-all status is nested.** A verifier commonly returns `is_catch_all` inside a `details` object, not at the
  top level. Reading the top level makes every catch-all look like an unexplained `risky`, and you will discard the
  largest slice of accepted yield.
- **Blind guessing is not a channel.** Five patterns across 100 contacts produced two deliverable addresses. Do not
  scale it and call the low yield a property of the market.
- **Persist per result.** A sweep that writes its journal at the end loses everything on a timeout. Write through
  and resume by contact id.
- **Pattern strength is per domain, not global.** A shape common in your database is meaningless for a company that
  uses a different one; the domain's own sample is the only evidence.
- **Never infer a person's name or title.** This skill generates an address for a person you already have.

## Contracts

Input per contact: `contact_id`, `account_id`, `first_name`, `last_name`, `domain`, `pattern`, `pattern_samples`.
Output: `{address, result, catch_all}` persisted per row, then a guarded write with a proof object.

Acceptance requires evidence on the row: pattern name, sample size, verifier verdict, and for catch-all the
employment evidence. A row without those is not finished.

## Reporting

Report attempted, `verified`, catch-all accepted, undeliverable, unknown, errors, and the count of distinct accounts
that gained their first accepted address. Addresses written is not the metric; **accounts newly contactable** is.

`measured_osint_skills.pattern_learner` implements shape matching, the two-sample rule, nested catch-all reading and
the guarded write. See [the methodology notes](../../docs/methodology.md) for the evidence rules.
