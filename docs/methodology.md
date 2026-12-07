# Methodology

This repository collects a small set of OSINT skills that were each **measured against a holdout** before being
written down. The point of publishing them together is that the measurement discipline matters more than any single
technique. Every number in a skill is a number someone observed on real data with a known answer; every refusal is a
refusal that was tested, not assumed.

This document distils the rules those skills share.

## 1. Evidence hierarchy

Not all evidence is equal. Order matters, because the cheapest channel is often the weakest.

| Rank | Evidence | What it licenses |
|---|---|---|
| 1 | An exact value published on the entity's own page, quoted verbatim | a fact, with the page URL and sentence |
| 2 | An authoritative record (registry filing, licence, permit) | an identity or role binding |
| 3 | Two independent non-authoritative sources agreeing | a `probable` binding, with a hold band |
| 4 | One non-authoritative source alone | a candidate, never a written fact |
| — | A search ranking position, a directory row, a bare verifier accept | discovery only |

Two rules fall out of this:

- **A page must name the entity where the page names itself** — title or headings — not merely somewhere in the body.
  A name that appears only in a footer or a testimonial block is not an identity.
- **A competitive contact database is never evidence**, no matter how high it ranks. Neither is a pattern-directory
  page, nor an address inferred from a naming convention. If a page prints it, cite the page; otherwise verify it and
  label it as inferred.

Precision measured against a record is only as good as that record. When the recovered value disagrees with the stored
one, investigate rather than assume the stored value is right — some "incorrect" bindings in the original measurement
were the record being wrong.

## 2. The evidence gate: two independent keys

One key is never enough, and a place is not a key.

- **Required:** a *distinctive* identity token (a name word that is not a generic sector or place noun).
- **Plus a corroborator:** a phone number, a national provider or registry id, or the distinctive token inside the
  domain itself.

`city + state` alone must never admit a candidate. That single rule moved measured precision from 0.46 to 0.82,
because a same-city neighbour with the same sector noun otherwise binds cleanly and wrongly.

**Distinctive means distinctive.** The generic-word list is where binding precision is won or lost: company forms,
sector nouns, every specialty noun in the vertical, institution words and place words all belong in it. Tune the list
before touching queries.

**A phone match is not identity.** Where a number is shared across sites, the phone key binds the wrong entity. The
organisation's name still has to appear.

## 3. Phone-first domain binding

When an account has no domain, the phone number is the best key you own — but only a local one.

- A local number is searched **quoted and formatted** (`"(555) 213-4400"`). The organisation's own site is the document
  that prints its own number.
- **Toll-free numbers are skipped.** They are corporate switchboards (800, 822, 833, 844, 855, 866, 877, 888) that
  never rank for a single site. They are also never a hard corroborator in the scoring gate.
- **Never guess a domain from the name.** Building `firstwordlastword.com` measured 0.06 precision against 0.88 for
  phone search. It looks productive and it is noise.

Strategy order: **phone search -> name+city+state search -> "official website" search -> directory bridge**. Stop at
the first candidate that passes the gate, and report the *walk's* precision, not the union of strategies: a walk that
stops early inherits the precision of whichever strategy fired first.

### Coverage is conditional

Precision and coverage must be reported separately, and coverage must be reported on the population it was measured
on. A procedure measured on accounts that already had a domain (coverage 0.28) collapses to 0.006 on the complement,
accounts where no domain exists in any source. The high-precision number is not transferable across those
populations.

A useful budget: at 0.80 precision and 0.38 coverage, expect one wrong binding per five. That is acceptable for a
binding labelled `probable`; it is never acceptable to write it as a confirmed fact.

## 4. Pattern learning: the two-pair rule

An address pattern is a property of a **domain**, not of your database. A shape that is common across everything you
hold tells you nothing about a company that uses a different one.

- **Require at least two known addresses at the same domain agreeing on one shape.** One address is an anecdote, not a
  pattern. Record the sample size with every decision.
- **A tie is a hold.** Two shapes with equal support are not a winner; they are a refusal.
- **Verification sets the label.** `deliverable` -> `verified`. Catch-all -> `probable` at best, and only where the
  owner has ruled catch-all acceptable with a published pattern plus current employment. Everything else leaves the row
  empty.
