from __future__ import annotations

import pytest

from measured_osint_skills.website_binder import (
    TOLL_FREE_AREA_CODES,
    Binding,
    Unbound,
    bind_account,
    distinctive_tokens,
    domain_of,
    is_directory_host,
    is_toll_free,
    label_for_strength,
    normalize_phone,
    phone_search_query,
    score_page,
)

ACCOUNT = {
    "name": "Acme Logistics",
    "city": "Springfield",
    "state": "IL",
    "phone": "(555) 213-4400",
}


def test_normalize_phone_strips_formatting_and_country_code() -> None:
    assert normalize_phone("+1 (555) 213-4400") == "5552134400"
    assert normalize_phone("555.213.4400") == "5552134400"
    assert normalize_phone(None) == ""
    assert normalize_phone("555-2134") == "5552134"


def test_toll_free_detection_covers_every_code() -> None:
    for code in TOLL_FREE_AREA_CODES:
        assert is_toll_free(f"({code}) 555-0100"), code
    assert not is_toll_free("(555) 213-4400")
    assert not is_toll_free("555")


def test_phone_search_query_formats_local_and_rejects_toll_free() -> None:
    assert phone_search_query("555-213-4400") == '"(555) 213-4400"'
    assert phone_search_query("(800) 555-0100") is None
    assert phone_search_query("555-2134") is None
    assert phone_search_query(None) is None


def test_distinctive_tokens_drops_generic_words_and_legal_forms() -> None:
    assert distinctive_tokens("Acme Logistics, Inc.") == ["acme"]
    assert distinctive_tokens("The Springfield Imaging Center LLC") == ["springfield"]
    assert distinctive_tokens("Northside Nephrology Associates") == ["northside", "nephrology"]


def test_distinctive_tokens_honours_custom_generic_list() -> None:
    generic = {"acme"}
    assert distinctive_tokens("Acme Logistics Inc", generic=generic) == ["logistics"]


def test_domain_of_normalises_urls() -> None:
    assert domain_of("https://www.Example.COM:8443/a?b=1") == "example.com"
    assert domain_of("http://sub.example.org") == "sub.example.org"
    assert domain_of("example.com") == "example.com"


def test_is_directory_host_flags_directories_and_social() -> None:
    assert is_directory_host("https://directory.example/biz")
    assert is_directory_host("yelp.com")
    assert is_directory_host("https://www.facebook.com/acme")
    assert not is_directory_host("acmelogistics.example")


def test_gate_admits_name_plus_local_phone() -> None:
    # The domain deliberately does not carry the distinctive token, so the only
    # hard key is the local phone: strength 3 (+1 for the soft city/state pair).
    page = "Acme Logistics — freight brokerage. Call (555) 213-4400. Springfield, IL."
    evidence = score_page("freightco.example", ACCOUNT, page)
    assert evidence.ok
    assert "name:acme" in evidence.keys
    assert "phone" in evidence.keys
    assert evidence.strength == 4
    assert label_for_strength(evidence.strength) == "probable"


def test_gate_admits_name_plus_registry_id() -> None:
    account = dict(ACCOUNT, phone="", npi="1234567890")
    page = "Acme Logistics. Registry id 1234567890."
    evidence = score_page("acmelogistics.example", account, page)
    assert evidence.ok
    assert "npi" in evidence.keys
    assert evidence.strength >= 3


def test_gate_admits_name_plus_token_in_domain() -> None:
    account = dict(ACCOUNT, phone="", npi="")
    page = "Welcome to Acme. We move freight."
    evidence = score_page("acmelogistics.example", account, page)
    assert evidence.ok
    assert any(k.startswith("domain:") for k in evidence.keys)


def test_city_and_state_alone_never_admit() -> None:
    page = "Springfield Freight Brokers. Springfield, IL. Call (555) 900-1234."
    evidence = score_page("springfieldfreight.example", ACCOUNT, page)
    assert not evidence.ok
    assert evidence.why == "no-name-token"
    # city and state were seen, but they must not be enough to admit.
    assert evidence.name_hits == ()


def test_name_alone_without_second_key_is_rejected() -> None:
    account = dict(ACCOUNT, phone="", city="", state="", npi="")
    page = "Springfield Freight. Acme Logistics is our neighbour."
    evidence = score_page("springfieldfreight.example", account, page)
    assert not evidence.ok
    assert evidence.why == "no-second-key"


