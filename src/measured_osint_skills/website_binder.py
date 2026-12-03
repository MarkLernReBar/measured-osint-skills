"""Bind an account to its own website using only identifiers the record holds.

The problem: an account row names a company and little else. No domain means no
crawl, no sitemap, no API, no address pattern — one missing field blocks every
downstream lane. This module recovers the domain with a documented, measured
gate, and refuses when the evidence is thin.

Two measured rules are encoded here
-----------------------------------
**The phone number is the best key you own, but only a local one.** A
practice's own site ranks for its own number; a toll-free switchboard is a
corporate number that never ranks for any one site, so it is skipped as a search
key and does not count as a hard corroborator.

**Two independent keys, and a city is not a key.** A candidate admits only when
a *distinctive* name token appears on the page and a second, independent key
agrees — the phone, a national provider id, or that distinct token inside the
domain itself. ``city + state`` alone lets a same-city neighbour in, so it never
admits on its own.

Nothing here performs network I/O: ``search`` and ``fetch`` are injected, which
makes the gate testable and the procedure reusable across providers.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field

#: Toll-free area codes. An account phone in this set is a switchboard, not a
#: site's own line: never searched, never a hard corroborator.
TOLL_FREE_AREA_CODES = frozenset(
    {"800", "822", "833", "844", "855", "866", "877", "888"}
)

#: Company forms, neutral sector nouns and generic place words. A name token in
#: this set is not distinctive: it cannot carry identity on its own. Tune this
#: list before touching queries — that is where binding precision is won.
DEFAULT_GENERIC = frozenset(
    """
    the of and for a an
    inc llc lp llp ltd corp corporation co company companies dba pc pa pllc
    group groups holdings partners partnership associates associate
    services service solutions systems network networks
    consulting consultancy agency agencies management managementgroup
    logistics transport transportation freight shipping trucking hauling
    distribution supply supplies wholesale retail brands brand
    brokerage carrier courier warehouse warehousing moving storage
    manufacturing construction contracting plumbing electrical roofing hvac
    landscaping cleaning janitorial staffing insurance realty properties
    consulting advisory accounting legal marketing digital media software
    imaging radiology diagnostics laboratory labs pathology oncology cardiology
    dermatology neurology gastroenterology urology orthopedics pediatrics
    surgery surgical anesthesia pain spine sports urgent emergency primary
    dental dentistry eye vision optical hearing audiology pharmacy nursing
    rehab rehabilitation therapy counseling counselling behavioral psychiatry
    psychology wellness occupational physical pulmonary sleep wound vascular
    endocrinology rheumatology allergy immunology geriatrics obstetrics
    gynecology fertility maternal neonatal critical acute chronic
    care health healthcare medical medicine clinic clinics center centre
    institute foundation trust
    national american united general standard premier elite
    place places works group
    north south east west central upper lower greater
    city town township village county parish district regional area metro
    valley lake river creek park hill ridge spring springs grove beach coast
    bay point harbor heights view
    """.split()
)

#: Directory, social and aggregator hosts are never bindings. They are dropped
#: as candidates and used only as bridges when a listing carries the target's
#: own ``url``/``website`` field.
DIRECTORY_HOST_PATTERN = re.compile(
    r"("
    r"facebook|instagram|twitter|linkedin|youtube|tiktok|pinterest|"
    r"yelp|yellowpages|superpages|mapquest|foursquare|tripadvisor|"
    r"wikipedia|wikidata|crunchbase|bizapedia|opencorporates|dnb\.com|"
    r"zoominfo|rocketreach|apollo\.io|hunter\.io|leadiq|signalhire|contactout|"
    r"glassdoor|indeed|ziprecruiter|monster\.com|"
    r"bbb\.org|trustpilot|sitejabber|bi|birdeye|chamberofcommerce|"
    r"bloomberg|reuters|prnewswire|businesswire|globenewswire|"
    r"guide|directory|listing"
    r")",
    re.IGNORECASE,
)

_SUFFIX_RE = re.compile(
    r"\b(inc|llc|pc|pllc|pa|ltd|corp|corporation|limited|partnership|lp|llp|co|dba|d/b/a)\b\.?",
    re.IGNORECASE,
)
_TOKEN_RE = re.compile(r"[^a-z0-9 ]+")
_PHONE_DIGITS_RE = re.compile(r"\D")


def normalize_phone(value: object) -> str:
    """Reduce a phone number to its national digits, dropping a leading country code."""

    digits = _PHONE_DIGITS_RE.sub("", str(value or ""))
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    return digits


def is_toll_free(value: object) -> bool:
    """True when ``value`` is a North-American toll-free (switchboard) number."""

    digits = normalize_phone(value)
    return len(digits) >= 10 and digits[:3] in TOLL_FREE_AREA_CODES


def phone_search_query(value: object) -> str | None:
    """Build the quoted, formatted phone query, or ``None`` for a toll-free/short number."""

    digits = normalize_phone(value)
    if len(digits) != 10 or is_toll_free(digits):
        return None
    return f'"({digits[:3]}) {digits[3:6]}-{digits[6:10]}"'


def tokenize_name(name: str) -> list[str]:
    """Split a company name into lowercase tokens, stripping legal-form suffixes."""

    cleaned = _SUFFIX_RE.sub(" ", (name or "").lower())
    cleaned = _TOKEN_RE.sub(" ", cleaned)
    return [t for t in cleaned.split() if len(t) > 2]


def distinctive_tokens(
    name: str, generic: Iterable[str] = DEFAULT_GENERIC
) -> list[str]:
    """Return the name's identity-bearing tokens (those not in the generic list)."""

    generic_set = set(generic)
    return [t for t in tokenize_name(name) if t not in generic_set]


