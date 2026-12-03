---
name: account-website-binding
description: Bind an account to its own website when the record holds no domain, using only the identifiers it does hold — legal or common name, city, state, phone, and one national provider or registry id. Use when a CRM or target-list row has a company and no URL, when a contact pipeline is blocked because "there is no website to crawl", or when you must decide whether a recovered domain is trustworthy.
metadata:
  author: measured-osint-skills
  version: 1.0.0
  measured_on: 2026-11-08
---

# Binding a website to an account

The problem: an account row names a company and nothing else usable. No domain, so every downstream lane dies — no
crawl, no sitemap, no API, no address pattern. In one portfolio of 2,578 accounts, 1,929 (75%) had no domain in the
record, and that single missing field was the binding constraint on all contact coverage.

This skill recovers the domain with measured precision, and tells you when not to.

## The result you can expect

Measured on 120 held-out accounts whose domain was known and deliberately hidden:

| Strategy order | Bound | Correct | Precision | Coverage |
|---|---|---|---|---|
| **Phone search, then name+city+state search** | 34 | 29 | **0.85** | 0.28 |
| Same, gated at strength >= 3 (phone or id only) | 28 | 25 | **0.89** | 0.23 |
| Phone search alone (local numbers only) | 26 | 23 | 0.88 | 0.22 |
| Name+city+state search alone | 13 | 11 | 0.85 | 0.11 |
| **Domain guessing from the name** | 33 | 2 | **0.06** | 0.28 |

Two conclusions, both measured and both counter-intuitive:

1. **The phone number is the best key you own, but only a local one.** Toll-free numbers (800, 822, 833, 844, 855, 866,
   877, 888) are corporate switchboards that never rank for a single site; skip them. With a local number, phone search
   is the strongest strategy: the organisation's own site is the document that prints its number, usually in the footer
   or on a contact page. Search the formatted number quoted, not the name.
2. **Do not guess domains.** Building `firstwordlastword.com` from the name produced 33 bindings and 2 correct answers.
   It looks productive and it is noise. Excluded from the winning mix.

### Coverage is conditional, and this matters more than precision

The 0.28 coverage was measured on accounts that **already had a domain in the record** — a population where an answer
exists. Run the same procedure where the record truly has no domain and coverage collapses: 1 confirmation in 159
accounts (0.6%) at the same gate, across 357 scored pages.

The refusal arithmetic from that run is the useful output:

- **96 of 148** unbound accounts had candidates that never name the organisation at all: reverse-lookup, scraper and
  aggregator hosts. These dominate the failure mode, so filter them explicitly before spending probes.
- **28** had the name on a page with no hard corroborator.
- **24** had no candidate at all.

**A phone match is not identity.** Two pages printed the account's own local number and never named the organisation.
Both were correctly held. Where a number is shared across sites, the phone key binds the wrong entity, so the
organisation's name must appear where the page names itself — title or headings, not merely somewhere in the body.

Precision is measured against the domain already in the record, which itself contains errors. True precision is
therefore slightly **higher** than the numbers above.

## The procedure

```
for each candidate strategy in order:
    candidates = strategy(account)             # domains, ranked, directories filtered out
    for domain in first 2 candidates:
        verdict = corroborate(domain, account)  # fetch the page, look for two independent keys
        if verdict.ok: bind and stop
```

Order: **phone search → name+city+state search → "official website" search → directory bridge**.
Never add guessing. Stop at the first candidate that passes the gate.

## The gate: two independent keys

One key is never enough, and a city is not a key.

**Required:** a *distinctive* name token appears on the page.
**Plus at least one corroborator:** the phone digits, the national provider/registry id, or the distinctive token
inside the domain itself.

`city + state` alone must never admit a candidate. That single rule was the difference between 0.46 and 0.82
precision when tested. A same-city neighbour with the same sector noun ("Imaging", "Nephrology", "Logistics")
otherwise binds cleanly and wrongly.

### Distinctive means distinctive

The token list is where this succeeds or fails. A generic list must cover:

- **company forms**: inc, llc, pc, pllc, pa, ltd, corp, dba, group, holdings;
- **sector nouns**: health, medical, clinic, center, associates, specialists, institute, care, family, community,
  practice, management, solutions, logistics, transport, supply, services;
