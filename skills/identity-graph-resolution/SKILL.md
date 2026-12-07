---
name: identity-graph-resolution
description: Bind a named decision-maker to a company that publishes no person, by joining identifiers you already hold and using a typed judgment model as the identity adjudicator. Use when a target list has companies but no contacts, when a lead list names nobody, when enrichment yields companies without humans, or when you need owner or general-manager names for small firms that hide behind a front-desk inbox.
metadata:
  author: measured-osint-skills
  version: 1.0.0
---

# Identity graph resolution

The problem this solves: a company publishes a product, not a person. Its team page was deleted, or never existed, or
shows a theme demo roster. The usual response is to say the person "cannot be found". That is almost always false. The
person exists in **other record systems**, and the way to reach them is to join identifiers rather than to read more
pages.

Two claims this skill rests on, both measured:

1. **Judging text is far cheaper than fetching a page.** A typed judgment model can decide "does this snippet place
   this person at this company" from evidence you already hold, in batches.
2. **A company that publishes no name usually still leaks one** — in a registry filing, a licence, a permit, a
   trademark, a phone listing, a PDF author field, or the local part of its own front-desk email.

## When to use it

- An account list has companies and no contacts, or contacts with no title.
- Your ideal-customer firms are small and owner-operated, so no team page exists.
- You have already tried site crawling and got nothing.
- You are about to declare a ceiling on contact coverage.

## The rule that outranks every other in this skill

**There is no such thing as a company with no person.** Every firm has an owner, a principal, a licence holder or a
registered officer. When your instruments find nobody, the correct statement is *"our sources did not surface this
person"* — never *"this account has no person"*. The distinction decides whether you keep working or write a false
ceiling into a client report. Write the source list you exhausted, not a conclusion about the market.

## When not to use it

- You have not yet collected any identifiers. Do the spine first (below) or this has nothing to join on.
- You need a *verified mailbox*, not a name. This skill produces names; verification is a separate step.
- You are tempted to let a model invent a name. It never does. The model judges; your code extracts.

## The model: identifiers, not pages

Nodes: `ACCOUNT(domain)`, `PERSON(name)`, `PHONE`, `ADDRESS`, `LICENCE(id)`, `ENTITY(legal name)`, `EMAIL_LOCAL`.
Every observation becomes an edge with a source URL, a snippet, and a timestamp.

**A binding requires one of:**
- one **authoritative** edge — a government filing that states the person's role at the entity (company registry
  officer, contractor licence qualifier, permit applicant), or
- **two independent** non-authoritative edges — the same phone on a listing that names a person, plus that person's
  name on the company's own page.

Everything else is a hold. Holds are honest and must be counted, never silently dropped or promoted.

## Step 1 — Build the identifier spine (once per dataset)

One table, additive, never edited in place:

```
entity_id | key_type | key_value (normalised) | source_url | snippet | confidence | observed_at
```

`key_type` is one of `phone | address | email_local | licence | registrant | entity_name | domain`. Normalise hard:
phones to E.164, addresses to street+city+region+postcode, email locals lowercased with punctuation stripped, legal
names with legal-form suffixes removed for matching only.

Measured coverage on a 20k-account vertical: phone 72%, email_local 41%, entity_name 100%, address 3%, licence 2.7%,
registrant 1.9%. **38% of accounts had >=2 independent key types** — that is the population this skill can work on.
If your spine shows far less, fix the spine before blaming the sources.

Two traps from that build: an `email_local` collides constantly on common given names, so it is a *given-name hint*,
never an edge; and a field named `printed_address` may actually contain email addresses — check before you join on it.

## Step 2 — Harvest names from record systems, in this order

Ordered by measured bindings per 100 accounts (a building-trades vertical, US/CA/AU/NZ):

1. **Contractor/licence boards that publish a qualifying individual** — 61.7 per 100 once matched. Start here where
   the board classifies by trade.
2. **Business registries that publish officers** — a US state registry measured 44 per 100; several national company
   registers are free and machine-readable.
3. **Site JSON APIs** — `/wp-json/wp/v2/pages` returns page content inline on WordPress (89 people per 100 WordPress
   accounts). Sitemaps plus template team pages are next best by rate.
   Note: **no sitemap and no JSON API means no data** — detect that cohort and skip it.
4. **External search**, thin but real: filing-sentence queries, business-management listings, trade press.
   Directory "email format" pages and pattern directories are NOT evidence — never cite them.
5. **PDF metadata** — `/Author` and `/Title` are the fields that pay; ~32 named people per 100 accounts that publish a
   PDF, and only ~19% of accounts publish one.
6. **Permits, financing statements, trademark filings** — public, keyed by address or mark, and rarely used.
7. **Phone reverse-lookup** — the same number on a listing that prints a name. Requires an exact-number match *and*
   the same firm; a shared switchboard is not a company.
8. **Wayback for deleted team pages** — richest per page and unusable at scale (the index blocks after a few reads).
   Treat archival names as *historical* evidence, never current employment; a 2019 page may show a president since
   replaced.

## Step 3 — Adjudicate with a typed judgment model, three questions, batched

Never ask the model to produce a name, a title, an email or a number. Ask it to judge supplied text.

```
same_firm            — do these two records describe the same company?
                       supply: domain, legal name, city, region, phone
person_at_firm       — does this snippet place THIS named person at THIS company?
                       supply: the snippet verbatim + entity name + locality
name_matches_local   — does this email local part encode this person's name?
```

Accept a **binding** at `same_firm >= 0.90` AND `person_at_firm >= 0.75`.

