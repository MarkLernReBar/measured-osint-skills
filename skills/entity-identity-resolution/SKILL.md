---
name: entity-identity-resolution
description: Decide whether two records, domains, or pages describe the same organisation before writing anything to a client record. Use when matching a discovered domain to a company, deduplicating accounts or contacts across sources, verifying that a "found" page is really the target entity, resolving renamed or merged brands, or when a same-name-different-company collision is possible.
metadata:
  author: measured-osint-skills
  version: 1.0.0
---

# Entity identity resolution

The most expensive mistake in this pipeline is not a missed match — it is a confident wrong match. A wrong entity
propagates into ranking, extraction, enrichment, and finally a client's CRM, where it silently becomes a fact.

## The failure this exists to prevent

A common membership test compares a flattened brand against the host label as a **substring** (brand length >= 5).
Executed against real data, such a rule returns `True` for pairs like `brandname.com.au -> brandname.com`,
`coral.com -> coralah.com`, `prestige.com -> prestigehg.com`, `arden.com -> ardengroup.com`.

When that predicate is also used to **bypass an exact-phrase requirement**, the wrong company's page is *accepted*,
not merely boosted. A substring test cannot distinguish "the brand moved to a new domain" from "a different company
that shares a word". That distinction is the whole job.

## Do the cheap checks first

Answer these in code, in this order, before any model is involved:

1. **Exact host equality** (after folding `www.` and mobile labels). Same host -> same entity. Done.
2. **Redirect chain.** Follow it. A brand that 301s to a longer domain is the same entity, and a naive substring rule
   returns `False` — a false *negative*. A redirect is stronger evidence than any name similarity.
3. **Registry/record identity.** Same company number, VAT id, licence number, or address -> same legal entity,
   regardless of name.
4. **Explicit stated relationship.** "X, a Y company", "formerly Z", a footer brand lockup.
5. **TLD and country.** A `.com.au` and a `.com` with the same brand are usually *different* companies. Never treat a
   country mismatch as corroboration.
6. **Registrable-domain equality on the registrable label only** — but stop there. Do not let this degrade into
   substring matching.

Only escalate to a judgment when 1–6 leave it genuinely ambiguous, and only when the decision changes what you write.

## The alignment judgment

Ask **one Score plus companion Nouls that surface which fields disagree.** Code decides; the model only reports.

```json
{
  "state": {
    "pairs": [
      {"id": 0,
       "target":    {"name": "Acme Logistics", "domain": "acmelogistics.example",
                     "region": "United States", "industry": "freight brokerage"},
       "candidate": {"name": "Acme Logistics", "domain": "acmelogistics.example",
                     "title": "Acme Logistics - Freight Brokerage",
                     "region": "United States", "industry": "freight brokerage"}}
    ]
  },
  "questions": {
    "same_entity_0": {
      "type": "score",
      "instructions": "Are `pairs[0].candidate` and `pairs[0].target` the same organisation?",
      "criteria": [
        "Different entities entirely",
        "Probably different",
        "Unclear or insufficient evidence",
        "Probably the same entity",
        "Certainly the same entity"
      ]
    },
    "region_agrees_0": {
      "type": "noul",
      "instructions": "Do `pairs[0].candidate` and `pairs[0].target` operate in the same country or region?",
      "criteria": {
        "true": "Both records indicate the same country or region.",
        "false": "Different countries, or one side states none."
      }
    },
    "industry_agrees_0": {
      "type": "noul",
      "instructions": "Do `pairs[0].candidate` and `pairs[0].target` describe the same industry or line of business?",
      "criteria": {
        "true": "Both describe the same line of business.",
        "false": "Different lines of business, or one side states none."
      }
    },
    "host_is_own_property_0": {
      "type": "noul",
      "instructions": "Is `pairs[0].candidate.domain` likely to be the target's own website rather than a third party's page about it?",
      "criteria": {
        "true": "The domain is consistent with the organisation's own presence.",
        "false": "A directory, aggregator, review site, marketplace, social page, or unrelated namesake."
      }
    }
  }
}
```

**Two rules that decide whether this works:**

1. **One question per pair, with the index named inside the question.** A single question referring to a `pairs` array
   returns one answer for the whole array. Measured independently: four pairs given one question produced a single
   verdict — silently degenerate and entirely plausible-looking.
2. **Include the evidence that distinguishes the cases.** Identity verdicts are highly evidence-sensitive. A pair
   carrying only name + host scored "probably same" on a same-name-different-company case that a packet carrying
   title, region, and industry rejected outright. Minimum useful fields: name, domain, page title, country/region,
   industry.

## Composition in code

```
mass = probability mass over the "same entity" levels (>=3), not the mean score
if mass >= ACCEPT_MASS:      accept the domain as the entity's own
elif mass <= REJECT_MASS:    reject
else:                        render as "unverified" — never silently accept
```

- **Read probability mass, not the rounded mean.** The returned score is probability-weighted and can land between
  levels; two distributions can share a mean.
- **Gate on confidence too.** Keep a floor (~0.55) below which the packet refuses to auto-accept regardless of the
  mass. A single strong score at near-zero confidence is a refusal case, not an accept.
- **Never fail closed on a model outage.** Fall back to the exact-host + redirect checks and mark the pair unverified.
  Marking everything "different" on a transient error would drop real accounts.
- **Report *which* field disagreed**, so a human sees "name matches, region does not" rather than a bare number.

Cost is small and measured; the constraint is sample size, not money. A handful of pairs is a smoke test, not
evidence of precision.

## Deduplication is not identity resolution

Do not merge result rows on entity identity. Measured: **336 of 400** identical-normalized-title pairs in one corpus
were the **same entity on different hosts** — several directories about one business — and the ranker deliberately
preserves them to keep source diversity. An entity-based merge destroys that.

For *documents*, ask "same document?", not "same entity?". Also bound the work: a naive all-pairs design is O(N^2) —
N=50 means 1,225 pairs and a large bill per query. Blocked and capped (<=24 pairs, one request) it is affordable.
Measured verdict on model-based document dedupe: it changed **1 of 8** outcomes for the better while a free string
canonicalization handled **1,115** duplicates it never saw. Fix canonicalization first; offer the model only as an
opt-in path.

## Adversarial caveat

Page titles and meta descriptions are **attacker-controlled third-party text**. A page can claim any brand
relationship it likes. Treat a title-only match as weak, always require the host check. Neither this packet nor a
citation check can detect a source that simply lies — they make values *faithful to the source*, never *true*.

## Checklist

- [ ] Exact host match and redirect chain checked in code first
- [ ] Registry/legal identifier checked when available
- [ ] Only genuinely ambiguous pairs escalated
- [ ] One question per pair, index named in the question text
- [ ] Evidence includes title, region, and industry — not just name + host
- [ ] Gate reads probability mass plus a confidence floor
- [ ] Unverified outcome exists and is surfaced, not silently accepted
- [ ] Model outage falls back to exact-host + redirect, marked unverified
- [ ] Document dedupe kept separate from entity resolution
- [ ] Sample size stated; verdicts recorded with the answering model id

See [the methodology notes](../../docs/methodology.md) for the evidence rules behind the alignment packet.