- **every specialty noun** in the vertical: counseling, therapy, psychiatry, imaging, radiology, laboratory,
  oncology, cardiology, dermatology, neurology, orthopedics, pediatrics, surgery, dental, vision, pharmacy,
  nursing, rehab, wellness — and their equivalents in whatever vertical you work;
- **institution words**: baptist, methodist, catholic, lutheran, presbyterian, adventist, mercy, saint;
- **place words**: county, parish, city, town, village, township, regional, district, central, north, south, east,
  west, valley, lake, river, creek, park, hill, springs, grove, beach, coast, bay, point, harbor, heights.

With the weak list (which omitted specialty nouns) the same procedure measured 0.61 precision; with the strict
list, 0.80+. Expect to spend your tuning time here, not on queries. The library default list is in
`DEFAULT_GENERIC`; override it per vertical.

## The strategies

### 1. Phone search (best)
```
query: "<formatted local phone>"    e.g. "(555) 213-4400"
filter: drop directory hosts
verify: first 2 candidate domains
```
Works because the organisation's own site is the document that prints its own number. It also catches firms whose
name is a template ("Medical Specialists of X") where a name search is hopeless.

### 2. Name + city + state (best precision per binding)
```
query: "<name>" <city> <state>
filter: drop directory hosts
```
Lower coverage, highest precision. Useful first when the name is genuinely distinctive.

### 3. "Official website" variant
Cheap, occasionally decisive for small organisations with a single page.

### 4. Directory bridge
Directories are excluded as *bindings* but useful as *bridges*: a listing page's structured data (`url` or `website`
in JSON-LD) usually carries the organisation's own address even when the page hides it. Fetch the top directory
result and read that field. Low volume, high precision.

### Never: domain guessing
See the table. 0.06 precision. Do not ship it.

## Directory hosts to drop

Social, review, registry, aggregator and scraper hosts: social networks, review sites, mapping sites, company
registries, people-search and sales-intelligence databases, press-wire distribution, and national health or
government directories. A directory result is not a candidate. It is either dropped or used as a bridge.

## Traps that cost a wrong binding

- **The name token was a specialty, not an identity.** "Regional Imaging" bound to a different imaging centre in the
  same city. Fixed by the strict generic list above.
- **Same-city neighbour.** City and state both match, the phone does not. This is why city+state cannot admit.
- **A parent or holding company.** "Baptist Healthcare System" bound to the system site when the account is a single
  clinic. Acceptable only if the record's entity type says system; otherwise it is a weaker, different account.
- **The record's own domain was already wrong.** Some rows point at a platform or vendor. When the recovered domain
  disagrees with the record, investigate rather than assume the record is right.
- **Trailing punctuation and ports.** Normalise: lowercase, strip `www.`, strip path and port before comparing.

## Measuring it on your own data (do this before trusting 0.80)

1. Take accounts **that already have a domain**; hide the domain.
2. Run the procedure; compare to the hidden domain.
3. Report precision (of bindings, how many are right), coverage (of accounts, how many bind), and the cost in
   searches plus fetches per account.
4. Report the walk's precision, not the union of all strategies: a walk that stops at the first pass inherits the
   precision of whichever strategy fired first.

A useful budget: at 0.80 precision and 0.38 coverage, expect **one wrong binding per five**. For contact work that is
acceptable when the binding is labelled `probable`; it is not acceptable to write it as a confirmed fact.

## What to do with the output

- Write the domain with its evidence: candidate, strategy, keys matched, page URL, page hash, and the strength band.
  `strength >= 3` (phone or id) is `probable`; `strength >= 5` (phone and id, or phone plus a token-carrying domain)
  is `high`.
- Re-run the contact lanes on the bound accounts immediately: the domain is what unlocks crawl, sitemap, API and
  address-pattern work.
- Keep unbound accounts in a labelled bucket with the reason. "No domain" is a record gap, not an absence of the
  business, and must be reported as arithmetic per account, never as a conclusion about the market.

## Reference implementation

`measured_osint_skills.website_binder` implements normalisation, toll-free detection, the gate (`score_page`) and the
strategy walk (`bind_account`). Change the generic token list first when precision moves. See
[the methodology notes](../../docs/methodology.md) for the evidence rules this skill rests on.