**Never drop `same_firm`, even when `person_at_firm` scores 0.97.** Measured failure: a run that omitted it bound two
US people to a New Zealand domain because both firms shared a brand name. Every pair scored 0.94–0.97 on
`person_at_firm`, because that question was answered correctly — the person *does* work at a firm of that name. Only a
separate same-entity question, with country and locality in its false criteria, catches it.

Accept a **mailbox binding** only with `name_matches_local >= 0.85` on top of a live verification. Batch to 50 items
per request where the question shape is identical. Log every score with its snippet.

**Calibration to carry forward:** a 0.75–0.79 band accepts roughly 65% of items and needs a downstream contradiction
check. Record the band so a later outcome can falsify it rather than assuming it correct. Written criteria on the
`false` side must be as specific as on the `true` side, or precision collapses.

## Locality granularity sets the name gate's strictness

A city is a filter; a state is not. Measured: with a **city** key, a loose name match is filtered by the address and
works. With only a **state** key, nothing filters it, and the same rule accepted several unrelated firms whose names
shared generic words.

So when your only locality is a state or province, the name rule must tighten to: **compact-string equality** (ignoring
spaces, punctuation and legal suffix), or **equal identity-token sets with >=2 tokens**, or the same words in a
different order. Two live filings with the same identity become a hold, not a pick. The cost is real — an obviously
correct firm may be held — and it is the correct trade.

Corollary: if you infer the state from a phone area code, remember that roughly 1 in 460 US phone numbers are shared by
accounts in genuinely different states. The phone gives you a region to search, never an identity.

## Step 4 — Guards that have each cost a wrong write

- **A senior title beside a name is not employment.** Five "owners" in one run turned out to be the account's
  *customers*: `Owner of X` inside a testimonial is a client. Block praise language, testimonial blocks, and
  `By <name>` structures.
- **Legal name + locality, or an identifier match — never name alone.** Two firms sharing a name in different states
  are one email from a wrong bind. Expect a steady rate of state-mismatches per 1,000 registry rows; that is the guard
  working, not failing.
- **Same name, different firm is the dominant error class** — 84–87% of all refusals in a measured run.
- **A demo-template roster is not staff.** Theme vendors publish fake people. Exclude the page, and treat a shared
  template mail domain as the tell.
- **Company strings pass two-token tests.** A company name shaped into `first@companyname.example` can verify deliverable
  and still be nonsense. Carry a given-name prior — and when it rejects non-Anglo names, accept the name if it sits in
  a structured `Name | Title` cell.
- **Title extraction: bind the title in the same cell or same line, or to the name ABOVE it — never the line below.**
  A shard mis-paired 584 titles this way, giving one person another's job.

## Step 5 — Write it so a human can audit any row

Per binding: `full_name`, `title` (only if the source states it), `title_source` = the URL that states it, and a
receipt carrying the join keys, the scores, the snippet, and the source URL. Inherit the account phone when no personal
number exists — an office switchboard is an acceptable channel and a contact with no phone is unfinished.

**Never write a title you inferred.** A missing title is honest; a guessed one is a defect the client will find.

## Reporting

Report, in this order: accounts attempted -> names bound (per 100) -> of those, decision-makers -> of those, with a
phone. Then the rejection taxonomy with counts, because refusals are the evidence that the accepts mean anything.

**State the ceiling as arithmetic, never as a feeling.** In one measured vertical, 1,007 of 3,263 accounts published
only a front-desk inbox — no person's address existed to find. That is the number to show the client, row by row. Do
not say "no amount of effort"; say "these 1,007 publish `info@` and nothing else", and let them see it.

## Config for a new vertical

```yaml
entity_noun: company | operator | agency | dealer | supplier
decision_maker_titles: [Owner, President, CEO, Founder, Principal, General Manager, Managing Director,
                        Operations Manager, Production Manager]
never_infer: [name, title, surname_from_pattern, email_from_name_pattern]
registries: []            # per geography; list them explicitly, they are the highest-yield source
require_locality: true    # a name match with no city/region is a hold
two_keys_or_authoritative: true
```

## Failure modes to expect

| symptom | cause | fix |
|---|---|---|
| binds collapse on re-check | scored against a record that copied the account's own fields into the evidence | build the comparison side from the source record only |
| company names appear as people | two-token test with no prior | given-name prior + structured-cell exemption |
| customers bound as owners | praise/testimonial text | praise-language guard; require a role that is not in a quote |
| zero names on a whole cohort | no sitemap and no JSON API | detect and exclude; this cohort never pays |
| `engine: none` reads as "no person" | silent search shedding | treat as an error, retry another engine; report the shed rate |
| registry sources "never found" | searched for them instead of querying them | keep a source catalog and hit each register's own endpoint |
| a browser upgrade didn't help | the page has a JSON endpoint | find the endpoint the page calls; render is a last resort |
| a held-evidence pass yields almost nothing | your held sources are the wrong ones | do not conclude absence; move to the next source family |
| a prior refusal is silently overridden | refusals are not fed back as evidence | treat every `*_rejected` receipt as a negative constraint for later passes |
| a whole cohort "has no people" | an instrument failure reported as a market fact | replace the claim with the list of sources tried and the ones still untried |
| names bound but emails never verify | catch-all mail servers | printed-on-domain evidence admits where a verifier cannot; label it a separate class |

See [the methodology notes](../../docs/methodology.md) and
[web retrieval guards](../web-retrieval-guards/SKILL.md) for the evidence and tool-failure rules this skill depends on.
