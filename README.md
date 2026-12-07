# measured-osint-skills

**Replace unmeasured web-research prompts with holdout-verified OSINT procedures and explicit refusal contracts that lift domain binding to 85% to 89% precision and email yield from 2% to ~50%.**
`measured-osint-skills` packages six vendor-agnostic `SKILL.md` playbooks (measured across 120 held-out accounts, 4,159 processed contacts, and a 20k-account identifier spine) with zero-dependency Python 3.11+ validators for two-sample pattern learning, two-key website binding, and skill linting.

[![CI](https://github.com/MarkLernReBar/measured-osint-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/MarkLernReBar/measured-osint-skills/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![Tests: 73 passed](https://img.shields.io/badge/tests-73%20passed-brightgreen)
![Deps: stdlib only](https://img.shields.io/badge/deps-stdlib%20only-brightgreen)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

![measured-osint-skills demo](assets/demo.gif)

[Watch full-resolution MP4](assets/demo.mp4)

## Why standard approaches break

Unmeasured enrichment prompts report confident bindings and market ceilings without proving their error rate on held-out records.

| Failure mode | What naive setups do | What measured-osint-skills guarantees mechanically |
| --- | --- | --- |
| Domain guessing from company names | Build `firstwordlastword.com` guesses or accept pages matching only city and state, measuring 0.06 precision on 120 held-out accounts (0.46 precision with city and state alone). | `account-website-binding` and `score_page` run local-phone-first search with a `>=2` independent-keys gate (distinctive name token plus local phone, registry id, or domain token), measuring 0.85 to 0.89 precision on the same 120 held-out accounts. |
| Blind email pattern guessing | Try five common email shapes across contacts with no address, measuring 2% yield on 100 contacts while wasting verification credits. | `email-pattern-recovery` and `learn_domain_patterns` require `>=2` known coworker addresses agreeing on one domain shape and refuse ties, lifting accepted yield to ~50% across 4,159 processed contacts. |
| Same-name different-firm collisions | Bind on company name alone or brand substrings, where same-name different-firm errors accounted for 84% to 87% of refusals in one registry pass. | `identity-graph-resolution` and `entity-identity-resolution` require locality or an authoritative registry edge plus a dedicated `same_firm` judgment, holding ambiguous pairs in a counted bucket. |
| Silent retrieval errors read as market ceilings | Report that a company has no website or no decision-maker when search sheds (`engine: "none"`) or a 200 page renders 0 characters. | `web-retrieval-guards` enforces refusal contracts that separate instrument failures from record arithmetic (such as 1,007 of 3,263 accounts publishing only a front-desk inbox). |
| Nested catch-all misreads and overwrites | Read only top-level verifier fields, dropping catch-all yield as unexplained `risky` rows or overwriting existing verified addresses. | `pattern_learner` parses nested `details.is_catch_all`, caps catch-all rows at `probable` with employment proof, and guards every write on an empty email column. |

## Verify in 30 seconds

Install the zero-dependency package, lint all six skills, run all 73 synthetic tests, and run the offline demo with zero API keys and zero external network calls:

```bash
pip install -e ".[dev]"
pytest -q
osint-skills-lint --strict .
PYTHONPATH=src python3 examples/demo.py
```

Excerpt from running `PYTHONPATH=src python3 examples/demo.py`:

```text
== skill validation ==
   0 error(s), 0 warning(s)
PASS: every SKILL.md has valid frontmatter and resolvable links.

== email pattern learning ==
   acme.example -> pattern='first.last' confident=True (2 of 2 matching samples use 'first.last')
   generated for a new hire: grace.hopper@acme.example
   solo.example -> pattern=None confident=False (only 1 matching sample(s); 2 required)
   risky+nested-catch-all -> status=catch_all label=probable
   deliverable            -> status=verified label=verified
   attempted=3 verified-and-written=1 guarded=2
PASS: two samples recover an address; one sample and one known address are refused.

== website binding ==
   phone query: "(555) 213-4400"
   local phone page  -> ok=True keys=['name:acme', 'city', 'state', 'phone', 'domain:acme'] strength=6 label=high
   same-city neighbour-> ok=False why=no-name-token
   toll-free phone   -> ok=False keys=['name:acme', 'city', 'state']
   walk -> Binding {'domain': 'acmelogistics.example', 'strategy': 'phone', 'keys': ['name:acme', 'city', 'state', 'phone', 'domain:acme'], 'strength': 6, 'label': 'high', 'url': 'https://acmelogistics.example', 'sha': ''}
   no-candidate walk -> unbound (no candidates produced)
PASS: local phone binds, same-city neighbour and toll-free switchboard do not.

ALL DEMOS PASSED (synthetic data only).
```

## Architecture and core mechanics

Every skill in this repository was measured against a holdout before it was written down. The numbers live inside the skills alongside explicit refusal rules so an agent knows when to stop and what arithmetic to report when it cannot finish.

```mermaid
flowchart LR
  A[Account Row: name, city, state, local phone] -->|phone-first + >=2 keys| D[Bound Domain]
  D -->|>=2 colleague pairs| P[Learned Email Pattern]
  D -->|published OSINT| E[published_exact + quote]
  P -->|mailbox verifier| V[verified / catch_all / null]
  G[web-retrieval-guards] -. blocks 200-CAPTCHA / shedding .-> A
```

### Skill catalog

| Skill | What it does | Measured result |
| --- | --- | --- |
| [account-website-binding](skills/account-website-binding/SKILL.md) | Recovers an account domain from a local phone, name plus city and state, and a directory bridge without guessing. | 0.85 precision at 0.28 coverage (0.89 precision at `strength >= 3`) on 120 held-out accounts, versus 0.06 for domain guessing. |
| [email-pattern-recovery](skills/email-pattern-recovery/SKILL.md) | Learns a domain address pattern from addresses already on file and verifies generated candidates. | 2% yield from blind guessing on 100 contacts, versus ~50% accepted across 4,159 processed contacts with the two-sample rule. |
| [published-email-osint](skills/published-email-osint/SKILL.md) | Finds an exact work email printed in published sources and records it as verbatim evidence. | Adaptive homepage link discovery measured 11 hits versus 0 for fixed `/certifications` paths, accepted without a verifier. |
| [identity-graph-resolution](skills/identity-graph-resolution/SKILL.md) | Binds a named decision-maker to a company that publishes no team page by joining identifiers across registries. | Measured 72% phone coverage and `>=2` key types on 38% of a 20k-account vertical. |
| [entity-identity-resolution](skills/entity-identity-resolution/SKILL.md) | Decides whether two records or domains describe the same organization before writing to a CRM. | Free string canonicalization caught 1,115 duplicates, and explicit locality plus `same_firm` checks blocked same-name collisions. |
| [web-retrieval-guards](skills/web-retrieval-guards/SKILL.md) | Names silent search and read failures that turn instrument errors into false market facts. | Documents four zero-exception traps (`engine: "none"`, 0-character renders, query-shape limits, and unverified SERP rows). |

See [Methodology](docs/methodology.md) for the complete evidence hierarchy, conditional coverage rules, two-pair proof, and retrieval failure taxonomy.

## Installation

Skills are plain directories containing a `SKILL.md` file with valid frontmatter. Copy the skill folders into the directory your agent reads, or install the Python package for the reusable stdlib modules and CLI.

### Claude Code

```bash
mkdir -p .agents/skills
cp -R skills/account-website-binding skills/email-pattern-recovery .agents/skills/
```

Claude Code discovers skills under `.agents/skills/<name>/SKILL.md` and the user-level equivalent.

### Codex

```bash
mkdir -p .agents/skills
cp -R skills/* .agents/skills/
```

Codex reads `.agents/skills/`. Keep each `SKILL.md` inside its folder so relative links resolve.

### Cursor

```bash
mkdir -p .cursor/skills
cp -R skills/* .cursor/skills/
```

Point Cursor at `.agents/skills/` if you already keep skills there.

### Pi

```bash
mkdir -p .agents/skills
cp -R skills/* .agents/skills/
```

Pi loads skills from `.agents/skills/` and configured global skill roots.

### Python helpers

```bash
pip install -e .            # library + osint-skills-lint CLI
pip install -e '.[dev]'     # plus pytest and ruff
```

Requires Python 3.11 or newer with zero runtime dependencies.

## Quickstart

### Lint your skills

```bash
osint-skills-lint .                       # validate ./skills/*/SKILL.md
osint-skills-lint --file path/to/SKILL.md # one file
osint-skills-lint --json --strict .       # machine-readable, warnings fail
```

The linter checks frontmatter validity (required `name` and `description`, kebab-case name matching its directory), relative link resolution, and document hygiene (H1 present, no placeholder markers).

### Learn an email pattern (two samples required)

```python
from measured_osint_skills import PatternRecord, learn_domain_patterns, generate_address

known = [
    PatternRecord("Ada", "Lovelace", "example.com", "ada.lovelace"),
    PatternRecord("Alan", "Turing", "example.com", "alan.turing"),
]
patterns = learn_domain_patterns(known)
assert patterns["example.com"].confident
print(generate_address("Grace", "Hopper", "example.com", patterns["example.com"].pattern))
# grace.hopper@example.com
```

A single address at a domain returns a `DomainPattern` with `confident=False` and an explicit refusal reason.

### Score a domain binding

```python
from measured_osint_skills import score_page

account = {"name": "Acme Logistics", "city": "Springfield", "state": "IL",
           "phone": "(555) 213-4400"}
page = "Acme Logistics, freight brokerage. Call (555) 213-4400."

evidence = score_page("acmelogistics.example", account, page)
assert evidence.ok and evidence.strength >= 3   # probable: name token + local phone
```

A page sharing only city and state is rejected. A toll-free phone number never counts as a hard key.

## Measured principles

The complete methodology lives in [docs/methodology.md](docs/methodology.md).

1. **Two independent keys or hold.** Require a distinctive name token plus a local phone, a provider or registry id, or a token-carrying domain. City and state alone never admit a candidate.
2. **Phone-first, local-only.** A local phone number is the strongest binding key. Toll-free numbers (`800` through `888`) are switchboards and are skipped.
3. **Never guess a domain.** Name-based domain guessing measured 0.06 precision and creates noisy bindings.
4. **Two samples make a pattern.** One address is an anecdote, and a vote tie is a hold.
5. **Verification sets the label.** `deliverable` writes `verified`, catch-all writes `probable` at best with employment proof, and every other verdict leaves the email column empty.
6. **A name is not an identity.** Same name, different firm is the dominant error class. Require locality or a registry identifier and keep the `same_firm` check active.
7. **Report refusal arithmetic.** Every company has an owner or officer. Report the exact sources exhausted and counts per bucket instead of declaring a market ceiling.
8. **Silence is not absence.** `engine: "none"`, an empty 200 render, and a count far below `limit` are instrument failures rather than facts about the target.

## Verifying this repository

```bash
ruff check src tests examples
pytest -v
PYTHONPATH=src python3 examples/demo.py
```

## Repository layout

```text
skills/                      six portable SKILL.md skills
src/measured_osint_skills/   stdlib library + osint-skills-lint CLI
docs/methodology.md          distilled holdout methodology and refusal rules
examples/demo.py             runnable end-to-end demo (synthetic data)
tests/                       pytest suite, including a leak and email-domain scan
```

All example and test data is synthetic. No real person, company, or client record is included.

<!-- PORTFOLIO_STACK_START -->
## Part of the Proof-Carrying Agents stack

This repository belongs to **Layer 1. Honest perception, prospect intelligence, and grounded decisions** in Mark Lerner's open-source [Proof-Carrying Agents portfolio](https://github.com/MarkLernReBar). Every repository replaces prompt guesswork with a mechanical check you can verify offline.

| Repository | Mechanical guarantee |
| --- | --- |
| [openprospect](https://github.com/MarkLernReBar/openprospect) | Open-source, provider-agnostic B2B prospect research and enrichment plugin for Claude Code, Codex, Cursor, and Antigravity (8 skills, 10 MCP tools) |
| [domain-footprint-probe](https://github.com/MarkLernReBar/domain-footprint-probe) | Zero-LLM operational software fingerprinter, static-plus-XHR inventory counter, zero-eval recipe compiler, and public registry clients |
| [localcrawl](https://github.com/MarkLernReBar/localcrawl) | Self-hosted, SSRF-hardened Firecrawl-compatible API, CLI, Python SDK, and MCP server |
| [conformal-discovery-bandit](https://github.com/MarkLernReBar/conformal-discovery-bandit) | Cold-start conformal threshold calibrator, 4-channel SPRT discovery bandit, and ground-truth-free decision-drift ledger |
| [decision-spec](https://github.com/MarkLernReBar/decision-spec) | YAML decision compiler with selection over generation and conformal calibration |
| [evidence-web](https://github.com/MarkLernReBar/evidence-web) | SSRF DNS-pinned web fetch, HTTP 200 CAPTCHA guards, and CDP render checks |
| [quotebank](https://github.com/MarkLernReBar/quotebank) | Zero-AWS TypeScript HMAC search relays, R2 Page Bank, DO pacer, and 0ms quote verification |
| [fact-truth-spine](https://github.com/MarkLernReBar/fact-truth-spine) | Prompt-injection HTML sanitizer, exact-offset UUIDv5 fact spine, 6-stage eligibility DAG, and 9-dim supply safety |
| [mail-oracle](https://github.com/MarkLernReBar/mail-oracle) | Pure-Python RFC 1035 DNS topology, 4-tier email lattice, and zero-false-verified QA |
| **measured-osint-skills** (this repo) | Holdout-measured OSINT agent skills with explicit refusal contracts |
| [mobile-intel-waterfall](https://github.com/MarkLernReBar/mobile-intel-waterfall) | 4-tier early-stop mobile discovery waterfall with cached Twilio Lookup validation |

Explore all 6 layers and the complete 50-repository architecture map on the [MarkLernReBar profile](https://github.com/MarkLernReBar).
<!-- PORTFOLIO_STACK_END -->

## License

MIT License. Copyright (c) 2026 Mark Lerner. See [LICENSE](LICENSE).
