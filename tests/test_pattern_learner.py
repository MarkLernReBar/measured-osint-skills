from __future__ import annotations

from measured_osint_skills.pattern_learner import (
    PATTERN_BUILDERS,
    PatternRecord,
    classify_verdict,
    generate_address,
    is_catch_all,
    learn_domain_patterns,
    match_pattern,
    recover_emails,
    summarize,
)


def test_every_shape_is_matched() -> None:
    for shape, build in PATTERN_BUILDERS.items():
        local = build("ada", "lovelace")
        assert match_pattern(local, "Ada", "Lovelace") == shape, shape


def test_match_is_case_and_punctuation_insensitive() -> None:
    assert match_pattern("Ada.Lovelace", "ada", "lovelace") == "first.last"


def test_match_returns_none_for_unknown_shape() -> None:
    assert match_pattern("lovelace.ada", "ada", "lovelace") is None
    assert match_pattern("", "ada", "lovelace") is None
    assert match_pattern("ada", "", "lovelace") is None


def test_generate_address_round_trips_each_shape() -> None:
    for shape in PATTERN_BUILDERS:
        address = generate_address("Ada", "Lovelace", "example.com", shape)
        assert address is not None
        local, domain = address.split("@")
        assert domain == "example.com"
        assert match_pattern(local, "Ada", "Lovelace") == shape


def test_generate_address_rejects_bad_input() -> None:
    assert generate_address("Ada", "Lovelace", "example.com", "nope") is None
    assert generate_address("", "Lovelace", "example.com", "first.last") is None
    assert generate_address("Ada", "Lovelace", "", "first.last") is None


def test_one_sample_is_not_a_pattern() -> None:
    records = [PatternRecord("Ada", "Lovelace", "example.com", "ada.lovelace")]
    learned = learn_domain_patterns(records)
    assert learned["example.com"].confident is False
    assert learned["example.com"].pattern is None
    assert "2 required" in learned["example.com"].reason


def test_two_agreeing_samples_make_a_pattern() -> None:
    records = [
        PatternRecord("Ada", "Lovelace", "example.com", "ada.lovelace"),
        PatternRecord("Alan", "Turing", "example.com", "alan.turing"),
    ]
    learned = learn_domain_patterns(records)
    assert learned["example.com"].confident is True
    assert learned["example.com"].pattern == "first.last"
    assert learned["example.com"].matched == 2


def test_two_disagreeing_samples_are_not_a_pattern() -> None:
    records = [
        PatternRecord("Ada", "Lovelace", "example.com", "ada.lovelace"),
        PatternRecord("Alan", "Turing", "example.com", "aturing"),
    ]
    learned = learn_domain_patterns(records)
    assert learned["example.com"].confident is False
    assert learned["example.com"].pattern is None


def test_a_tie_is_a_hold() -> None:
    records = [
        PatternRecord("Ada", "Lovelace", "example.com", "ada.lovelace"),
        PatternRecord("Ada", "Lovelace", "example.com", "alovelace"),
    ]
    learned = learn_domain_patterns(records)
    assert learned["example.com"].confident is False
    assert "ambiguous" in learned["example.com"].reason


def test_majority_wins_when_runner_up_is_below() -> None:
    records = [
        PatternRecord("Ada", "Lovelace", "example.com", "ada.lovelace"),
        PatternRecord("Alan", "Turing", "example.com", "alan.turing"),
        PatternRecord("Grace", "Hopper", "example.com", "ghopper"),
    ]
    learned = learn_domain_patterns(records)
    assert learned["example.com"].confident is True
    assert learned["example.com"].pattern == "first.last"
    assert learned["example.com"].shapes["first.last"] == 2


def test_min_samples_override() -> None:
    records = [PatternRecord("Ada", "Lovelace", "example.com", "ada.lovelace")]
    assert learn_domain_patterns(records, min_samples=1)["example.com"].confident is True


def test_patterns_are_per_domain() -> None:
    records = [
        PatternRecord("Ada", "Lovelace", "a.example", "ada.lovelace"),
        PatternRecord("Alan", "Turing", "a.example", "alan.turing"),
        PatternRecord("Grace", "Hopper", "b.example", "ghopper"),
        PatternRecord("Katherine", "Johnson", "b.example", "kjohnson"),
    ]
    learned = learn_domain_patterns(records)
    assert learned["a.example"].pattern == "first.last"
    assert learned["b.example"].pattern == "flast"


