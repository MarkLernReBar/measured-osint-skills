#!/usr/bin/env python3
"""Runnable end-to-end proof for measured-osint-skills.

Runs, on synthetic data only:

1. skill linting over ``skills/*/SKILL.md``;
2. email-pattern learning with the two-sample rule, including the refusals;
3. the two-independent-keys website-binding gate and a full strategy walk.

No network access, no real client records.
"""

from __future__ import annotations

from pathlib import Path

from measured_osint_skills import (
    PatternRecord,
    bind_account,
    classify_verdict,
    generate_address,
    is_toll_free,
    label_for_strength,
    learn_domain_patterns,
    lint_skills_dir,
    normalize_phone,
    phone_search_query,
    recover_emails,
    score_page,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


def _contact(
    contact_id: str,
    first: str,
    last: str,
    domain: str,
    email: str | None = None,
) -> dict[str, object]:
    row: dict[str, object] = {
        "contact_id": contact_id,
        "first_name": first,
        "last_name": last,
        "domain": domain,
    }
    if email:
        row["email"] = email
    return row


def demo_skill_lint() -> None:
    print("== skill validation ==")
    issues = lint_skills_dir(REPO_ROOT / "skills")
    errors = [i for i in issues if i.level == "error"]
    warnings = [i for i in issues if i.level == "warning"]
    for issue in issues:
        print("  ", issue)
    print(f"   {len(errors)} error(s), {len(warnings)} warning(s)")
    assert not errors, "skills must lint clean"
    print("PASS: every SKILL.md has valid frontmatter and resolvable links.\n")


def demo_pattern_learning() -> None:
    print("== email pattern learning ==")
    known = [
        PatternRecord("Ada", "Lovelace", "acme.example", "ada.lovelace"),
        PatternRecord("Alan", "Turing", "acme.example", "alan.turing"),
        PatternRecord("Grace", "Hopper", "beta.example", "ghopper"),
        # A single sample at a third domain: must NOT become a pattern.
        PatternRecord("Katherine", "Johnson", "solo.example", "kjohnson"),
    ]
    patterns = learn_domain_patterns(known)

    acme = patterns["acme.example"]
    print(f"   acme.example -> pattern={acme.pattern!r} confident={acme.confident} ({acme.reason})")
    assert acme.confident and acme.pattern == "first.last"
    generated = generate_address("Grace", "Hopper", "acme.example", acme.pattern or "")
    print(f"   generated for a new hire: {generated}")
    assert generated == "grace.hopper@acme.example"

    solo = patterns["solo.example"]
    print(f"   solo.example -> pattern={solo.pattern!r} confident={solo.confident} ({solo.reason})")
    assert solo.pattern is None and not solo.confident

    # Verifier reading: catch-all is nested under details, not at the top level.
    catch_all = classify_verdict(
        {"result": "risky", "details": {"is_catch_all": True}}
    )
    deliverable = classify_verdict({"result": "deliverable", "is_catch_all": False})
    print(f"   risky+nested-catch-all -> status={catch_all.status} label={catch_all.label}")
    print(f"   deliverable            -> status={deliverable.status} label={deliverable.label}")
    assert catch_all.status == "catch_all" and catch_all.label == "probable"

    calls: list[str] = []

    def verifier(address: str) -> dict[str, object]:
        calls.append(address)
        return {"result": "deliverable"}

    written: list[tuple[str, str]] = []
    contacts = [
        _contact("c1", "Grace", "Hopper", "acme.example"),
        _contact("c2", "Ada", "Byron", "solo.example"),
        _contact("c3", "Alan", "Turing", "acme.example", email="alan.turing@acme.example"),
    ]
    records = recover_emails(
        contacts,
        patterns,
        verifier,
        write=lambda cid, addr: written.append((cid, addr)),
    )
    wrote = [r for r in records if r.wrote]
    print(
        f"   attempted={len(records)} verified-and-written={len(wrote)} "
        f"guarded={len(records) - len(wrote)}"
    )
    assert [r.contact_id for r in wrote] == ["c1"]
    assert written == [("c1", "grace.hopper@acme.example")]
    assert calls == ["grace.hopper@acme.example"]  # held rows never hit the verifier
    print("PASS: two samples recover an address; one sample and one known address are refused.\n")


def demo_website_binding() -> None:
    print("== website binding ==")
    account = {
        "name": "Acme Logistics",
        "city": "Springfield",
        "state": "IL",
        "phone": "(555) 213-4400",
    }
    assert normalize_phone("+1 555-213-4400") == "5552134400"
    assert not is_toll_free("(555) 213-4400")
    print(f"   phone query: {phone_search_query(account['phone'])}")
    assert phone_search_query("(800) 555-0100") is None, "toll-free is never searched"

    good_page = "Acme Logistics — freight brokerage. Call (555) 213-4400. Springfield, IL."
    good = score_page("acmelogistics.example", account, good_page)
    print(f"   local phone page  -> ok={good.ok} keys={list(good.keys)} strength={good.strength} "
          f"label={label_for_strength(good.strength)}")
    assert good.ok and good.strength >= 3

    neighbour = score_page(
        "springfieldfreight.example",
        account,
        "Springfield Freight Brokers, Springfield, IL. Call (555) 900-1234.",
    )
    print(f"   same-city neighbour-> ok={neighbour.ok} why={neighbour.why}")
    assert not neighbour.ok, "city+state alone must never admit"

    toll_free_account = dict(account, phone="(800) 555-0100")
    toll_page = score_page("freightco.example", toll_free_account, good_page)
    print(f"   toll-free phone   -> ok={toll_page.ok} keys={list(toll_page.keys)}")
    assert not toll_page.ok, "a toll-free switchboard is not a hard key"

    pages = {
        "https://directory.example/listings": "<a href='/go'>listing</a>",
        "https://acmelogistics.example": good_page,
    }

    def search(query: str) -> list[str]:
        if query.startswith('"(555)'):
            return ["https://directory.example/listings", "https://acmelogistics.example"]
        if "Acme Logistics" in query:
            return ["https://acmelogistics.example"]
        return []

    def fetch(url: str) -> str | None:
        return pages.get(url)

    binding = bind_account(account, search, fetch)
    print(f"   walk -> {type(binding).__name__} {binding.to_dict()}")
    assert type(binding).__name__ == "Binding"
    assert binding.domain == "acmelogistics.example"
    assert binding.strategy == "phone"
    assert binding.label == "high"

    empty = bind_account(
        {"name": "Acme Logistics", "city": "Springfield", "state": "IL", "phone": "(800) 555-0100"},
        lambda _q: [],
        lambda _u: None,
    )
    print(f"   no-candidate walk -> unbound ({empty.reason})")
    assert type(empty).__name__ == "Unbound"
    print("PASS: local phone binds, same-city neighbour and toll-free switchboard do not.\n")


def main() -> None:
    demo_skill_lint()
    demo_pattern_learning()
    demo_website_binding()
    print("ALL DEMOS PASSED (synthetic data only).")


if __name__ == "__main__":
    main()