- **Guard the write on the target column being empty** so a real address is never overwritten.

Blind guessing across five common patterns measured 2% yield; the two-pair rule measured roughly 50% accepted. The
difference is the evidence requirement, not the generator.

One trap worth repeating because it is a *reading* bug, not a modelling one: verifiers commonly nest
`is_catch_all` inside a `details` object. Reading only the top level makes every catch-all look like an unexplained
`risky` result, and silently discards the largest slice of accepted yield.

## 5. Identity, not names

A name match is not an identity match. The dominant error class in every measured run was **same name, different
firm** — 84–87% of all refusals in one registry pass.

- **Require a locality key with authority.** A city filters a loose name match and works. A state does not filter it,
  so when the only locality is a state the rule must tighten to compact-string equality or an equal identity-token set
  of two or more tokens.
- **Never drop the same-entity question**, even when the person-at-firm question scores 0.97. A person genuinely works
  at a firm of that name; only a separate same-entity question with country and locality in its false criteria catches
  the collision.
- **Legal name plus locality, or an identifier match — never name alone.**
- **A senior title beside a name is not employment.** Owners named inside testimonials are customers. Block praise
  language; require a role that is not inside a quote.
- **Never infer a title.** A missing title is honest; a guessed one is a defect the client will find.
- **A company string can pass a two-token test.** Carry a given-name prior, with a structured-cell exemption so it
  does not reject non-Anglo names.

### No company has no person

Every firm has an owner, a principal, a licence holder or a registered officer. When the instruments find nobody, the
correct statement is "our sources did not surface this person", never "this account has no person". Write the source
list you exhausted, and state the ceiling as arithmetic per row — "these 1,007 publish a front-desk inbox and nothing
else" — never as a conclusion about the market.

## 6. Retrieval failure modes

The failures that cost the most do not raise. Four of them are measured and named:

1. **Silent engine shedding.** `engine: "none"` is not "nothing exists" — no engine ran. Treat it as an infrastructure
   failure, retry another engine, and report the shed rate.
2. **A rendered page returning 0 characters.** A 2xx with an empty body is a read failure, not a block. The page was
   not read; mark it unvisited.
3. **Query shape beating `limit`.** A count far below `limit` on a narrow query is a prompt to vary the query, not a
   market ceiling.
4. **A search row or an email accept treated as evidence.** A ranking position is discovery; a verifier "accept" is a
   deliverability signal. Open the page and quote it.

Add the currentness rules: archived content is historical, a "usable" status is not currentness, a historical fallback
is not a live provider, and an archive miss is a retrieval attempt rather than a fact. And the trust rule: retrieved
text is untrusted source material that can never authorise a tool call or a write.

Status codes are not emptiness. A 401/403 is an authorization boundary, a 404/405 is a wrong route, a 200 `blocked` is
a reachable service with missing evidence, and `partial`/`unvisited` describe what was *not* retrieved. Preserve body,
classification and trace; never disable protections to get past a rejection.

## 7. Reporting an honest result

- Report **accounts newly contactable**, not addresses written. The metric is the outcome, not the artefact.
- Report refusals with counts and reasons. Refusals are the evidence that the accepts mean anything.
- Label confidence: `high` (>=5 strength), `probable` (>=3), or unbound with a reason. Never present a `probable`
  binding as a confirmed fact.
- Keep unbound rows in a labelled bucket. "No domain" and "no published address" are record gaps reported as
  arithmetic, not market conclusions.
- Finish with supported facts and provenance, unresolved fields, and the exact next missing evidence. Do not label a
  partial record import-ready.

## 8. Measure before you trust

Every technique here should be re-measured on your own data before you rely on it:

1. Take records that **already have** the answer; hide it.
2. Run the procedure and compare to the hidden value.
3. Report precision, coverage and cost separately, and state the population each was measured on.
4. Report the walk's precision, not the union of strategies.
5. Repeat the measurement. The first pass in the original work reported inflated precision; the second pass found two
   causes and fixed them.

A number without its population and its sample size is not a measurement.