def test_is_catch_all_reads_nested_details() -> None:
    assert is_catch_all({"details": {"is_catch_all": True}}) is True
    assert is_catch_all({"is_catch_all": True}) is True
    assert is_catch_all({"result": "risky"}) is False
    assert is_catch_all({"details": {}}) is False


def test_classify_verdict_statuses() -> None:
    assert classify_verdict({"result": "deliverable"}).label == "verified"
    nested = classify_verdict({"result": "risky", "details": {"is_catch_all": True}})
    assert nested.status == "catch_all" and nested.label == "probable"
    risky = classify_verdict({"result": "risky"})
    assert risky.label == "empty" and risky.status == "unknown"
    assert classify_verdict({"result": "undeliverable"}).label == "empty"
    assert classify_verdict({"result": "error"}).label == "retry"
    assert classify_verdict({}).status == "unknown"


def _contact(cid: str, first: str, last: str, domain: str, email: str | None = None):
    row: dict[str, object] = {
        "contact_id": cid,
        "first_name": first,
        "last_name": last,
        "domain": domain,
    }
    if email:
        row["email"] = email
    return row


def _patterns():
    return learn_domain_patterns(
        [
            PatternRecord("Ada", "Lovelace", "acme.example", "ada.lovelace"),
            PatternRecord("Alan", "Turing", "acme.example", "alan.turing"),
        ]
    )


def test_recover_writes_only_accepted_and_only_when_empty() -> None:
    written: list[tuple[str, str]] = []
    calls: list[str] = []

    def verifier(address: str) -> dict[str, object]:
        calls.append(address)
        return {"result": "deliverable"}

    records = recover_emails(
        [
            _contact("a", "Grace", "Hopper", "acme.example"),
            _contact("b", "Alan", "Turing", "acme.example", email="alan@acme.example"),
        ],
        _patterns(),
        verifier,
        write=lambda cid, addr: written.append((cid, addr)),
    )
    assert [r.contact_id for r in records if r.wrote] == ["a"]
    assert written == [("a", "grace.hopper@acme.example")]
    assert "already has an address" in records[1].note


def test_recover_holds_undeliverable_and_error() -> None:
    def verifier(address: str) -> dict[str, object]:
        return {"result": "undeliverable"}

    records = recover_emails(
        [_contact("a", "Grace", "Hopper", "acme.example")],
        _patterns(),
        verifier,
    )
    assert records[0].wrote is False
    assert records[0].verdict.status == "undeliverable"


def test_recover_catch_all_requires_explicit_acceptance() -> None:
    def verifier(address: str) -> dict[str, object]:
        return {"result": "risky", "details": {"is_catch_all": True}}

    contact = [_contact("a", "Grace", "Hopper", "acme.example")]
    accepted = recover_emails(contact, _patterns(), verifier, catch_all_acceptable=True)
    assert accepted[0].wrote is True and accepted[0].verdict.label == "probable"
    rejected = recover_emails(contact, _patterns(), verifier, catch_all_acceptable=False)
    assert rejected[0].wrote is False


def test_recover_without_pattern_never_calls_verifier() -> None:
    calls: list[str] = []

    def verifier(address: str) -> dict[str, object]:
        calls.append(address)
        return {"result": "deliverable"}

    records = recover_emails(
        [_contact("a", "Grace", "Hopper", "unknown.example")],
        _patterns(),
        verifier,
    )
    assert calls == []
    assert records[0].verdict.status == "no_pattern"


def test_summarize_counts_outcomes() -> None:
    def verifier(address: str) -> dict[str, object]:
        return {"result": "deliverable"}

    records = recover_emails(
        [
            _contact("a", "Grace", "Hopper", "acme.example"),
            _contact("b", "Ada", "Byron", "other.example"),
        ],
        _patterns(),
        verifier,
        write=lambda _cid, _addr: None,
    )
    counts = summarize(records)
    assert counts["attempted"] == 2
    assert counts["verified"] == 1
    assert counts["written"] == 1
    assert counts["domains_contactable"] == 1
