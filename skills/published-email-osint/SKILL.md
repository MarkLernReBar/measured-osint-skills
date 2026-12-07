---
name: published-email-osint
description: Find a named person's real work email in published sources — the company's own site, press releases, association rosters, regulator filings, PDF author fields — and record it as published_exact evidence. Use when a contact has a name and employer but no address, when paid address vendors are unavailable or disallowed, and when a verified mailbox is needed without guessing patterns.
metadata:
  author: measured-osint-skills
  version: 1.0.0
---

# Published-email OSINT

A printed address is the strongest email evidence there is: an exact address published on a company or trusted page
can be accepted without any verifier. Find it, cite the page, stop.

## Source order, by precision
1. **The company's own site** — team, leadership, quality, contact and press pages. Homepage first, then discovered
   links: fixed `/certifications`-style paths 404 on most sites and measured 0 hits against 11 for the adaptive order.
2. **Press releases and newsroom pages** — media and quality contacts often print name, title and address together.
3. **Regulator and registry documents** — recall notices, warning letters, establishment filings.
4. **Association rosters, conference speaker pages, trade-press interviews.**
5. **PDF metadata** — `/Author` and `/Title` fields.

## Evidence rules
- Record `published_exact` with the page URL and the verbatim sentence containing the address.
- The page must name **that person at that company**. A namesake at another firm is the dominant error class.
- **Competitor contact databases are never evidence** — sales-intelligence, people-search and pattern-directory
  sites. Do not cite them even when they rank first.
- A pattern-inferred address is not published evidence. If no page prints it, verify it instead and label it
  `verified` or the catch-all class, never `published_exact`.

## Extraction guards
- Bind the title in the same line or the line above the name — never the line below.
- Reject testimonial and praise blocks: "Owner of X" inside a customer quote is a client, not an employee.
- Reject theme demo rosters and shared template mail domains.
- On a shared domain, require a same-company check with locality before attributing anyone.

## Cross-checks before you accept the address
- Does the page name the company, or only the person? A person's address on a personal blog is not proof of their
  employer.
- Does a second independent page agree? A single page can be an old copy. Two agreeing pages are stronger.
- Is the address a role mailbox (`info@`, `sales@`)? That is a channel, not this person's mailbox; say so.

## Reporting

Per channel: attempted, addresses found, applied, and **accounts newly contactable**. Include the verbatim sentence
behind each accepted address so a reviewer can check any row without rerunning the search.

When a published address cannot be found, hand the contact to
[email pattern recovery](../email-pattern-recovery/SKILL.md) and label the result accordingly. See
[the methodology notes](../../docs/methodology.md) for the evidence hierarchy.
