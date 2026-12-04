# measured-osint-skills

**Measured, vendor-agnostic OSINT skills and reusable Python helpers for account, contact and identity resolution.**

Every skill in this repository was measured against a holdout before it was written down. The numbers are in the
skills; so are the refusals. The goal is not a bigger toolkit — it is a set of procedures that tell you when to stop
and what to report when you cannot finish.

- Six portable skills, each a plain `SKILL.md` with valid frontmatter.
- Three dependency-free Python modules that implement the parts worth testing: frontmatter/link linting, the
  two-sample email-pattern rule, and the two-independent-keys domain-binding gate.
- A runnable demo and a pytest suite using clean synthetic data — no real client records anywhere.

```mermaid
flowchart LR
  A[Account Row: name, city, state, local phone] -->|phone-first + >=2 keys| D[Bound Domain]
  D -->|>=2 colleague pairs| P[Learned Email Pattern]
  D -->|published OSINT| E[published_exact + quote]
  P -->|mailbox verifier| V[verified / catch_all / null]
  G[web-retrieval-guards] -. blocks 200-CAPTCHA / shedding .-> A
```


## Demo Video

[![Watch measured-osint-skills demo](assets/demo-poster.png)](assets/demo.mp4)

*[Watch the 15-second interactive product demo (MP4)](assets/demo.mp4)*

## Skill catalog

| Skill | What it does | Measured result |
|---|---|---|
| [account-website-binding](skills/account-website-binding/SKILL.md) | Recovers an account's domain from a local phone, name+city+state, and a directory bridge — never by guessing. | 0.85 precision at 0.28 coverage; domain guessing 0.06 |
| [email-pattern-recovery](skills/email-pattern-recovery/SKILL.md) | Learns a domain's address pattern from addresses already on file and verifies the generated result. | 2% blind guessing -> ~50% accepted with the two-sample rule |
| [published-email-osint](skills/published-email-osint/SKILL.md) | Finds the exact work email printed in published sources and records it as verbatim evidence. | published pages accepted without a verifier |
| [identity-graph-resolution](skills/identity-graph-resolution/SKILL.md) | Binds a named decision-maker to a company that publishes no person, by joining identifiers. | phone coverage 72%, >=2 key types on 38% of accounts |
| [entity-identity-resolution](skills/entity-identity-resolution/SKILL.md) | Decides whether two records or domains describe the same organisation before writing. | a substring test accepted several wrong same-name firms |
| [web-retrieval-guards](skills/web-retrieval-guards/SKILL.md) | Names the silent search and read failures that turn an instrument error into a false market fact. | four measured traps, none of which raises an error |

The reasoning behind all six — the evidence hierarchy, the gate, the two-pair rule, the retrieval failure modes and the
measure-first discipline — is in [docs/methodology.md](docs/methodology.md).

## Installation

Skills are plain folders. Copy a skill folder into the skill directory your harness reads, or install the Python
package for the library helpers.

### Claude Code

```bash
mkdir -p .agents/skills
cp -R skills/account-website-binding skills/email-pattern-recovery .agents/skills/
```

Claude Code discovers skills under `.agents/skills/<name>/SKILL.md` (and the user-level equivalent).

### Codex

```bash
mkdir -p .agents/skills
cp -R skills/* .agents/skills/
```

Codex reads the same `.agents/skills/` layout; keep each `SKILL.md` with its folder so relative links resolve.

### Cursor

```bash
mkdir -p .cursor/skills
cp -R skills/* .cursor/skills/
```

Or point Cursor at `.agents/skills/` if you already keep skills there; both are plain markdown.

### Pi

```bash
mkdir -p .agents/skills
cp -R skills/* .agents/skills/
```

Pi loads skills from `.agents/skills/` and from the configured global skill roots.

### Python helpers

```bash
pip install -e .            # library + osint-skills-lint CLI
pip install -e '.[dev]'     # plus pytest and ruff
```

Python 3.11 or newer. The package has no runtime dependencies.

## Quickstart

### Lint your skills

```bash
osint-skills-lint .                       # validate ./skills/*/SKILL.md
osint-skills-lint --file path/to/SKILL.md # one file
osint-skills-lint --json --strict .       # machine-readable, warnings fail
```

The linter checks frontmatter validity (required `name` and `description`, kebab-case name matching its directory),
relative link resolution, and hygiene (H1 present, no placeholder markers).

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

One address at a domain returns a `DomainPattern` with `confident=False` and a reason. That refusal is the feature.

### Score a domain binding

```python
from measured_osint_skills import score_page

account = {"name": "Acme Logistics", "city": "Springfield", "state": "IL",
           "phone": "(555) 213-4400"}
page = "Acme Logistics — freight brokerage. Call (555) 213-4400."

evidence = score_page("acmelogistics.example", account, page)
assert evidence.ok and evidence.strength >= 3   # probable: name token + local phone
```

A page that only shares the city and state is rejected. A toll-free account phone is not a hard key.

### Run the demo

```bash
PYTHONPATH=src python3 examples/demo.py
```

[examples/demo.py](examples/demo.py) runs skill validation, pattern learning and binding scoring end to end on
synthetic data and prints a proof line for each.

## Measured principles

Short version; the long version is [docs/methodology.md](docs/methodology.md).

1. **Two independent keys or it is a hold.** A distinctive name token plus a phone, a provider id, or a
   token-carrying domain. City + state never admits on its own.
2. **Phone-first, local-only.** A local number is the best binding key; toll-free numbers are switchboards and are
   skipped.
3. **Never guess a domain.** It measures 0.06 precision and looks productive.
4. **Two samples make a pattern.** One address is an anecdote; a tie is a hold.
5. **Verification sets the label.** `deliverable` is `verified`; catch-all is `probable` at best; anything else stays
   empty.
6. **A name is not an identity.** Same name different firm is the dominant error class; require locality or an
   identifier, and never drop the same-entity question.
7. **No company has no person.** Report the sources you exhausted as arithmetic, never as a market ceiling.
8. **Silence is not absence.** `engine: none`, an empty rendered page and a result count below `limit` are
   instrument failures, not facts.

## Verifying this repository

```bash
ruff check src tests examples
pytest -v
PYTHONPATH=src python3 examples/demo.py
```

## Repository layout

```
skills/            six portable SKILL.md skills
src/measured_osint_skills/   library + osint-skills-lint CLI
docs/methodology.md          the evidence rules distilled
examples/demo.py             runnable end-to-end demo (synthetic data)
tests/                       pytest suite, including a leak scan
```

All example data is synthetic. No real person, company or client record is included.

## License

MIT — Copyright (c) 2026 Mark Lerner. See [LICENSE](LICENSE).