def test_toll_free_phone_is_not_a_hard_key() -> None:
    account = dict(ACCOUNT, phone="(800) 555-0100")
    page = "Acme Logistics. Call (800) 555-0100."
    # Domain without the token, so a toll-free switchboard cannot admit it.
    evidence = score_page("freightco.example", account, page)
    assert not evidence.ok
    assert "phone:toll_free" in evidence.keys
    assert "phone" not in evidence.keys


def test_unreachable_page_is_rejected() -> None:
    evidence = score_page("acmelogistics.example", ACCOUNT, "")
    assert not evidence.ok and evidence.why == "unreachable"


def test_high_band_requires_phone_and_registry() -> None:
    account = dict(ACCOUNT, npi="1234567890")
    page = "Acme Logistics. Call (555) 213-4400. Registry 1234567890."
    evidence = score_page("acmelogistics.example", account, page)
    assert evidence.ok
    assert label_for_strength(evidence.strength) == "high"


def test_label_bands() -> None:
    assert label_for_strength(5) == "high"
    assert label_for_strength(3) == "probable"
    assert label_for_strength(2) == "weak"


def _search_for(pages: dict[str, str]):
    def search(query: str) -> list[str]:
        if query.startswith('"(555) 213-4400"'):
            return ["https://acmelogistics.example", "https://directory.example/listings"]
        if "Acme Logistics" in query:
            return ["https://acmelogistics.example"]
        return []

    def fetch(url: str) -> str | None:
        return pages.get(url)

    return search, fetch


def test_bind_account_walks_phone_first_and_drops_directories() -> None:
    pages = {
        "https://directory.example/listings": "Acme Logistics listing",
        "https://acmelogistics.example": "Acme Logistics. Call (555) 213-4400.",
    }
    search, fetch = _search_for(pages)
    binding = bind_account(ACCOUNT, search, fetch)
    assert isinstance(binding, Binding)
    assert binding.domain == "acmelogistics.example"
    assert binding.strategy == "phone"
    # Local phone (3) plus the distinctive token inside the domain (2) -> high.
    assert binding.label == "high"
    assert binding.strength >= 5


def test_bind_account_falls_through_to_named_search() -> None:
    pages = {"https://acmelogistics.example": "Acme Logistics. Springfield, IL."}

    def search(query: str) -> list[str]:
        if query.startswith('"("'):
            return []
        if "Acme Logistics" in query:
            return ["https://acmelogistics.example"]
        return []

    binding = bind_account(ACCOUNT, search, lambda u: pages.get(u))
    assert isinstance(binding, Binding)
    assert binding.strategy == "name_city_state"


def test_bind_account_returns_unbound_with_reason() -> None:
    result = bind_account(ACCOUNT, lambda _q: [], lambda _u: None)
    assert isinstance(result, Unbound)
    assert result.reason == "no candidates produced"


def test_bind_account_reports_gate_failures_in_trace() -> None:
    def search(_query: str) -> list[str]:
        return ["https://neighbour.example"]

    result = bind_account(ACCOUNT, search, lambda _u: "Someone else entirely, Springfield, IL.")
    assert isinstance(result, Unbound)
    assert result.candidates >= 1
    assert any("no-name-token" in t or "no-second-key" in t for t in result.trace)


def test_bind_account_unknown_strategy_is_ignored() -> None:
    result = bind_account(ACCOUNT, lambda _q: [], lambda _u: None, order=("bogus",))
    assert isinstance(result, Unbound)
    assert "unknown strategy" in result.trace[0]


def test_bind_account_never_guesses_domains() -> None:
    calls: list[str] = []

    def search(query: str) -> list[str]:
        calls.append(query)
        return []

    bind_account(ACCOUNT, search, lambda _u: None)
    joined = " ".join(calls).lower()
    assert ".com" not in joined and "guess" not in joined


def test_score_page_accepts_plain_text_without_url() -> None:
    evidence = score_page("acmelogistics.example", ACCOUNT, "Acme Logistics (555) 213-4400")
    assert evidence.ok
    assert evidence.url == ""


def test_search_errors_do_not_abort_the_walk() -> None:
    def search(query: str) -> list[str]:
        if query.startswith('"(555)'):
            raise RuntimeError("engine shed")
        return ["https://acmelogistics.example"]

    result = bind_account(ACCOUNT, search, lambda _u: "Acme Logistics. Springfield, IL.")
    assert isinstance(result, Binding)
    assert result.strategy == "name_city_state"


def test_toll_free_account_skips_phone_strategy(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    def search(query: str) -> list[str]:
        seen.append(query)
        return []

    account = dict(ACCOUNT, phone="(888) 000-1111")
    bind_account(account, search, lambda _u: None)
    assert all(not q.startswith('"(888') for q in seen)