def domain_of(url: str) -> str:
    """Extract a registrable-ish host from a URL, lowercased and without ``www.``/port."""

    value = (url or "").strip().lower()
    value = re.sub(r"^[a-z]+://", "", value)
    value = value.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
    value = value.split("@")[-1].split(":", 1)[0]
    if value.startswith("www."):
        value = value[4:]
    return value


def is_directory_host(url_or_domain: str) -> bool:
    """True when a host is a directory, social or aggregator page, not a candidate."""

    host = domain_of(url_or_domain)
    return bool(DIRECTORY_HOST_PATTERN.search(host))


@dataclass(frozen=True)
class PageEvidence:
    """A scored candidate page."""

    domain: str
    ok: bool
    keys: tuple[str, ...] = ()
    name_hits: tuple[str, ...] = ()
    strength: int = 0
    why: str = ""
    url: str = ""
    sha: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "domain": self.domain,
            "ok": self.ok,
            "keys": list(self.keys),
            "name_hits": list(self.name_hits),
            "strength": self.strength,
            "why": self.why,
            "url": self.url,
            "sha": self.sha,
        }


def _contains_word(text: str, word: str) -> bool:
    return bool(re.search(r"\b" + re.escape(word) + r"\b", text))


def score_page(
    domain: str,
    account: Mapping[str, object],
    page_text: str,
    *,
    url: str = "",
    sha: str = "",
    generic: Iterable[str] = DEFAULT_GENERIC,
) -> PageEvidence:
    """Apply the two-independent-keys gate to one candidate page.

    Returns ``ok=False`` when the page is unreachable or fails the gate. The
    ``strength`` band and the matched ``keys`` are always returned so a wrong
    binding can be audited rather than argued about.
    """

    text = (page_text or "").lower()
    if not text:
        return PageEvidence(domain, False, why="unreachable", url=url, sha=sha)

    distinctive = distinctive_tokens(str(account.get("name") or ""), generic)
    name_hits = [t for t in distinctive if _contains_word(text, t)]

    phone = normalize_phone(account.get("phone"))
    phone_local = len(phone) == 10 and not is_toll_free(phone)
    npi = str(account.get("npi") or "").strip()

    keys: list[str] = []
    if name_hits:
        keys.append(f"name:{name_hits[0]}")

    city = str(account.get("city") or "").lower().strip()
    state = str(account.get("state") or "").lower().strip()
    if city and len(city) > 3 and _contains_word(text, city):
        keys.append("city")
    if state and _contains_word(text, state):
        keys.append("state")

    digits_only = _PHONE_DIGITS_RE.sub("", text)
    if phone_local and (phone in digits_only or phone[-7:] in digits_only):
        keys.append("phone")
    # A toll-free number printed on the page is a weak signal only; it never
    # contributes a hard key, because many sites share one national line.
    elif phone and is_toll_free(phone) and phone[-7:] in digits_only:
        keys.append("phone:toll_free")
    if npi and npi in text:
        keys.append("npi")

    # A domain that carries the organisation's own distinctive token is a second
    # independent key by itself.
    domain_tokens = [t for t in distinctive if t in domain.lower()]
    if domain_tokens:
        keys.append(f"domain:{domain_tokens[0]}")

    hard = any(k == "phone" or k == "npi" for k in keys)
    soft = "city" in keys and "state" in keys
    # Strict gate: a distinctive name token AND one hard corroborator. A city and
    # a state are not a hard corroborator and never admit a candidate on their own.
    ok = bool(name_hits) and (hard or bool(domain_tokens))
    strength = (
        (3 if "phone" in keys else 0)
        + (3 if "npi" in keys else 0)
        + (2 if domain_tokens else 0)
        + (1 if soft else 0)
    )
    why = "ok" if ok else ("no-name-token" if not name_hits else "no-second-key")
    return PageEvidence(
        domain, ok, tuple(keys), tuple(name_hits), strength, why, url=url, sha=sha
    )


