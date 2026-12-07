"""Recover work-email addresses by learning a domain's real address pattern.

The unlock is not a new data vendor: the addresses that teach you a domain's
pattern are usually already on file, attached to other people at the same
company. Learn the shape, apply it, verify the result.

Two rules carry this module, and both are refusals rather than actions:

1. **A pattern needs at least two corroborating samples at the same domain.**
   One address is an anecdote. A shape that is common across the database is
   meaningless for a company that uses a different one; only the domain's own
   sample is evidence.
2. **Verification decides the label.** A deliverable mailbox is ``verified``. A
   catch-all mailbox is ``probable`` at best and never ``verified``. Anything
   else leaves the row empty, because a null is honest and a guessed address is
   not.

Verifier specifics are injected: this module speaks a small generic interface
(``{"result": ..., "details": {"is_catch_all": ...}}``) so any provider adapter
can be plugged in. Nothing here contacts a network.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field

#: The seven address shapes this module knows. Order is significant: the first
#: builder that reproduces the observed local part wins, so ambiguous shapes are
#: resolved deterministically.
PATTERN_BUILDERS: dict[str, Callable[[str, str], str]] = {
    "first.last": lambda first, last: f"{first}.{last}",
    "flast": lambda first, last: f"{first[:1]}{last}",
    "first": lambda first, last: first,
    "f.last": lambda first, last: f"{first[:1]}.{last}",
    "firstl": lambda first, last: f"{first}{last[:1]}",
    "first_last": lambda first, last: f"{first}_{last}",
    "last": lambda first, last: last,
}

#: Minimum agreeing samples at one domain before a pattern may be applied.
MIN_SAMPLES = 2

_PUNCT_RE = re.compile(r"[^a-z0-9]")
_WS_RE = re.compile(r"\s+")


@dataclass(frozen=True)
class PatternRecord:
    """One address already on file, used as training evidence."""

    first: str
    last: str
    domain: str
    local: str


@dataclass(frozen=True)
class DomainPattern:
    """The learned pattern for one domain, with the evidence behind it."""

    domain: str
    pattern: str | None
    samples: int
    matched: int
    shapes: Mapping[str, int] = field(default_factory=dict)
    confident: bool = False
    reason: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "domain": self.domain,
            "pattern": self.pattern,
            "samples": self.samples,
            "matched": self.matched,
            "shapes": dict(self.shapes),
            "confident": self.confident,
            "reason": self.reason,
        }


@dataclass(frozen=True)
class Verdict:
    """A classified verifier verdict and the label it licenses."""

    status: str  # verified | catch_all | undeliverable | unknown | error
    label: str  # verified | probable | empty | retry
    catch_all: bool
    reason: str


@dataclass(frozen=True)
class RecoveryRecord:
    """One attempted recovery, ready to be written to a contact row."""

    contact_id: str
    address: str
    pattern: str
    pattern_samples: int
    domain: str
    verdict: Verdict
    wrote: bool
    note: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "contact_id": self.contact_id,
            "address": self.address,
            "pattern": self.pattern,
            "pattern_samples": self.pattern_samples,
            "domain": self.domain,
            "result": self.verdict.status,
            "label": self.verdict.label,
            "catch_all": self.verdict.catch_all,
            "wrote": self.wrote,
            "note": self.note,
        }


def clean_name(value: str) -> str:
    """Lowercase and reduce a person's name fragment to a stable token.

    Name fragments are stripped of punctuation so ``O'Brien`` and ``obrien``
    are the same person.
    """

    return _PUNCT_RE.sub("", (value or "").lower())


def normalize_local(value: str) -> str:
    """Lowercase a local part, dropping whitespace but keeping ``.``, ``_`` and ``-``.

    Punctuation inside a local part is meaningful: ``a.lovelace`` and
    ``alovelace`` are two different addresses and therefore two different
    patterns.
    """

    return _WS_RE.sub("", (value or "").lower())


def match_pattern(local: str, first: str, last: str) -> str | None:
    """Return the pattern shape that reproduces ``local``, or ``None``.

    Both the observed local part and the generated candidate are normalised, so
    ``First.Last`` and ``first.last`` classify identically.
    """

    observed = normalize_local(local)
    if not observed:
        return None
    fname, lname = clean_name(first), clean_name(last)
    if not fname or not lname:
        return None
    for name, build in PATTERN_BUILDERS.items():
        if build(fname, lname) == observed:
            return name
    return None


def learn_domain_patterns(
    records: Iterable[PatternRecord],
    *,
    min_samples: int = MIN_SAMPLES,
) -> dict[str, DomainPattern]:
    """Learn each domain's pattern from addresses already on file.

    A domain is only ``confident`` when at least ``min_samples`` records agree on
    one shape. Ties and thin samples are reported with a reason and left
    unconfident, never guessed.
    """

    by_domain: dict[str, list[PatternRecord]] = {}
    for record in records:
        by_domain.setdefault((record.domain or "").lower().strip(), []).append(record)

    out: dict[str, DomainPattern] = {}
    for domain, rows in by_domain.items():
        if not domain:
            out[domain] = DomainPattern("", None, len(rows), 0, {}, False, "missing domain")
            continue
        shapes: Counter[str] = Counter()
        for row in rows:
            shape = match_pattern(row.local, row.first, row.last)
            if shape:
                shapes[shape] += 1
        matched = sum(shapes.values())
        if matched < min_samples:
            out[domain] = DomainPattern(
                domain,
                None,
                len(rows),
                matched,
                dict(shapes),
                False,
                f"only {matched} matching sample(s); {min_samples} required",
            )
            continue
        top = shapes.most_common()
        winner, winner_count = top[0]
        runner_up = top[1][1] if len(top) > 1 else 0
        if winner_count == runner_up:
            out[domain] = DomainPattern(
                domain,
                None,
                len(rows),
                matched,
                dict(shapes),
                False,
                f"ambiguous: {winner!r} and {top[1][0]!r} tie at {winner_count}",
            )
            continue
        if winner_count < min_samples:
            out[domain] = DomainPattern(
                domain,
                None,
                len(rows),
                matched,
                dict(shapes),
                False,
                f"best shape {winner!r} has only {winner_count} sample(s)",
            )
            continue
        out[domain] = DomainPattern(
            domain,
            winner,
            len(rows),
            matched,
            dict(shapes),
            True,
            f"{winner_count} of {matched} matching samples use {winner!r}",
        )
    return out


def generate_address(first: str, last: str, domain: str, pattern: str) -> str | None:
    """Build the candidate address for a person in a known domain pattern."""

    builder = PATTERN_BUILDERS.get(pattern)
    fname, lname = clean_name(first), clean_name(last)
    domain = (domain or "").lower().strip()
    if not builder or not fname or not lname or not domain:
        return None
    return f"{builder(fname, lname)}@{domain}"


def is_catch_all(response: Mapping[str, object]) -> bool:
    """Read the catch-all flag, which providers nest under ``details``.

    Reading only the top level makes every catch-all look like an unexplained
    ``risky`` verdict and silently discards the largest single slice of accepted
    yield.
    """

    top = response.get("is_catch_all")
    if isinstance(top, bool):
        return top
    details = response.get("details")
    if isinstance(details, Mapping):
        nested = details.get("is_catch_all")
        if isinstance(nested, bool):
            return nested
    return False


def classify_verdict(response: Mapping[str, object]) -> Verdict:
    """Turn a generic verifier response into a status and a write label."""

    status = str(response.get("result") or response.get("status") or "unknown").lower().strip()
    catch_all = is_catch_all(response)
    if status == "deliverable":
        return Verdict("verified", "verified", catch_all, "verifier accepted the mailbox")
    if status == "risky" and catch_all:
        return Verdict(
            "catch_all",
            "probable",
            True,
            "catch-all domain; acceptable only with a published pattern and current employment",
        )
    if status == "risky":
        return Verdict("unknown", "empty", False, "risky without a catch-all explanation; held")
    if status == "undeliverable":
        return Verdict("undeliverable", "empty", catch_all, "verifier rejected the mailbox")
    if status == "error":
        return Verdict("error", "retry", catch_all, "verifier error; safe to retry")
    return Verdict("unknown", "empty", catch_all, "verifier returned an unclassified result")


def recover_emails(
    contacts: Iterable[Mapping[str, object]],
    patterns: Mapping[str, DomainPattern],
    verifier: Callable[[str], Mapping[str, object]],
    *,
    id_key: str = "contact_id",
    write: Callable[[str, str], None] | None = None,
    catch_all_acceptable: bool = True,
) -> list[RecoveryRecord]:
    """Generate and verify an address for every contact whose domain has a pattern.

    ``verifier`` takes an address and returns the generic response mapping.
    ``write`` is only called for an accepted label, and only when the caller has
    already established that the contact's email column is empty — every write
    must be guarded on that null so a real address is never overwritten.
    """

    out: list[RecoveryRecord] = []
    for contact in contacts:
        contact_id = str(contact.get(id_key) or "")
        domain = str(contact.get("domain") or "").lower().strip()
        first = str(contact.get("first_name") or contact.get("first") or "")
        last = str(contact.get("last_name") or contact.get("last") or "")
        have_email = str(contact.get("email") or "").strip()

        learned = patterns.get(domain)
        if learned is None or not learned.confident or not learned.pattern:
            out.append(
                RecoveryRecord(
                    contact_id,
                    "",
                    "",
                    0,
                    domain,
                    Verdict("no_pattern", "empty", False, "no proven pattern for this domain"),
                    False,
                    "held: no two-sample pattern",
                )
            )
            continue
        address = generate_address(first, last, domain, learned.pattern)
        if not address:
            out.append(
                RecoveryRecord(
                    contact_id,
                    "",
                    learned.pattern,
                    learned.matched,
                    domain,
                    Verdict("bad_input", "empty", False, "missing name fragment"),
                    False,
                )
            )
            continue

        if have_email:
            # Guard before spending a verifier call: a real address is never
            # overwritten and a held row costs nothing.
            out.append(
                RecoveryRecord(
                    contact_id,
                    address,
                    learned.pattern,
                    learned.matched,
                    domain,
                    Verdict("skipped", "empty", False, "contact already has an address"),
                    False,
                    "held: contact already has an address",
                )
            )
            continue

        verdict = classify_verdict(verifier(address))
        wrote = False
        note = ""
        if verdict.label in {"verified", "probable"} and (
            verdict.label == "verified" or catch_all_acceptable
        ):
            if write is not None:
                write(contact_id, address)
            wrote = True
        else:
            note = f"held: {verdict.reason}"
        out.append(
            RecoveryRecord(
                contact_id,
                address,
                learned.pattern,
                learned.matched,
                domain,
                verdict,
                wrote,
                note,
            )
        )
    return out


def summarize(records: Sequence[RecoveryRecord]) -> dict[str, int]:
    """Report attempted, accepted and accounts made newly contactable.

    Addresses written is not the metric; the count of distinct domains that
    gained their first accepted address is.
    """

    counts: Counter[str] = Counter()
    accepted_domains: set[str] = set()
    for record in records:
        counts["attempted"] += 1
        counts[record.verdict.status] += 1
        if record.wrote:
            counts["written"] += 1
            accepted_domains.add(record.domain)
    counts["domains_contactable"] = len(accepted_domains)
    return dict(counts)