def label_for_strength(strength: int) -> str:
    """Confidence label from the strength band.

    ``high`` (>=5: phone and NPI, or phone plus a token-carrying domain) may be
    treated as a confirmed fact. ``probable`` (>=3: phone or NPI) must be
    labelled as such. Anything weaker is not written as a binding.
    """

    if strength >= 5:
        return "high"
    if strength >= 3:
        return "probable"
    return "weak"


@dataclass(frozen=True)
class Binding:
    """A domain bound to an account, with the evidence that admitted it."""

    domain: str
    strategy: str
    keys: tuple[str, ...] = ()
    strength: int = 0
    label: str = "weak"
    url: str = ""
    sha: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "domain": self.domain,
            "strategy": self.strategy,
            "keys": list(self.keys),
            "strength": self.strength,
            "label": self.label,
            "url": self.url,
            "sha": self.sha,
        }


@dataclass(frozen=True)
class Unbound:
    """An account that did not bind, with the reason and the arithmetic."""

    reason: str
    candidates: int = 0
    trace: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, object]:
        return {"bound": False, "reason": self.reason, "candidates": self.candidates}


Search = Callable[[str], Sequence[str]]
Fetch = Callable[[str], str | None]


def _query_phone(account: Mapping[str, object]) -> str | None:
    return phone_search_query(account.get("phone"))


def _query_name_city_state(account: Mapping[str, object]) -> str:
    name = str(account.get("name") or "").strip()
    city = str(account.get("city") or "").strip()
    state = str(account.get("state") or "").strip()
    return f'"{name}" {city} {state}'.strip()


def _query_official(account: Mapping[str, object]) -> str:
    name = str(account.get("name") or "").strip()
    state = str(account.get("state") or "").strip()
    return f'"{name}" official website {state}'.strip()


def _candidates_phone(account: Mapping[str, object], search: Search) -> list[str]:
    query = _query_phone(account)
    if not query:
        return []
    return _drop_directories(search(query))


def _candidates_named(account: Mapping[str, object], search: Search) -> list[str]:
    return _drop_directories(search(_query_name_city_state(account)))


def _candidates_official(account: Mapping[str, object], search: Search) -> list[str]:
    return _drop_directories(search(_query_official(account)))


def _drop_directories(urls: Iterable[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for url in urls:
        host = domain_of(url)
        if not host or host in seen or is_directory_host(host):
            continue
        seen.add(host)
        out.append(host)
    return out


#: Measured strategy order. Phone first; domain guessing is deliberately absent.
STRATEGY_ORDER: tuple[str, ...] = (
    "phone",
    "name_city_state",
    "official",
)

_CANDIDATE_FUNCS: dict[str, Callable[[Mapping[str, object], Search], list[str]]] = {
    "phone": _candidates_phone,
    "name_city_state": _candidates_named,
    "official": _candidates_official,
}


def bind_account(
    account: Mapping[str, object],
    search: Search,
    fetch: Fetch,
    *,
    order: Sequence[str] = STRATEGY_ORDER,
    max_candidates: int = 2,
    generic: Iterable[str] = DEFAULT_GENERIC,
) -> Binding | Unbound:
    """Walk strategies in order; the first candidate that passes the gate binds.

    Stops at the first verified candidate, so the binding inherits the precision
    of whichever strategy fired first. Never guesses domains.
    """

    trace: list[str] = []
    attempted = 0
    for strategy in order:
        func = _CANDIDATE_FUNCS.get(strategy)
        if func is None:
            trace.append(f"{strategy}: unknown strategy")
            continue
        try:
            candidates = func(account, search)
        except Exception as exc:  # noqa: BLE001 - a failed strategy must not stop the walk
            trace.append(f"{strategy}: search error {type(exc).__name__}")
            continue
        if not candidates:
            trace.append(f"{strategy}: no candidates")
            continue
        for domain in candidates[:max_candidates]:
            attempted += 1
            page = fetch(f"https://{domain}")
            evidence = score_page(
                domain, account, page or "", url=f"https://{domain}", generic=generic
            )
            trace.append(f"{strategy}:{domain}:{evidence.why}")
            if evidence.ok:
                return Binding(
                    domain=domain,
                    strategy=strategy,
                    keys=evidence.keys,
                    strength=evidence.strength,
                    label=label_for_strength(evidence.strength),
                    url=evidence.url,
                    sha=evidence.sha,
                )
    reason = "no candidate passed the gate" if attempted else "no candidates produced"
    return Unbound(reason, candidates=attempted, trace=tuple(trace))
